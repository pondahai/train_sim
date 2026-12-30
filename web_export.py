# web_export.py
"""把場景匯出成可離線開啟的單一 HTML。

幾何、貼圖、軌道路線與 Three.js 全部嵌在檔案內。顯示與操作都在 web/viewer.js，
這裡只輸出場景資料，因此修改網頁效果時不需要動到本檔。

命令列用法: python web_export.py scene.txt [輸出.html]
不需要 OpenGL context。
"""
import base64
import gzip
import hashlib
import html
import io
import itertools
import json
import math
import os
import re
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

import minimap_renderer
import renderer
import scene_parser
from sound_system import SOUND_DIR, VVVF_ROOT, vehicle_axles
from static_batching import plan_batches, cull_cells

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")
TEXTURE_DIR = "textures"  # 與其他模組相同，相對於工作目錄

MAX_TEXTURE_SIZE = 2048
MAX_MINIMAP_SIZE = 4096
MINIMAP_SKIP_TEXTURES = ("地面", "草地", "綠地", "河水", "泥灘", "枕木", "道碴")  # 地面類物件不畫在小地圖上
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
COPLANAR_CELL = 12.0  # 找附近物件用的格子邊長（公尺）
WEB_CULL_CELL = 500.0  # 網頁視野剔除的分區邊長
MAX_COPLANAR_LEVEL = 20
STATION_RADIUS = 40.0  # 軌道離站名看板中心多近才算經過該站（世界單位）
PLATFORM_GAP = 8.0  # 至少要有一面站名看板離軌道這麼近才算停靠站；並行的另一條路線的車站會比較遠
POSITION_SCALE = 2000  # 頂點座標每公尺的格數,取整誤差最多 0.25 公釐
UV_SCALE = 16384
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


class PartStore:
    """網頁邊開邊載入的小檔(分區與貼圖)。發佈成網站時各自成檔,離線單檔時接成一段。"""

    def __init__(self, external):
        self.external = external
        self.pack = BinaryPack()

    def add(self, data, suffix):
        if self.external is None:
            return self.pack.add(data)
        # 檔名是內容雜湊:沒改到的部分檔名不變,瀏覽器與 git 都不必重存
        path = f"data/parts/{hashlib.sha256(data).hexdigest()[:16]}{suffix}"
        self.external[path] = data
        return path


def _with_header(meta, pack):
    """[標頭長度][JSON 標頭][二進位資料],以 gzip 壓縮。"""
    header = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    header += b" " * (-len(header) % 4)
    return _gzip(struct.pack("<I", len(header)) + header + pack.to_bytes())


# --- 精簡存放 ---
# 相鄰頂點的數值很接近:先換成整數、只記與前一列的差,再把各位元組分開排列,gzip 才壓得小。
# 還原在 web/viewer.js 的 createReader。
def _byte_planes(rows):
    rows = np.ascontiguousarray(rows)
    return rows.view(np.uint8).reshape(len(rows), rows.shape[1] * rows.itemsize).T.tobytes()


def _pack_numbers(geometry, rows, scale):
    """存放 (n, 欄數) 的數值,精度為 1/scale;數值太大時自動降低精度,避免超出 32 位元。"""
    rows = np.asarray(rows, dtype=np.float64)
    largest = float(np.abs(rows).max()) if rows.size else 0.0
    if largest * scale > 2 ** 29:
        scale = 2 ** 29 / largest
    grid = np.round(rows * scale).astype(np.int64)
    steps = np.diff(grid, axis=0, prepend=np.zeros((1, grid.shape[1]), dtype=np.int64))
    zigzag = np.where(steps < 0, -2 * steps - 1, 2 * steps).astype("<u4")  # 正負交錯編號,小的差值高位元組才會是 0
    return {"data": geometry.add(_byte_planes(zigzag)), "width": grid.shape[1], "scale": scale}


def _pack_small(geometry, rows):
    """存放 (n, 欄數) 的 int8,完全不失真。"""
    steps = np.diff(rows.astype(np.int16), axis=0, prepend=np.zeros((1, rows.shape[1]), dtype=np.int16))
    return {"data": geometry.add(_byte_planes(steps.astype(np.int8))), "width": rows.shape[1]}


