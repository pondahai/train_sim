# web_export.py
"""把場景匯出成可離線開啟的單一 HTML。

幾何、貼圖、軌道路線與 Three.js 全部嵌在檔案內。顯示與操作都在 web/viewer.js，
這裡只輸出場景資料，因此修改網頁效果時不需要動到本檔。

命令列用法: python web_export.py scene.txt [輸出.html]
不需要 OpenGL context。
"""
import base64
import gzip
import html
import io
import json
import math
import os
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

import minimap_renderer
import renderer
import scene_parser
from static_batching import plan_batches

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")
TEXTURE_DIR = "textures"  # 與其他模組相同，相對於工作目錄

MAX_TEXTURE_SIZE = 2048
MAX_MINIMAP_SIZE = 4096
MINIMAP_MARGIN = 600.0  # 小地圖底圖在軌道範圍外多保留的距離（世界單位）
WEBP_QUALITY = 85

# (scene 屬性, 頂點函數, 紋理檔名索引, 無紋理時的顏色)
OBJECT_SPECS = [
    ("buildings",  renderer.building_world_vertices,  16, (0.7, 0.7, 0.7)),
    ("cylinders",  renderer.cylinder_world_vertices,  15, (0.5, 0.5, 0.5)),
    ("trees",      renderer.tree_world_vertices,       6, renderer.TREE_FALLBACK_COLOR),
    ("spheres",    renderer.sphere_world_vertices,    15, (1.0, 1.0, 1.0)),
    ("hills",      renderer.hill_world_vertices,      10, (0.35, 0.85, 0.25)),
    ("gableroofs", renderer.gableroof_world_vertices, 15, (0.6, 0.2, 0.2)),
    ("flexroofs",  renderer.flexroof_world_vertices,  16, (1.0, 1.0, 1.0)),
]
COPLANAR_TOLERANCE = 0.002  # 兩個面的距離小於此值即視為共面（世界單位）
MAX_COPLANAR_LEVEL = 20
SKYBOX_SUFFIXES = ("px", "nx", "py", "ny", "pz", "nz")


class ExportError(Exception):
    """可直接顯示給使用者的匯出錯誤。"""


# --- 二進位打包 ---
class BinaryPack:
    """把多段資料接成一個 blob；JSON 內以 [位移, 位元組數] 參照。"""

    def __init__(self):
        self._chunks = []
        self._size = 0

    def add(self, data):
        if isinstance(data, np.ndarray):
            data = data.tobytes()
        reference = [self._size, len(data)]
        padding = -len(data) % 4  # TypedArray 需要對齊
        self._chunks.append(data + b"\0" * padding)
        self._size += len(data) + padding
        return reference

    def to_bytes(self):
        return b"".join(self._chunks)


# --- 紋理 ---
def _encode_webp(image):
    buffer = io.BytesIO()
    # exact 保留全透明像素的顏色，避免去背邊緣出現雜色
    image.save(buffer, "WEBP", quality=WEBP_QUALITY, method=4, exact=True)
    return buffer.getvalue()


def _load_texture(filename):
    """返回 (WebP 資料, 是否有透明像素)；檔案不存在或無法讀取時返回 None。"""
    path = os.path.join(TEXTURE_DIR, filename)
    if not os.path.isfile(path):
        return None
    try:
        with Image.open(path) as source:
            image = source.convert("RGBA")
    except Exception as e:
        print(f"警告: 無法讀取紋理 '{path}': {e}")
        return None
    has_alpha = image.getextrema()[3][0] < 255
    if not has_alpha:
        image = image.convert("RGB")
    image.thumbnail((MAX_TEXTURE_SIZE, MAX_TEXTURE_SIZE), Image.LANCZOS)
    return _encode_webp(image), has_alpha


class TextureSet:
    def __init__(self, filenames, images):
        unique = sorted({name for name in filenames if name})
        with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
            loaded = dict(zip(unique, pool.map(_load_texture, unique)))
        self.missing = [name for name in unique if loaded[name] is None]
        self.entries = []
        self._index = {}
        for name in unique:
            if loaded[name] is not None:
                data, has_alpha = loaded[name]
                self._index[name] = len(self.entries)
                self.entries.append({"image": images.add(data), "alpha": has_alpha})

    def index(self, filename):
        """返回紋理編號；沒有紋理時返回 -1。"""
        return self._index.get(filename, -1)


# --- 幾何 ---
def _with_normals(vertices):
    """樹的頂點沒有法線，補上朝上的法線（與 TREE_FRAGMENT_SHADER 相同）。"""
    if vertices.shape[1] == 8:
        return vertices
    up = np.tile((0.0, 1.0, 0.0), (len(vertices), 1))
    return np.hstack([vertices[:, :3], up, vertices[:, 3:]])


