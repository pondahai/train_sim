"""紅毛城.txt、領事官邸.txt:淡水紅毛城主堡與前清英國領事官邸(各自獨立的場景,原點在建物中心的地面)。

由使用者自己的 Wolfenstein: ET 地圖(https://github.com/pondahai/et-honmao-taipei)轉換,參數是該專案的資料夾:
    venv/Scripts/python tools/scene_gen/honmao.py <et-honmao-taipei 資料夾>
    venv/Scripts/python tools/scene_gen/honmao.py --tex          只重畫貼圖
原地圖由凸方塊組成,保留在 data/honmao.col.bin。直角塊寫成 building,上下底平行的斜面塊寫成 flexroof,
其餘的塊把看得到的面做成薄板(也是 flexroof),拱圈曲面沿寬度切片。從外面看不到的塊不輸出。
只轉建築,不轉地形與植物;貼圖自己畫,不用原地圖的。
比例:主堡 0.5、官邸 0.6,由平面大小對照 OSM 輪廓(© OpenStreetMap contributors, ODbL)估計。
場景的 +X 是西、+Z 是北;實際建物再偏 16 度,匯入主場景時用角度參數轉。
"""
import collections
import itertools
import json
import math
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FOLDER = "沿線/"
# 檔名: (標題, 原地圖範圍 x0 x1 z0 z1, 比例, 地面在原地圖的高度)
SITES = {
    "紅毛城.txt": ("紅毛城主堡", (80, 130, -110, -50), 0.5, 27.0),
    "領事官邸.txt": ("前清英國領事官邸", (95, 165, -30, 35), 0.6, 27.5),
}
TURN = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)       # 原地圖 +x 朝北、+z 朝東 → 場景 +X 西、+Z 北
SKIP = "sandy", "dirt", "leaves", "grass", "_wet", "pavement"     # 地形、植物、圍籬
# 原貼圖名稱的一部分 → 材質,先符合的先用
MATERIALS = [("redbrick", "磚"), ("hon_mao_wall", "紅牆"), ("roof_wa", "瓦"), ("stucco", "灰泥"), ("mroof", "灰泥"),
             ("roughbrick", "石"), ("bankwall", "石"), ("mat_wall", "石"), ("cathedrale", "石"), ("bars", "深色"), ("metal", "深色"), ("cable", "深色"),
             ("door", "木"), ("wood", "木"), ("floor", "石")]
CELL = {"磚": (1.0, 4.0), "瓦": (1.5, 8.0)}                       # flexroof 每面取貼圖的 1/4 × 1/3;一格代表幾公尺
NEAR = 4e-3                                                      # 原地圖單位(約 1 公尺)的容許誤差