def _unique_corners(geometry, *columns):
    """
    每兩個三角形(6 個頂點)一組,組內重複的頂點只留一個。
    返回 (每列是否保留, 還原方式);還原方式的 patterns 是每種組合裡各頂點取第幾個保留的頂點。
    """
    rows = np.concatenate(columns, axis=1)
    size = 6 if len(rows) % 6 == 0 else 3
    groups = rows.reshape(len(rows) // size, size, rows.shape[1])
    first = np.tile(np.arange(size), (len(groups), 1))
    for i in range(1, size):
        for j in range(i - 1, -1, -1):
            first[(groups[:, i] == groups[:, j]).all(axis=1), i] = j
    patterns, which = np.unique(first, axis=0, return_inverse=True)
    # 6 個頂點最多只有 203 種組合,一個位元組放得下
    kept = first == np.arange(size)
    ranks = [[sorted(set(pattern)).index(corner) for corner in pattern] for pattern in patterns.tolist()]
    return kept.ravel(), {"patterns": ranks, "which": geometry.add(which.ravel().astype(np.uint8))}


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
    def __init__(self, filenames, store):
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
                base = os.path.basename(name)
                # 檔名「室內_」開頭的貼圖自帶燈光亮度,含「燈」者視為發光體
                glow = 0 if not base.startswith("室內_") else 1 if "燈" in base else 0.45
                self.entries.append({"image": store.add(data, ".webp"), "alpha": has_alpha, "glow": glow})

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
    first, second = np.nonzero(np.abs(normals_a @ normals_b.T) > 0.99999)
    offsets = np.einsum("ij,ij->i", normals_a[first], triangles_b[second, 0] - triangles_a[first, 0])
    coplanar = np.abs(offsets) < COPLANAR_TOLERANCE  # 只有法線平行的三角形對才算距離
    first, second = first[coplanar], second[coplanar]
    if not len(first):
        return False
    # 分離軸定理:所有候選的三角形對一起計算,任一對在六條邊的法線方向上都有重疊即為共面重疊
    a, b = triangles_a[first], triangles_b[second]
    edges = np.concatenate([np.roll(a, -1, axis=1) - a, np.roll(b, -1, axis=1) - b], axis=1)
    axes = np.cross(normals_a[first][:, None], edges)
    axes /= np.linalg.norm(axes, axis=2, keepdims=True)
    range_a, range_b = axes @ a.transpose(0, 2, 1), axes @ b.transpose(0, 2, 1)
    overlap = np.minimum(range_a.max(axis=2), range_b.max(axis=2)) - np.maximum(range_a.min(axis=2), range_b.min(axis=2))
    return bool((overlap >= 0.02).all(axis=1).any())


def _coplanar_levels(order, group_of, arrays):
    """
    依繪製順序給每個物件一個層級：與先畫的不同材質物件共面重疊時，層級比對方高。
    瀏覽器依層級把後畫的面略微推遠，讓先畫的穩定勝出（桌面版 GL_LESS 的結果）。
    """
    low = np.array([v[:, :3].min(axis=0) for v in arrays]) - COPLANAR_TOLERANCE
    high = np.array([v[:, :3].max(axis=0) for v in arrays]) + COPLANAR_TOLERANCE
    faces = {}
    levels = np.zeros(len(arrays), dtype=int)
    # 已畫的物件依平面格子登記，只跟附近的比；跨很多格的另外放一起，每次都比
    first = np.floor(low[:, [0, 2]] / COPLANAR_CELL).astype(int)
    last = np.floor(high[:, [0, 2]] / COPLANAR_CELL).astype(int)
    wide = np.prod(last - first + 1, axis=1) > 64
    cells, everywhere = {}, []
    for i in order:
        spots = [] if wide[i] else [(x, z) for x in range(first[i, 0], last[i, 0] + 1) for z in range(first[i, 1], last[i, 1] + 1)]
        if wide[i]:
            near = np.array([j for members in cells.values() for j in members] + everywhere, dtype=int)
        else:
            near = np.array([j for spot in spots for j in cells.get(spot, ())] + everywhere, dtype=int)
        near = np.unique(near)
        touching = near[(group_of[near] != group_of[i]) & np.all((low[near] <= high[i]) & (high[near] >= low[i]), axis=1)]
        for j in touching:
            if levels[j] < levels[i]:
                continue  # 層級已經比對方高
            for k in (i, j):
                if k not in faces:
                    faces[k] = _triangles_with_normals(arrays[k])
            if _share_coplanar_area(faces[i], faces[j]):
                levels[i] = min(levels[j] + 1, MAX_COPLANAR_LEVEL)
        if wide[i]:
            everywhere.append(i)
        for spot in spots:
            cells.setdefault(spot, []).append(i)
    return levels


def _export_objects(scene, textures, store):
    """
    返回 (物件種類清單, 分區清單)。同一格、同一可視距離的各類物件合成一個分區檔,網頁依行車位置逐區載入。
    分區清單依格子排序,網頁依這個順序繪製。
    """
    exported, zones = [], {}
    far_views = scene.far_views  # farview 之後的物件依可視距離另外成組
    for attr, world_vertices, file_index, fallback_color, view in (
            (*spec, view) for spec in OBJECT_SPECS for view in [0.0, *sorted(set(far_views.values()))]):
        entries = [entry for entry in getattr(scene, attr) if far_views.get(entry[0], 0.0) == view]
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
        order = []
        group_of = np.empty(len(arrays), dtype=int)
        for group, (_texture_index, indices) in enumerate(plan):
            order.extend(indices)
            group_of[indices] = group
        levels = _coplanar_levels(order, group_of, arrays)
        # 共面的先後已記在層級裡，不必再靠繪製順序，同紋理的物件全部合併以減少繪製次數
        # 依平面分區分開，網頁只畫視野內的分區
        low = np.array([v[:, :3].min(axis=0) for v in arrays])
        high = np.array([v[:, :3].max(axis=0) for v in arrays])
        cells = cull_cells(low, high, WEB_CULL_CELL)
        order.sort(key=lambda i: (cells[i], materials[i]))
        for cell, members in itertools.groupby(order, key=lambda i: cells[i]):
            members = list(members)
            zone_low, zone_high = low[members].min(axis=0), high[members].max(axis=0)
            groups, first = [], 0
            for texture_index, indices in itertools.groupby(members, key=lambda i: materials[i]):
                count = sum(len(arrays[i]) for i in indices)
                groups.append([first, count, texture_index])
                first += count
            merged = np.concatenate([arrays[i] for i in members])
            normals = np.empty((len(merged), 4), dtype=np.int8)  # 第四欄是共面層級
            normals[:, 3] = np.repeat(levels[members], [len(arrays[i]) for i in members])
            normals[:, :3] = np.round(np.clip(merged[:, 3:6], -1, 1) * 127)
            zone = zones.setdefault((cell, view), {"pack": BinaryPack(), "parts": [], "low": [], "high": []})
            pack = zone["pack"]
            kept, corners = _unique_corners(pack, merged[:, :3].astype(np.float32), normals, merged[:, 6:8].astype(np.float32))
            zone["low"].append(zone_low)
            zone["high"].append(zone_high)
            zone["parts"].append({
                "object": len(exported),
                # 包圍球 [x, y, z, 半徑],供視野剔除
                "sphere": [*((zone_low + zone_high) / 2).round(1).tolist(), round(float(np.linalg.norm(zone_high - zone_low)) / 2 + .2, 1)],
                "groups": groups,  # [起始頂點, 頂點數, 紋理編號]
                "corners": corners,
                "position": _pack_numbers(pack, merged[kept, :3], POSITION_SCALE),
                "normal": _pack_small(pack, normals[kept]),
                "uv": _pack_numbers(pack, merged[kept, 6:8], UV_SCALE),
            })
        exported.append({
            "kind": attr,
            **({"far": view} if view else {}),
            "color": list(fallback_color),
            "textures": sorted(set(materials)),
        })
    listed = []
    for (_cell, view), zone in sorted(zones.items(), key=lambda item: item[0]):
        low, high = np.min(zone["low"], axis=0), np.max(zone["high"], axis=0)
        listed.append({
            "file": store.add(_with_header(zone["parts"], zone["pack"]), ".bin"),
            "bounds": [math.floor(low[0]), math.floor(low[2]), math.ceil(high[0]), math.ceil(high[2])],
            **({"far": view} if view else {}),
            "textures": sorted({texture for part in zone["parts"] for _first, _count, texture in part["groups"]} - {-1}),
        })
    return exported, listed


def _split_routes(track):
    """軌道不相接或行駛方式改變處分成不同路線,依行車順序返回 [(起點里程, 終點里程, 是否倒開, [軌道段, ...], 行車起點里程, 是否列入選站), ...]。

    前兩項是場景里程。start 標了 both 的軌道列兩筆:先開到終點,再沿同一軌開回來;因此行車里程會比軌道總長多出回程。
    """
    routes, distance, end = [], 0.0, None
    for segment in track.segments:
        if (end is None or np.linalg.norm(np.asarray(segment.start_pos) - end) > 0.01
                or segment.route_mode != routes[-1][2]):
            routes.append([distance, distance, segment.route_mode, []])
        distance += segment.length
        routes[-1][1] = distance
        routes[-1][3].append(segment)
        end = np.asarray(segment.points[-1]) if segment.points else end
    result, travelled = [], 0.0
    for start, stop, mode, segments in routes:
        for reversed_ in (False, True) if mode == "both" else (mode == "reverse",):
            result.append((start, stop, reversed_, segments, travelled, mode != "spare"))
            travelled += stop - start
    return result


def _travel_distance(route, distance):
    """場景里程換算成在 route 上的行車里程;倒開的路線首尾對調。"""
    start, stop, reversed_, _segments, travelled, _listed = route
    return travelled + (stop - distance if reversed_ else distance - start)


def _travel_distances(routes, distance):
    """場景里程換算成行車里程的清單;往返共用的軌道有兩個。"""
    last = routes[-1][1] if routes else 0.0
    return [_travel_distance(route, distance) for route in routes
            if route[0] <= distance < route[1] or distance == last == route[1]]


def _travel_backgrounds(routes, backgrounds):
    """把 [(場景里程, 背景), ...] 換成依行車里程切換的清單。背景是「從這裡往後」生效,倒開時要改以區間對調。"""
    if all(route[0] == route[4] and not route[2] for route in routes):
        return backgrounds
    result = []
    for route in routes:
        start, stop, reversed_ = route[:3]
        # 這條路線起點已生效的背景,加上途中的切換點
        spans = [[start, info] for distance, info in backgrounds if distance <= start + 0.001][-1:]
        spans += [[distance, info] for distance, info in backgrounds if start + 0.001 < distance < stop - 0.001]
        if reversed_:
            ends = [distance for distance, _info in spans[1:]] + [stop]
            spans = [[end, info] for end, (_distance, info) in zip(ends, spans)][::-1]
        result += [[_travel_distance(route, distance), info] for distance, info in spans]
    return result


def _export_track(track, geometry):
    """軌道外觀，以及行駛用的路線取樣點 [里程, x, y, z, 朝向 x, 朝向 z]。"""
    ballast, rails, branches, path = [], [], [], []
    routes, distance = _split_routes(track), 0.0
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
    path = np.concatenate(path) if path else np.zeros((0, 6))
    travel, rows_of, row = [], {}, 0
    for route in routes:
        start, stop, reversed_, segments, travelled, _listed = route
        if start not in rows_of:  # 往返共用的軌道,回程取同一批取樣點
            count = sum(len(segment.points) for segment in segments if segment.points and segment.length > 0)
            rows_of[start] = path[row:row + count]
            row += count
        rows = rows_of[start]
        if reversed_:  # 由終點開往起點:順序與里程對調,車頭轉向
            rows = rows[::-1] * [-1, 1, 1, 1, -1, -1] + [travelled + stop, 0, 0, 0, 0, 0]
        else:
            rows = rows + [travelled - start, 0, 0, 0, 0, 0]
        travel.append(rows)
    empty = np.zeros((0, 3), dtype=np.float32)
    ballast = np.concatenate(ballast) if ballast else empty
    kept, corners = _unique_corners(geometry, ballast)
    return {
        "length": float(routes[-1][4] + routes[-1][1] - routes[-1][0]) if routes else 0.0,  # 行車里程,含往返共用軌道的回程
        "path": geometry.add((np.concatenate(travel) if travel else path).astype(np.float32)),
        "ballastCorners": corners,
        "ballast": _pack_numbers(geometry, ballast[kept], POSITION_SCALE),
        "rails": _pack_numbers(geometry, np.concatenate(rails) if rails else empty, POSITION_SCALE),
        "branches": branches,
        "breaks": [round(float(route[4]), 3) for route in routes[1:]],  # 軌道不相接處的里程，把整條里程分成數條路線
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
    result = {"type": info["type"], "textures": indices}
    if info.get("sun"):
        result["sun"] = list(info["sun"])  # [方位, 仰角]
    return result


# --- 小地圖 ---
def _footprints(scene, geometry):
    """建築與屋頂在地面的投影輪廓:所有輪廓的點 (x, z) 接成一串,sizes 是每個輪廓的點數。"""
    outlines = []
    for attr in ("buildings", "gableroofs", "flexroofs"):
        world_vertices = next(spec[1] for spec in OBJECT_SPECS if spec[0] == attr)
        file_index = next(spec[2] for spec in OBJECT_SPECS if spec[0] == attr)
        for _line_id, data in getattr(scene, attr):
            if data[0] == "terrain":
                continue  # 地形面的外框會蓋住整片地圖
            if any(word in (data[file_index] or "") for word in MINIMAP_SKIP_TEXTURES):
                continue
            try:
                points = np.unique(np.round(world_vertices(data)[:, [0, 2]], 2), axis=0)
                hull = minimap_renderer.calculate_2d_convex_hull([tuple(p) for p in points.tolist()])
            except Exception:
                continue  # 無法計算的物件已在匯出幾何時警告
            if hull is not None and len(hull) >= 3:
                outlines.append(np.array([p[:2] for p in hull], dtype=float))
    return {
        "sizes": [len(outline) for outline in outlines],
        "points": _pack_numbers(geometry, np.concatenate(outlines) if outlines else np.zeros((0, 2)), 100),
    }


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


def _gzip(data):
    return gzip.compress(data, 9, mtime=0)


def _base64(data):
    return base64.b64encode(data).decode("ascii")


def _export_stations(scene):
    """列出路線依序經過的車站 [{"name", "distance"}],供跳站使用。

    車站位置取自站名看板(貼圖檔名為「站名看板單」,前面可加「室內_」)的平均中心,
    往返各經過一次就各列一筆;軌道不相接處視為另一條路線,也分開列。備用軌(start 標了 spare)不列。
    """
    signs = {}
    file_index = next(index for attr, _fn, index, _color in OBJECT_SPECS if attr == "buildings")
    for _id, data in scene.buildings:
        found = re.fullmatch(r"(?:室內_)?(.+站)看板單", os.path.splitext(os.path.basename(data[file_index] or ""))[0])
        if found:
            signs.setdefault(found[1], []).append((data[1], data[3]))
    routes, samples = _split_routes(scene.track), []
    for route, (distance, _stop, _reversed, segments, _travelled, listed) in enumerate(routes):
        if not listed:
            continue
        for segment in segments:
            for offset in np.arange(0.0, segment.length, 2.0):
                position, _forward = segment.get_position_orientation(offset)
                samples.append((distance + offset, position[0], position[2], route))
            distance += segment.length
    if not samples:
        return []
    samples = np.array(samples)
    stops = []
    for name, centers in signs.items():
        if min(np.hypot(*(samples[:, 1:3] - center).T).min() for center in centers) > PLATFORM_GAP:
            continue
        gap = np.hypot(*(samples[:, 1:3] - np.mean(centers, axis=0)).T)
        near = np.flatnonzero(gap < STATION_RADIUS)
        for visit in np.split(near, np.flatnonzero((np.diff(samples[near, 0]) > 200.0) | (np.diff(samples[near, 3]) > 0)) + 1):
            if len(visit):
                distance, route = samples[visit[gap[visit].argmin()]][[0, 3]]
                stops.append({"name": name, "distance": round(float(_travel_distance(routes[int(route)], distance)), 1)})
    return sorted(stops, key=lambda stop: stop["distance"])


def _sound_credits(names):
    """返回 sounds/標示.txt 中 names 用到的項目:[標題, 作者, 來源網址, 授權, 授權網址, 修改說明]。"""
    try:
        with open(os.path.join(SOUND_DIR, "標示.txt"), encoding="utf-8") as f:
            rows = [[part.strip() for part in line.split("|")] for line in f if not line.startswith("#")]
    except OSError:
        return []
    return [row[1:] for row in rows if len(row) == 7 and row[0] in names]


def _export_sounds(scene, geometry):
    """返回 (網頁用的聲音資料, 找不到的音效檔名清單)。沒有任何 sound 指令時仍附上列車行駛聲。"""
    names = sorted({data[7] for _id, data in scene.sounds})
    routes = _split_routes(scene.track)
    joints = sorted((travelled, level, sound) for station, level, sound in scene.track.find_turnout_joints()
                    for travelled in _travel_distances(routes, station))
    names += sorted({sound for _station, _level, sound in joints} - set(names))
    vehicle = scene.vehicle_sound
    names += sorted({name for name, _volume in vehicle["files"].values()} - set(names))
    files, missing, index = [], [], {}
    for name in names:
        try:
            with open(os.path.join(SOUND_DIR, name), "rb") as f:
                index[name] = len(files)
                files.append(geometry.add(f.read()))
        except OSError:
            missing.append(name)
    return {
        "files": files,
        "credits": _sound_credits(index),
        "sources": [[index[data[7]], *(round(v, 2) for v in data[1:6]), data[6] == "loop"]
                    for _id, data in scene.sounds if data[7] in index],
        "joints": [[round(station, 2), round(level, 3), index[sound]] for station, level, sound in joints if sound in index],  # 岔軌
        "axles": [[round(offset, 2), round(level, 3)] for offset, level in vehicle_axles(scene.vehicle)],
        "vehicle": {key: [index[name], volume] for key, (name, volume) in vehicle["files"].items() if name in index},
        "vvvf": {"base": VVVF_ROOT / vehicle["motor_hz"], "step": vehicle["step"], "notes": vehicle["notes"],
                 "modes": sorted(vehicle["modes"], reverse=True)},
    }, missing


def build_html(scene, title, external=None, links=()):
    """返回 (HTML 文字, 找不到的紋理與音效檔名清單)。

    external 為 dict 時,場景、分區與貼圖資料不嵌入 HTML,改以 {相對路徑: 內容} 放進 external,
    由呼叫端寫在 HTML 旁邊;這種網頁必須經由網站開啟。
    links 是同一個網站裡其他路線的 (名稱, 網址),列在選站面板最上面。
    """
    geometry, store = BinaryPack(), PartStore(external)
    sound_files, map_data = BinaryPack(), BinaryPack()  # 開場後才載入,見 web/viewer.js 的 loadLater

    backgrounds = [(0.0, scene.initial_background_info)] + list(scene.background_triggers)
    filenames = [data[file_index] for attr, _fn, file_index, _color in OBJECT_SPECS for _id, data in getattr(scene, attr)]
    for _distance, info in backgrounds:
        filenames += _background_files(info)
    textures = TextureSet(filenames, store)

    sounds, missing_sounds = _export_sounds(scene, sound_files)
    objects, zones = _export_objects(scene, textures, store)
    meta = {
        "title": title,
        "start": {"position": [float(v) for v in scene.start_position], "angle": float(scene.start_angle_deg)},
        "objects": objects,
        "zones": zones,
        "track": _export_track(scene.track, geometry),
        "stations": _export_stations(scene),
        "vehicle": scene.vehicle,
        "links": [{"title": text, "href": href} for text, href in links],
        "sounds": sounds,
        "textures": textures.entries,
        "backgrounds": [[float(d), _export_background(info, textures)] for d, info in _travel_backgrounds(_split_routes(scene.track), backgrounds)],
        "maps": _export_maps(scene, map_data),
        "footprints": _footprints(scene, map_data),
        "credit": "© OpenStreetMap contributors" if _uses_osm(scene) else "",
    }
    if not meta["objects"] and not scene.track.segments:
        raise ExportError("場景沒有軌道也沒有物件，沒有東西可以匯出。")

    replacements = {"%PARTS%": _base64(store.pack.to_bytes()) if external is None else ""}  # 內容都已各自壓縮過
    for key, path, data in (
            ("SCENE", "data/scene.bin", _with_header(meta, geometry)),
            ("SOUNDS", "data/sounds.bin", _gzip(sound_files.to_bytes())),
            ("MAP", "data/map.bin", _gzip(map_data.to_bytes()))):
        if external is None:
            source, content = "", _base64(data)
        else:
            external[path] = data
            # 網址帶內容雜湊,更新後瀏覽器才不會沿用舊的快取
            source, content = f"{path}?v={hashlib.sha256(data).hexdigest()[:12]}", ""
        replacements[f"%{key}_SRC%"], replacements[f"%{key}%"] = source, content
    replacements.update({
        "%TITLE%": html.escape(title),
        "%THREE_LICENSE%": _read_web_file("vendor", "three.LICENSE").strip(),
        "%THREE_CORE%": _base64(_gzip(_read_web_file("vendor", "three.core.js", binary=True))),
        "%THREE%": _base64(_gzip(_read_web_file("vendor", "three.module.js", binary=True))),
        "%VIEWER%": _base64(_gzip(_read_web_file("viewer.js", binary=True))),
    })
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
    return "".join(pieces), textures.missing + missing_sounds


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