def _triangles_with_normals(vertices):
    triangles = vertices[:, :3].reshape(-1, 3, 3)
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    valid = lengths > 1e-9
    return triangles[valid], normals[valid] / lengths[valid, None]


def _share_coplanar_area(a, b):
    """兩個物件是否有共面且面積重疊的三角形；只碰到邊緣不算。"""
    triangles_a, normals_a = a
    triangles_b, normals_b = b
    parallel = np.abs(normals_a @ normals_b.T) > 0.99999
    offsets = np.einsum("ik,ijk->ij", normals_a, triangles_b[None, :, 0] - triangles_a[:, None, 0])
    for i, j in np.argwhere(parallel & (np.abs(offsets) < COPLANAR_TOLERANCE)):
        separated = False
        for triangle in (triangles_a[i], triangles_b[j]):  # 分離軸定理
            for edge in np.roll(triangle, -1, axis=0) - triangle:
                axis = np.cross(normals_a[i], edge)
                axis /= np.linalg.norm(axis)
                range_a, range_b = triangles_a[i] @ axis, triangles_b[j] @ axis
                if min(range_a.max(), range_b.max()) - max(range_a.min(), range_b.min()) < 0.02:
                    separated = True
                    break
            if separated:
                break
        if not separated:
            return True
    return False


def _coplanar_levels(order, group_of, arrays):
    """
    依繪製順序給每個物件一個層級：與先畫的不同材質物件共面重疊時，層級比對方高。
    瀏覽器依層級把後畫的面略微推遠，讓先畫的穩定勝出（桌面版 GL_LESS 的結果）。
    """
    low = np.array([v[:, :3].min(axis=0) for v in arrays]) - COPLANAR_TOLERANCE
    high = np.array([v[:, :3].max(axis=0) for v in arrays]) + COPLANAR_TOLERANCE
    faces = {}
    levels = np.zeros(len(arrays), dtype=int)
    drawn = np.zeros(len(arrays), dtype=bool)
    for i in order:
        touching = drawn & (group_of != group_of[i]) & np.all((low <= high[i]) & (high >= low[i]), axis=1)
        for j in np.flatnonzero(touching):
            if levels[j] < levels[i]:
                continue  # 層級已經比對方高
            for k in (i, j):
                if k not in faces:
                    faces[k] = _triangles_with_normals(arrays[k])
            if _share_coplanar_area(faces[i], faces[j]):
                levels[i] = min(levels[j] + 1, MAX_COPLANAR_LEVEL)
        drawn[i] = True
    return levels


def _export_objects(scene, textures, geometry):
    exported = []
    for attr, world_vertices, file_index, fallback_color in OBJECT_SPECS:
        entries = getattr(scene, attr)
        arrays, materials = [], []
        for line_id, data in entries:
            try:
                vertices = _with_normals(world_vertices(data))
            except Exception as e:
                print(f"警告: 匯出 {attr} 時略過 {line_id}: {e}")
                continue
            if len(vertices) and np.isfinite(vertices).all():
                arrays.append(vertices)
                materials.append(textures.index(data[file_index]))
        if not arrays:
            continue
        plan = plan_batches(materials, [v[:, :3].min(axis=0) for v in arrays], [v[:, :3].max(axis=0) for v in arrays])
        order, groups, first = [], [], 0
        group_of = np.empty(len(arrays), dtype=int)
        for group, (texture_index, indices) in enumerate(plan):
            count = sum(len(arrays[i]) for i in indices)
            order.extend(indices)
            group_of[indices] = group
            groups.append([first, count, texture_index])
            first += count
        merged = np.concatenate([arrays[i] for i in order])
        levels = _coplanar_levels(order, group_of, arrays)
        normals = np.empty((len(merged), 4), dtype=np.int8)  # 第四欄是共面層級
        normals[:, 3] = np.repeat(levels[order], [len(arrays[i]) for i in order])
        normals[:, :3] = np.round(np.clip(merged[:, 3:6], -1, 1) * 127)
        exported.append({
            "kind": attr,
            "color": list(fallback_color),
            "groups": groups,  # [起始頂點, 頂點數, 紋理編號]，須依序繪製
            "position": geometry.add(merged[:, :3].astype(np.float32)),
            "normal": geometry.add(normals),
            "uv": geometry.add(merged[:, 6:8].astype(np.float32)),
        })
    return exported