# ---------------------------------------------------------------- 讀原地圖
def load_triangles(folder):
    """看得到的三角形與貼圖名稱"""
    info = json.load(open(os.path.join(folder, "data", "honmao.json"), encoding="utf-8"))
    raw = open(os.path.join(folder, "data", "honmao.bin"), "rb").read()
    corners, names = [], []
    for batch in info["batches"]:
        points = np.frombuffer(raw, "<f4", batch["numVerts"] * 3, batch["posOffset"]).reshape(-1, 3)
        index = np.frombuffer(raw, "<u4", batch["numIndices"], batch["idxOffset"])
        corners.append(points[index.reshape(-1, 3)])
        names += [batch["texName"].replace("textures/", "")] * (len(index) // 3)
    return np.concatenate(corners).astype(float), np.array(names), info


def load_brushes(folder):
    """實心凸方塊:每塊是 [法線 3, 距離] 的平面陣列,法線朝外"""
    raw = open(os.path.join(folder, "data", "honmao.col.bin"), "rb").read()
    planes, nodes, leafs, leafbrushes, brushes, sides = struct.unpack("<6I", raw[:24])
    p = np.frombuffer(raw, "<f4", planes * 4, 24).reshape(-1, 4).astype(float)
    p = np.c_[p[:, 0], p[:, 2], -p[:, 1], p[:, 3] / 32]            # Quake 座標 → 網頁座標
    at = 24 + planes * 16 + nodes * 12 + leafs * 8 + leafbrushes * 4
    rows = np.frombuffer(raw, "<i4", brushes * 3, at).reshape(-1, 3)
    side = np.frombuffer(raw, "<i4", sides * 2, at + brushes * 12).reshape(-1, 2)
    return [np.unique(p[side[first:first + count, 0]].round(6), axis=0) for first, count, contents in rows if contents & 1]


def solid(planes):
    """凸方塊的頂點與各面:(頂點, [(法線, 依序的頂點編號)])"""
    found = []
    for three in itertools.combinations(planes, 3):
        three = np.array(three)
        if abs(np.linalg.det(three[:, :3])) > 1e-5:
            point = np.linalg.solve(three[:, :3], three[:, 3])
            if (planes[:, :3] @ point - planes[:, 3] < 2e-3).all():
                found.append(point)
    if len(found) < 4:
        return None
    points = np.unique(np.round(found, 3), axis=0)
    faces = []
    for plane in planes:
        on = np.flatnonzero(np.abs(points @ plane[:3] - plane[3]) < NEAR)
        if len(on) >= 3:
            faces.append((plane[:3], around(points, on, plane[:3])))
    return points, faces


def around(points, on, normal):
    """平面上的凸多邊形頂點,從外面看逆時針"""
    middle = points[on].mean(0)
    first = points[on[0]] - middle
    first /= np.linalg.norm(first)
    second = np.cross(normal, first)
    arm = points[on] - middle
    return on[np.argsort(np.arctan2(arm @ second, arm @ first))]


def area(polygon):
    return np.linalg.norm(np.cross(polygon[1:-1] - polygon[0], polygon[2:] - polygon[0]).sum(0)) / 2


class Block:
    def __init__(self, points, faces, textures):
        self.points, self.faces, self.textures = points, faces, textures   # textures:每面的原貼圖名稱,None 表示原地圖沒畫
        self.seen = np.zeros(len(faces))                                   # 每面從外面看得到的取樣點數


def read_blocks(folder, box):
    corners, names, info = load_triangles(folder)
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(normal, axis=1)
    keep = size > 1e-9
    corners, names, normal, size = corners[keep], names[keep], normal[keep] / size[keep, None], size[keep]
    centre = corners.mean(1)
    x0, x1, z0, z1 = box
    near = (centre[:, 0] > x0 - 2) & (centre[:, 0] < x1 + 2) & (centre[:, 2] > z0 - 2) & (centre[:, 2] < z1 + 2)
    corners, names, normal, size, centre = corners[near], names[near], normal[near], size[near], centre[near]
    used = np.zeros(len(corners), bool)
    blocks = []
    for planes in load_brushes(folder):
        body = solid(planes)
        if body is None:
            continue
        points, faces = body
        low, high = points.min(0), points.max(0)
        if low[0] < x0 or high[0] > x1 or low[2] < z0 or high[2] > z1:
            continue
        inside = (centre @ planes[:, :3].T - planes[:, 3] < NEAR).all(1)
        textures = []
        for out, ring in faces:
            flat = (normal @ out > 0.999) & (np.abs((centre - points[ring[0]]) @ out) < 6e-3)
            on = inside & flat
            used |= on
            weight = collections.Counter()
            # 原地圖會把相鄰方塊的面併成大三角形,三角形中心不一定在這一塊;改看這一面上的點落在哪個三角形
            flat = np.flatnonzero(flat & ~on)
            if not on.any() and len(flat):
                middle = points[ring].mean(0)
                for spot in [middle, *(middle * 0.4 + points[ring] * 0.6)]:
                    a, b, c = np.swapaxes(corners[flat], 0, 1)
                    hit = np.min([np.cross(q - p, spot - p) @ out for p, q in ((a, b), (b, c), (c, a))], 0) > -1e-4
                    for name in names[flat[hit][:1]]:
                        weight[str(name)] += 1
            for name, amount in zip(names[on], size[on]):
                weight[str(name)] += amount
            textures.append(weight.most_common(1)[0][0] if weight else None)
        shown = collections.Counter()
        for (_, ring), name in zip(faces, textures):
            if name:
                shown[name] += area(points[ring])
        if shown and not any(word in shown.most_common(1)[0][0] for word in SKIP):   # 只看面積最大的貼圖,牆塊也可能有一面是地面
            blocks.append(Block(points, faces, textures))
    blocks += doors(info, box)
    return blocks, corners[~used], names[~used]


def doors(info, box):
    """門是會動的子模型,座標相對於門軸"""
    x0, x1, z0, z1 = box
    for entity in info["entities"]:
        part = info["submodels"].get(entity.get("model", ""))
        if not part or not part["batches"] or "door" not in entity["classname"]:
            continue
        shift = np.array(entity.get("q3Origin", (0, 0, 0)), float)
        low, high = np.array(part["minsQ3"]) + shift, np.array(part["maxsQ3"]) + shift
        low, high = np.array((low[0], low[2], -high[1])) / 32, np.array((high[0], high[2], -low[1])) / 32
        if low[0] < x0 or high[0] > x1 or low[2] < z0 or high[2] > z1:
            continue
        sides = [(np.r_[axis * sign, limit @ (axis * sign)]) for axis in np.eye(3) for sign, limit in ((1, high), (-1, low))]
        points, faces = solid(np.array(sides))
        yield Block(points, faces, [part["batches"][0]["texName"].replace("textures/", "")] * 6)


def arches(corners, names):
    """拱圈曲面 → 沿寬度切片的凸塊;拱上方到拱頂高度之間(或拱圈本身的厚度)填滿"""
    corners = corners[names == "honmao/redbrick"]
    if not len(corners):
        return []
    points, index = np.unique(corners.reshape(-1, 3).round(2), axis=0, return_inverse=True)
    index = index.reshape(-1, 3)
    edges = np.r_[index[:, 0], index[:, 1]], np.r_[index[:, 1], index[:, 2]]
    count, label = connected_components(coo_matrix((np.ones(len(edges[0])), edges), shape=(len(points),) * 2), False)
    blocks = []
    for k in range(count):
        part = points[label == k]
        size = np.ptp(part, 0)
        along, through = (0, 2) if size[0] > size[2] else (2, 0)
        columns = collections.defaultdict(list)
        for point in part:
            columns[float(point[along])].append(point[1])
        if len(columns) < 5 or size[1] < 0.9 or size[through] < 0.3:   # 不是拱,或只是拱邊的平面
            continue
        crown = part[:, 1].max()
        steps = sorted((u, min(y), max(y) if max(y) - min(y) > 0.1 else crown) for u, y in columns.items())
        near, far = part[:, through].min(), part[:, through].max()
        for (u0, a0, b0), (u1, a1, b1) in zip(steps, steps[1:]):
            ends = [(u0, a0), (u0, max(b0, a0 + 0.02)), (u1, a1), (u1, max(b1, a1 + 0.02))]
            body = np.zeros((8, 3))
            for i, ((u, y), w) in enumerate(itertools.product(ends, (near, far))):
                body[i, along], body[i, 1], body[i, through] = u, y, w
            blocks.append(hull(body))
    return blocks


def hull(points):
    from scipy.spatial import ConvexHull
    planes = ConvexHull(points).equations
    planes = np.unique(np.c_[planes[:, :3], -planes[:, 3]].round(5), axis=0)
    points = np.unique(points, axis=0)
    faces = [(p[:3], around(points, np.flatnonzero(np.abs(points @ p[:3] - p[3]) < NEAR), p[:3])) for p in planes]
    return Block(points, faces, ["honmao/redbrick"] * len(faces))


# ---------------------------------------------------------------- 看不看得到
def look(blocks):
    """在每面撒點,從四周與上方的多個方向投影;被擋住的點不算。結果記在 Block.seen"""
    random = np.random.default_rng(1)
    spots, owner, facing = [], [], []
    for b, block in enumerate(blocks):
        for f, (normal, ring) in enumerate(block.faces):
            polygon = block.points[ring]
            for i in range(1, len(ring) - 1):
                p, q, r = polygon[0], polygon[i], polygon[i + 1]
                n = int(np.linalg.norm(np.cross(q - p, r - p)) / 2 * 60) + 2
                s, t = random.random((2, n))
                flip = s + t > 1
                s[flip], t[flip] = 1 - s[flip], 1 - t[flip]
                spots.append(p + s[:, None] * (q - p) + t[:, None] * (r - p))
                owner.append(np.full(n, (b << 8) + f))
                facing.append(np.broadcast_to(normal, (n, 3)))
    spots, owner, facing = np.concatenate(spots).astype(np.float32), np.concatenate(owner), np.concatenate(facing).astype(np.float32)
    keys, owner = np.unique(owner, return_inverse=True)
    best = np.zeros(len(keys))
    cell = 0.35
    for elevation in (-25, 0, 12, 32, 60, 89):
        for azimuth in np.arange(0, 360, 15 if elevation < 80 else 360) + elevation:
            e, a = math.radians(elevation), math.radians(azimuth)
            to = np.array((math.cos(e) * math.cos(a), math.sin(e), math.cos(e) * math.sin(a)), np.float32)
            right = np.array((-math.sin(a), 0, math.cos(a)), np.float32)
            up = np.cross(right, to)
            u, v, depth = spots @ right, spots @ up, spots @ to
            u, v = ((u - u.min()) / cell).astype(np.int64), ((v - v.min()) / cell).astype(np.int64)
            pixel = u * (v.max() + 1) + v
            front = np.full(pixel.max() + 1, -1e9, np.float32)
            np.maximum.at(front, pixel, depth)
            slope = np.clip(facing @ to, -1, 1)                                # 太斜的面一格內深度差太多,分不出前後,留給別的方向看
            clear = (slope > 0.4) & (depth > front[pixel] - 0.05 - 1.4 * cell * np.sqrt(1 - slope ** 2) / np.maximum(slope, 0.4))
            best = np.maximum(best, np.bincount(owner, clear, len(keys)))
    for key, n in zip(keys, best):
        blocks[key >> 8].seen[key & 255] = n


# ---------------------------------------------------------------- 寫成場景指令
def angles(axes):
    """三個軸(欄)→ rx、ry、rz;building 與 flexroof 的旋轉順序是 Ry Rx Rz。空場景的起始航向使 ry 差 180 度"""
    rx = math.degrees(math.asin(max(-1, min(1, -axes[1, 2]))))
    if abs(axes[1, 2]) > 0.99999:
        return rx, math.degrees(math.atan2(-axes[2, 0], axes[0, 0])) + 180, 0.0
    return rx, math.degrees(math.atan2(axes[0, 2], axes[2, 2])) + 180, math.degrees(math.atan2(axes[1, 0], axes[1, 1]))


def number(value, digits=3):
    text = ("%.*f" % (digits, value)).rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def material(name):
    for word, result in MATERIALS:
        if word in name:
            return result
    return "灰泥"


def as_building(points, faces):
    """直角塊 → (底面中心, 三軸, 寬深高);鉛直軸盡量朝上"""
    normals = np.array([n for n, _ in faces])
    dots = np.abs(normals @ normals.T)
    if len(faces) != 6 or not ((dots > 0.9999) | (dots < 3e-3)).all():
        return None
    up = normals[normals[:, 1].argmax()]
    side = normals[np.abs(normals @ up) < 0.01]
    z = side[side[:, 2].argmax()]
    axes = np.c_[np.cross(up, z), up, z]
    local = points @ axes
    low, high = local.min(0), local.max(0)
    return axes @ np.array(((low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2)), axes, (high - low)[[0, 2, 1]]


def as_flexroof(points, base, normal):
    """以 base 這面為下底 → (下底中心, 三軸, 下底寬長, 上底寬長, 高, 上底偏移);不合時為 None"""
    corners = points[base]
    if len(base) != 4:
        return None
    up = -normal
    depth = (points - corners[0]) @ up
    top = points[depth > NEAR]
    if np.ptp(depth[depth > NEAR]) > 8e-3 or len(top) not in (1, 2, 4):
        return None
    x, z = corners[1] - corners[0], corners[3] - corners[0]
    wide, long = np.linalg.norm(x), np.linalg.norm(z)
    if min(wide, long) < 0.01 or abs(x @ z) > 5e-3 * wide * long or np.linalg.norm(corners[2] - corners[1] - z) > 0.01:
        return None
    x = x / wide
    z = np.cross(x, up)
    a, b = top @ x, top @ z
    if len(top) == 2 and min(np.ptp(a), np.ptp(b)) > 5e-3:
        return None
    if len(top) == 4 and (np.minimum(a - a.min(), a.max() - a).max() > 5e-3 or np.minimum(b - b.min(), b.max() - b).max() > 5e-3):
        return None
    middle = corners.mean(0)
    offset = (a.min() + a.max()) / 2 - middle @ x, (b.min() + b.max()) / 2 - middle @ z
    return middle, np.c_[x, up, z], (wide, long), (np.ptp(a), np.ptp(b)), depth.max(), offset


def plates(polygon, normal, thick=0.04):
    """任意凸多邊形的面 → 幾片梯形或三角形薄板(flexroof 的寬是板厚)"""
    n = len(polygon)
    if n == 4:
        for i in range(2):
            p = np.roll(polygon, -i, 0)
            a, b = p[1] - p[0], p[2] - p[3]
            if np.linalg.norm(np.cross(a, b)) < 2e-3 * np.linalg.norm(a) * np.linalg.norm(b):
                if a @ a < b @ b:
                    p = np.roll(p, -2, 0)
                return [plate(p[0], p[1], p[2], p[3], normal, thick)]
    result = []
    for i in range(1, n - 1):
        three = np.array((polygon[0], polygon[i], polygon[i + 1]))
        lengths = np.linalg.norm(np.roll(three, -1, 0) - three, axis=1)
        p, q, r = np.roll(three, -lengths.argmax(), 0)
        if np.linalg.norm(np.cross(q - p, r - p)) > 1e-3:
            result.append(plate(p, q, r, r, normal, thick))
    return result


def plate(p, q, r, s, normal, thick):
    """下底 pq、上底 sr 的薄板,外表面在原來的面上"""
    z = (q - p) / np.linalg.norm(q - p)
    up = np.cross(normal, z)
    x = np.cross(up, z)
    middle = (p + q) / 2 - normal * thick / 2
    top = (r + s) / 2 - normal * thick / 2 - middle
    return middle, np.c_[x, up, z], (thick, np.linalg.norm(q - p)), (thick, np.linalg.norm(r - s)), top @ up, (0.0, top @ z)


def convert(blocks, scale, origin, tally):
    rows = []

    def place(point):
        return " ".join(number(v) for v in TURN @ (point - origin) * scale)

    def turned(axes):
        return " ".join(number(v % 360 if i == 1 else v) for i, v in enumerate(angles(TURN @ axes)))

    def box(shape, name, faces, seen):
        at, axes, size = shape
        wide, deep, high = size * scale
        kind = material(name)
        cell = CELL.get(kind, (2.0,))[0]
        # 每面重複次數只能設一組,依看得到最多的那一面決定
        views = collections.Counter()
        for (normal, _), n in zip(faces, seen):
            views[int(np.abs(normal @ axes).argmax())] += n
        main = views.most_common(1)[0][0]
        across, tall = {0: (deep, high), 1: (wide, deep), 2: (wide, high)}[main]
        base = (at - origin)[1] * scale / (3 * cell) if main != 1 else 0
        rows.append(("building", kind, "building %s %s %s %s %s %s%s.png %s %s 0 2 %s %s" % (
            place(at), turned(axes), number(max(wide, 0.01)), number(max(deep, 0.01)), number(max(high, 0.01)), FOLDER, "紅毛城_" + kind,
            number(at[0] * 0.37 % 1, 2), number((base - tall / (3 * cell)) % 1), number(max(across / cell, 0.05)), number(max(tall / cell, 0.05)))))

    def roof(shape, name):
        at, axes, bottom, top, high, offset = shape
        if high * scale < 0.005:                                 # 碎片
            return
        kind = material(name)
        size = CELL.get(kind)
        picture = "紅毛城_" + kind + ("_大" if size and max(bottom[1], high) * scale > math.sqrt(size[0] * size[1]) else "")
        rows.append(("flexroof", picture, "flexroof %s %s %s %s%s.png" % (
            place(at), turned(axes), " ".join(number(max(v * scale, 0.001)) for v in bottom) + " "
            + " ".join(number(v * scale) for v in top) + " " + number(high * scale), " ".join(number(v * scale) for v in offset) + " " + FOLDER, picture)))

    for block in blocks:
        votes = collections.Counter()
        for name, n in zip(block.textures, block.seen):
            if name:
                votes[name] += n
        if not votes or votes.most_common(1)[0][1] < 4:
            tally["看不到"] += 1
            continue
        main = votes.most_common(1)[0][0]
        tally[main] += 1
        shape = as_building(block.points, block.faces)
        if shape:
            box(shape, main, block.faces, block.seen)
            continue
        # 下底不會畫出來,選最不容易看到的面當下底
        choices = [(n, i) for i, ((normal, ring), n) in enumerate(zip(block.faces, block.seen))
                   if as_flexroof(block.points, ring, normal)]
        if choices:
            hidden, i = min(choices)
            normal, ring = block.faces[i]
            roof(as_flexroof(block.points, ring, normal), main)
            if hidden >= 4:                                      # 下底也看得到時補一片薄板
                for shape in plates(block.points[ring], normal):
                    roof(shape, main)
            continue
        for (normal, ring), name, n in zip(block.faces, block.textures, block.seen):
            if n >= 4 and name:
                for shape in plates(block.points[ring], normal):
                    roof(shape, name)
    return rows


# ---------------------------------------------------------------- 貼圖
def noise(size, seed, blur, amount):
    """左右、上下都能相接的雜訊"""
    values = np.random.default_rng(seed).normal(0, 1, (size[1], size[0]))
    f = np.exp(-(np.add.outer(np.fft.fftfreq(size[1]) ** 2, np.fft.fftfreq(size[0]) ** 2)) * (blur * 6) ** 2 / 2)
    values = np.fft.ifft2(np.fft.fft2(values) * f).real
    return values / values.std() * amount


def textures():
    folder = os.path.join(ROOT, "textures", "沿線")
    size = 512, 384                                              # 橫 4 格、直 3 格,和 flexroof 的展開圖一致

    def save(name, base, *layers):
        picture = np.array(base.convert("RGB"), float)
        for seed, blur, amount in layers:
            picture += noise(size, seed, blur, amount)[:, :, None]
        Image.fromarray(picture.clip(0, 255).astype(np.uint8)).save(os.path.join(folder, "紅毛城_%s.png" % name), optimize=True)

    def bricks(cell):
        """cell:一格(貼圖寬的 1/4)代表幾公尺"""
        across, down = max(8, round(4 * cell / 0.25)), max(8, round(3 * cell / 0.075) // 2 * 2)
        across, down = min(across, 64), min(down, 96)
        random = np.random.default_rng(3)
        image = Image.new("RGB", size, (176, 136, 118))
        draw = ImageDraw.Draw(image)
        w, h = size[0] / across, size[1] / down
        for j in range(down):
            for i in range(across + 1):
                x = (i - 0.5 * (j % 2)) * w
                tone = random.normal(0, 8) if 0 < i < across else 0
                draw.rectangle((x + 0.5, j * h + 0.5, x + w - 1, j * h + h - 1.2), tuple(int(c + tone) for c in (164, 72, 52)))
        return image

    def tiles(cell):
        """筒瓦:直向瓦壟"""
        ridges = round(4 * cell / 0.28 / 4) * 4
        x = np.arange(size[0]) / size[0] * ridges % 1
        shade = 0.72 + 0.33 * np.sin(np.pi * x)
        y = np.arange(size[1]) / size[1] * (3 * cell / 0.3) % 1
        shade = shade[None, :] * (1 - 0.12 * (y > 0.85))[:, None]
        return Image.fromarray((shade[:, :, None] * (182, 96, 70)).clip(0, 255).astype(np.uint8))

    def stones():
        random = np.random.default_rng(5)
        image = Image.new("RGB", size, (104, 100, 92))
        draw = ImageDraw.Draw(image)
        for j in range(12):
            for i in range(9):
                x = (i - 0.5 * (j % 2)) * 64
                tone = random.normal(0, 8) if 0 < i < 8 else 0
                draw.rectangle((x + 1, j * 32 + 1, x + 62, j * 32 + 30), tuple(int(c + tone) for c in (146, 140, 128)))
        return image.filter(ImageFilter.GaussianBlur(0.6))

    def plain(*colour):
        return Image.new("RGB", size, colour)

    for kind, draw in (("磚", bricks), ("瓦", tiles)):
        save(kind, draw(CELL[kind][0]), (1, 6, 4), (2, 0.4, 3))
        save(kind + "_大", draw(CELL[kind][1]), (1, 6, 4), (2, 0.4, 3))
    save("紅牆", plain(160, 62, 48), (1, 14, 6), (2, 0.5, 3))
    save("灰泥", plain(214, 206, 190), (1, 14, 4), (2, 0.5, 2))
    save("石", stones(), (1, 8, 5), (2, 0.5, 5))
    save("木", plain(108, 86, 66), (1, 5, 4), (2, 0.5, 4))
    save("深色", plain(58, 62, 58), (2, 0.5, 3))


def write(folder, file):
    title, box, scale, ground = SITES[file]
    blocks, rest, names = read_blocks(folder, box)
    extra = arches(rest, names)
    blocks += extra
    look(blocks)
    middle = np.concatenate([b.points for b in blocks if any(t and material(t) in ("磚", "紅牆") for t in b.textures)])
    origin = (middle.min(0) + middle.max(0)) / 2
    origin[1] = ground
    tally = collections.Counter()
    rows = convert(blocks, scale, origin, tally)
    rows.sort(key=lambda row: row[:2])                           # 同貼圖排在一起,桌面版才能合併繪製
    with open(os.path.join(ROOT, file), "w", encoding="utf-8", newline="\n") as f:
        f.write("#%s(獨立場景,原點在建物中心的地面),由 tools/scene_gen/honmao.py 產生\n" % title)
        f.write("#轉換自 https://github.com/pondahai/et-honmao-taipei 的地圖;比例依平面對照 OSM 輪廓估計,貼圖是示意\n")
        f.writelines(row[2] + "\n" for row in rows)
    return "%s 原方塊 %d 拱圈切片 %d 看不到 %d 輸出 %s 原點 %s" % (
        file, len(blocks) - len(extra), len(extra), tally["看不到"], dict(collections.Counter(row[0] for row in rows)), origin.round(2).tolist())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    textures()
    if "--tex" not in sys.argv:
        if len(sys.argv) != 2:
            sys.exit(__doc__)
        with ProcessPoolExecutor(len(SITES)) as pool:
            print(*pool.map(write, [sys.argv[1]] * len(SITES), SITES), sep="\n")