def _export_track(track, geometry):
    """軌道外觀，以及行駛用的路線取樣點 [里程, x, y, z, 朝向 x, 朝向 z]。"""
    ballast, rails, branches, path = [], [], [], []
    distance = 0.0
    for segment in track.segments:
        if not segment.ballast_vertices:  # 平常在建立 OpenGL 緩衝區時才產生
            segment._generate_render_vertices()
        sources = [(segment.ballast_vertices, segment.rail_left_vertices, segment.rail_right_vertices)]
        for branch in segment.visual_branches:
            sources.append((branch.get("ballast_vertices"), branch.get("rail_left_vertices"), branch.get("rail_right_vertices")))
            if branch.get("points"):
                branches.append(np.asarray(branch["points"], dtype=float)[:, [0, 2]].round(2).tolist())
        for ballast_vertices, *rail_strips in sources:
            if ballast_vertices:
                ballast.append(np.array(ballast_vertices, dtype=np.float32).reshape(-1, 3))
            for strip in rail_strips:
                if strip:
                    points = np.array(strip, dtype=np.float32).reshape(-1, 3)
                    rails.append(np.stack([points[:-1], points[1:]], axis=1).reshape(-1, 3))
        if segment.points and segment.length > 0:
            stations = distance + np.linspace(0.0, segment.length, len(segment.points))
            path.append(np.column_stack([stations, np.asarray(segment.points), np.asarray(segment.orientations)]))
        distance += segment.length
    empty = np.zeros((0, 3), dtype=np.float32)
    return {
        "length": float(track.total_length),
        "path": geometry.add((np.concatenate(path) if path else np.zeros((0, 6))).astype(np.float32)),
        "ballast": geometry.add(np.concatenate(ballast) if ballast else empty),
        "rails": geometry.add(np.concatenate(rails) if rails else empty),
        "branches": branches,
        "ballastColor": list(renderer.BALLAST_COLOR),
        "railColor": list(renderer.RAIL_COLOR),
    }


# --- 背景 ---
def _background_files(info):
    if not info:
        return []
    if info.get("type") == "skydome":
        return [info.get("file")]
    if info.get("type") == "skybox":
        return [f"{info.get('base_name')}_{suffix}.png" for suffix in SKYBOX_SUFFIXES]
    return []


def _export_background(info, textures):
    indices = [textures.index(name) for name in _background_files(info)]
    if not indices or -1 in indices:
        return None
    return {"type": info["type"], "textures": indices}


# --- 小地圖 ---
def _footprints(scene):
    """建築與屋頂在地面的投影輪廓 [[x, z, x, z, ...], ...]。"""
    outlines = []
    for attr in ("buildings", "gableroofs", "flexroofs"):
        world_vertices = next(spec[1] for spec in OBJECT_SPECS if spec[0] == attr)
        for _line_id, data in getattr(scene, attr):
            try:
                points = np.unique(np.round(world_vertices(data)[:, [0, 2]], 2), axis=0)
                hull = minimap_renderer.calculate_2d_convex_hull([tuple(p) for p in points.tolist()])
            except Exception:
                continue  # 無法計算的物件已在匯出幾何時警告
            if hull is not None and len(hull) >= 3:
                outlines.append([round(float(c), 2) for p in hull for c in p[:2]])
    return outlines


def _export_maps(scene, images):
    """主底圖與 addmap 額外底圖，依疊放順序。"""
    if not scene.track.segments:
        return []
    entries = list(scene.extra_maps)
    if scene.map_filename and scene.map_world_scale > 1e-6:
        entries.insert(0, (scene.map_filename, scene.map_world_center_x, scene.map_world_center_z, scene.map_world_scale))
    exported = [_export_map_image(scene, images, *entry) for entry in entries]
    return [entry for entry in exported if entry]


def _export_map_image(scene, images, filename, center_x, center_z, scale):
    """裁切並縮小底圖；小地圖以 +X 向左、+Z 向上顯示，與底圖方向一致。"""
    path = os.path.join(TEXTURE_DIR, filename)
    if not os.path.isfile(path):
        print(f"警告: 找不到小地圖底圖 '{path}'。")
        return None
    points = np.concatenate([np.asarray(s.points, dtype=float) for s in scene.track.segments if s.points])
    try:
        with Image.open(path) as image:
            left_x = center_x + image.width * scale / 2.0
            top_z = center_z + image.height * scale / 2.0
            box = (max(0, int((left_x - points[:, 0].max() - MINIMAP_MARGIN) / scale)),
                   max(0, int((top_z - points[:, 2].max() - MINIMAP_MARGIN) / scale)),
                   min(image.width, math.ceil((left_x - points[:, 0].min() + MINIMAP_MARGIN) / scale)),
                   min(image.height, math.ceil((top_z - points[:, 2].min() + MINIMAP_MARGIN) / scale)))
            if box[0] >= box[2] or box[1] >= box[3]:
                return None  # 路線在底圖範圍外
            cropped = image.crop(box).convert("RGBA")
    except Exception as e:
        print(f"警告: 無法讀取小地圖底圖 '{path}': {e}")
        return None
    cropped.thumbnail((MAX_MINIMAP_SIZE, MAX_MINIMAP_SIZE), Image.LANCZOS)
    return {"image": images.add(_encode_webp(cropped)),
            "leftX": left_x - box[0] * scale, "topZ": top_z - box[1] * scale,
            "width": (box[2] - box[0]) * scale, "height": (box[3] - box[1]) * scale}


def _uses_osm(scene):
    if scene.geo_anchor is not None or scene.extra_maps:
        return True
    return any("osm" in str(line_id).lower() for line_id, _data in scene.buildings)


# --- 組成 HTML ---
def _read_web_file(*parts, binary=False):
    path = os.path.join(WEB_DIR, *parts)
    if binary:
        with open(path, "rb") as f:
            return f.read()
    with open(path, encoding="utf-8") as f:
        return f.read()


def _base64_gzip(data):
    return base64.b64encode(gzip.compress(data, 9, mtime=0)).decode("ascii")


def build_html(scene, title):
    """返回 (HTML 文字, 找不到的紋理檔名清單)。"""
    geometry, images = BinaryPack(), BinaryPack()

    backgrounds = [(0.0, scene.initial_background_info)] + list(scene.background_triggers)
    filenames = [data[file_index] for attr, _fn, file_index, _color in OBJECT_SPECS for _id, data in getattr(scene, attr)]
    for _distance, info in backgrounds:
        filenames += _background_files(info)
    textures = TextureSet(filenames, images)

    meta = {
        "title": title,
        "start": {"position": [float(v) for v in scene.start_position], "angle": float(scene.start_angle_deg)},
        "objects": _export_objects(scene, textures, geometry),
        "track": _export_track(scene.track, geometry),
        "textures": textures.entries,
        "backgrounds": [[float(d), _export_background(info, textures)] for d, info in backgrounds],
        "maps": _export_maps(scene, images),
        "footprints": _footprints(scene),
        "credit": "© OpenStreetMap contributors" if _uses_osm(scene) else "",
    }
    if not meta["objects"] and not scene.track.segments:
        raise ExportError("場景沒有軌道也沒有物件，沒有東西可以匯出。")

    header = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    header += b" " * (-len(header) % 4)
    replacements = {
        "%TITLE%": html.escape(title),
        "%THREE_LICENSE%": _read_web_file("vendor", "three.LICENSE").strip(),
        "%SCENE%": _base64_gzip(struct.pack("<I", len(header)) + header + geometry.to_bytes()),
        "%IMAGES%": base64.b64encode(images.to_bytes()).decode("ascii"),  # WebP 已壓縮過
        "%THREE_CORE%": _base64_gzip(_read_web_file("vendor", "three.core.js", binary=True)),
        "%THREE%": _base64_gzip(_read_web_file("vendor", "three.module.js", binary=True)),
        "%VIEWER%": _base64_gzip(_read_web_file("viewer.js", binary=True)),
    }
    # 逐段組合而非連續 replace，標題等內容才不會被當成佔位符
    page = _read_web_file("template.html")
    pieces = []
    while page:
        found = min(((page.find(key), key) for key in replacements if key in page), default=None)
        if found is None:
            pieces.append(page)
            break
        position, key = found
        pieces += [page[:position], replacements[key]]
        page = page[position + len(key):]
    return "".join(pieces), textures.missing


def export_scene(scene, output_path, title):
    """匯出場景並返回 (檔案大小, 找不到的紋理檔名清單)。"""
    page, missing = build_html(scene, title)
    data = page.encode("utf-8")
    temporary_path = output_path + ".tmp"
    try:
        with open(temporary_path, "wb") as f:
            f.write(data)
        os.replace(temporary_path, output_path)  # 寫入失敗時不會留下不完整的檔案
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
    return len(data), missing


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # 輸出導向檔案時為 cp950,遇到無法編碼的字不應中斷解析
    if len(argv) not in (2, 3):
        print("用法: python web_export.py 場景.txt [輸出.html]")
        return 2
    scene_path = argv[1]
    output_path = argv[2] if len(argv) == 3 else os.path.splitext(scene_path)[0] + ".html"
    scene = scene_parser.parse_scene_file(scene_path, load_textures=False)
    if scene is None:
        print(f"錯誤: 無法讀取場景 '{scene_path}'。")
        return 1
    try:
        size, missing = export_scene(scene, output_path, os.path.splitext(os.path.basename(scene_path))[0])
    except (ExportError, OSError) as e:
        print(f"錯誤: {e}")
        return 1
    if missing:
        print("找不到的紋理（以單色代替）: " + ", ".join(missing))
    print(f"已匯出 {output_path}（{size / 1e6:.1f} MB）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
