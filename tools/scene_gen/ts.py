"""scene_淡海1904.txt:淡海輕軌二期(淡水漁人碼頭站到淡水站)走在 1904 年的淡水。獨立主場景。

原則:軌道照現況計畫,地勢與景觀依 1904 年臺灣堡圖,軌道在水上就架橋(見 docs/淡海二期1904復原紀錄.md)。
線形在 ts.json(ts_fit.py);河岸、街區、道路在 docs/淡海二期1904描線座標.json,地面標高在 docs/淡海二期1904地形高度.json。
車站沿用藍海線的平面車站(bc_sta.py);房屋造型與樹木的位置是示意。依計畫為無架空線,不立電桿。
用法: venv/Scripts/python.exe tools/scene_gen/ts.py(要讀 scene.txt,需要 OpenGL)     場景高度 = 標高 - 6.5
"""
import functools
import json
import math
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree

import bc
import dh as green
import ts_mrt
import ts_tex
from dh import PLAIN, STEEL, WALL

SP, SEA, ZERO = green.SP, bc.SEA, green.ground.ZERO
NAME = "淡海1904"
MAIN = "scene_%s.txt" % NAME
OLD = json.load(open("docs/淡海二期1904描線座標.json", encoding="utf-8"))
LAND = json.load(open("docs/淡海二期1904地形高度.json", encoding="utf-8"))
CELL = 10.0
GRID_X, GRID_Z = np.arange(6500.0, 11421.0, CELL), np.arange(10500.0, 14001.0, CELL)
REACH = 900.0                                    # 離軌道多遠以內才畫
RAIL_LOW, RAIL_BRIDGE = 3.6, 4.0                 # 陸上軌面最低標高、水上橋的軌面標高(估計)
WATERSIDE = 7.0                                  # 軌道離水邊不到這個距離就架橋
CROSSOVERS = ((165.0, 193.0, 40.0), (1501.0, 1529.0, 40.0))      # (起, 訖, 道岔半徑),位置依定線圖:淡水站外、觀潮廣場到紅毛城間
# 沙崙海岸:公司田溪口、沙嘴到淡水河口,依堡圖
COAST = OLD["沙崙海岸"]
# 電子地圖的標高點(X, Z, 標高):低地沒有 1904 年的高程,用現代標高
SPOTS = json.load(open(SP + "/ts_spots.json", encoding="utf-8"))["spots"]
# 中正路路面標高的上限:(里程, 標高),依電子地圖標高點;山腳的等高線離路太近,內插會偏高
STREET = ((1100, 3.4), (1535, 4.3), (1950, 3.4))
# ts_sky.py 的天空圖,在觀潮廣場站、V24 站換;往淡水是晴天,往漁人碼頭是黃昏(後兩個數字是太陽的方位與仰角,同 ts_sky.SUNSET:夏至,夕陽落進淡江大橋橋塔的時節)
SKY = {"in": "skydome 天空_淡海1904_%s.jpg", "out": "skydome 天空_淡海1904_%s_日落.jpg 295 2.5"}
SKY_CHANGE = (1115.0, 2192.0)
MUD, PADDY, ROAD = "沿線/泥灘.png", "沿線/水田_1904.png", "沿線/泥路_1904.png"
STONE = "沿線/石砌1904.png"

# 已有實際造型的建築:檔名, X, Z, 匯入角度, 建物範圍(自身座標 x0 x1 z0 z1)。honmao.py 的模型,原點在建物中心地面
MODELS = [("紅毛城", 8585.9, 12117.0, 16.0, (-15, 24, -15, 22)), ("領事官邸", 8528.8, 12116.5, 16.0, (-19, 19, -31, 20)),
          # ts_old.py 的模型;海關碼頭的範圍往南伸進水裡,岸壁前緣由模型決定
          ("淡水福佑宮", 7875.0, 11569.0, 206.6, (-16, 16, -21, 33)), ("得忌利士洋行", 8175.0, 11838.0, 208.0, (-18, 18, -19, 19)),
          ("淡水海關碼頭", 8655.0, 12005.0, 11.5, (-88, 88, -14, 25)), ("小白宮", 8253.0, 11989.0, 208.4, (-14, 20, -13, 11)),
          ("馬偕故居", 8346.0, 12053.4, 209.0, (-13, 11, -18, 14)), ("滬尾偕醫館", 8020.0, 11724.1, 223.8, (-7.5, 7.5, -7.5, 8.5)),
          ("牛津學堂", 8429.4, 12195.5, 198.9, (-12, 14.5, -15.5, 24)),
          ("鄞山寺", 7011.5, 11431.0, 266.9, (-14, 14, -13, 34)), ("淡水龍山寺", 7672.0, 11530.0, 90.0, (-6.7, 6.7, -18.5, 20)),
          ("滬尾礮臺", 8948.3, 12559.1, 160.1, (-51, 51, -42, 50)),
          ("橋梁管理中心", 9881.0, 12567.0, 0.0, (-36, 36, -36, 36)),      # 現代元素,tj_centre.py 的模型,位置同 ORIGIN
          ("淡水殼牌倉庫", 7185.0, 11065.0, 0.0, (-55, 30, -32, 35))]      # shell.py 的模型,同淡水線場景的位置
LEVELS = {"橋梁管理中心": -2.5, "淡水殼牌倉庫": -0.2, "淡水福佑宮": -0.2, "得忌利士洋行": -1.4, "淡水海關碼頭": -2.55}                    # 指定的地面場景高度;倉庫東側在當年的水邊,範圍裡一半是坡、一半是水,不能取中位數


OPEN = [("福佑宮廟口", 7875.0, 11569.0, 206.6, (-8, 8, 33, 80)),              # 不放房屋的空地。廟前直通河邊碼頭,寬度是示意
        ("偕醫館前廣場", 8020.0, 11724.1, 223.8, (-12, 12, 8, 122)),                    # 仿現代的開闊做法,1904 年堡圖這裡是街區
        ("小白宮前坡", 8253.0, 11989.0, 208.4, (-23, 23, 11, 125)), ("小白宮坡腳", 8253.0, 11989.0, 208.4, (-46, 23, 85, 125))]         # 1904 年堡圖在這裡是空白的坡面


def model_gap(model, points):
    """離建物範圍多遠,在裡面為 0"""
    _, x, z, turn, (x0, x1, z0, z1) = model
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    q = np.atleast_2d(points) - (x, z)
    a, b = q @ (c, n), q @ (-n, c)
    return np.hypot(np.maximum(np.maximum(x0 - a, a - x1), 0), np.maximum(np.maximum(z0 - b, b - z1), 0))


@functools.lru_cache(None)
def model_level(index):
    """建物地面的場景高度:範圍內真實地面的中位數"""
    if MODELS[index][0] in LEVELS:
        return LEVELS[MODELS[index][0]]
    _, x, z, turn, (x0, x1, z0, z1) = MODELS[index]
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    a, b = (v.ravel() for v in np.meshgrid(np.linspace(x0, x1, 8), np.linspace(z0, z1, 8)))
    found = natural(np.c_[x + a * c - b * n, z + a * n + b * c]) - ZERO
    print(MODELS[index][0], "範圍內地面標高 %.1f 到 %.1f" % (found.min() + ZERO, found.max() + ZERO))
    return float(np.median(found))


# 淡江大橋沿用淡海輕軌場景的模型(世界座標,直接匯入);路面各塊的 (X, Z, 高度)
BRIDGE = [line.split() for line in open("淡江大橋.txt", encoding="utf-8") if line.startswith("building")]
DECKS = np.array([[t[1], t[3], t[2]] for t in BRIDGE if "_車道" in t[10] or "_步道" in t[10]], float)
BRIDGE_TREE = cKDTree(np.array([[t[1], t[3]] for t in BRIDGE], float))


# --- 水陸分界 ---
def arr(points):
    return np.array(points, float)


def paths(name):
    """描線資料裡的折線;只有一條時檔案裡沒有外層的清單"""
    found = OLD[name]
    return [found] if isinstance(found[0][0], (int, float)) else found


SHORE = np.vstack([arr(COAST), arr(OLD["河岸"]), arr(OLD["淡水驛一帶河岸"])])
RING = np.vstack([SHORE, [(6000, 9500), (12500, 9500), (12500, 14300)]])
SHORE_TREE = cKDTree(bc.straight(SHORE, 1.0))


def away(points):
    """離水邊的距離,陸地為正"""
    points = np.atleast_2d(arr(points))
    return np.where(bc.inside(RING, points), -1, 1) * SHORE_TREE.query(points)[0]


def inside(name, points):
    result = np.zeros(len(points), bool)
    for ring in paths(name):
        result |= bc.inside(ring, points)
    return result


# --- 漁人碼頭:1904 年是海面,現代填出來的港區當成現代元素,填地接到當年的岸邊 ---
HARBOUR = ("漁人碼頭", "情人橋", "情人塔與福容飯店")
HARBOUR_NORTH = 13290.0                          # 填地的北緣;再往北照 1904 年的海岸
HARBOUR_SPOTS = np.array([(t[1], t[3]) for name in HARBOUR for t in map(str.split, open(name + ".txt", encoding="utf-8")) if t and t[0] in ("building", "flexroof", "cylinder")], float)
HARBOUR_TREE = cKDTree(HARBOUR_SPOTS)


@functools.lru_cache(None)
def modern_shore():
    lines = [bc.dense(bc.BEACH), bc.dense(bc.RIVER_BANK), bc.straight(bc.SOUTH_MOLE), bc.straight(bc.NORTH_MOLE), bc.straight(bc.QUAYS)]
    return cKDTree(np.vstack(lines)), np.concatenate([np.full(len(p), k == 4) for k, p in enumerate(lines)])


def harbour(points):
    """港區填地:離填地邊緣的距離(裡面為正)、地面的場景高度(碼頭岸壁邊直落,其他是護岸斜坡)"""
    points = np.atleast_2d(arr(points))
    tree, quay = modern_shore()
    d, i = tree.query(points)
    d = np.where(bc.wet(points), -d, d)
    north = HARBOUR_NORTH - points[:, 1]
    wall = quay[i] & (d < north)
    d = np.minimum(d, north)
    d = np.where(points[:, 0] > 10190, d, np.minimum(d, -100))
    return d, np.minimum(bc.QUAY - 0.05, SEA + np.where(wall, np.clip((d - 4) * 2, -2.2, 9), np.maximum(d * 0.34, -2.2)))


# --- 地面標高(還沒配合軌道整平) ---
def today(points):
    """現代地形,河岸照 1904 年;軌面高度依這個定"""
    x, z = points.T
    h, x0, z0, step = arr(LAND["h"]), LAND["x0"], LAND["z0"], LAND["格距"]
    x1, z1 = x0 + step * (h.shape[1] - 1), z0 + step * (h.shape[0] - 1)
    now = np.zeros(len(points))
    for name, low, high in (("dh_dem", -1e9, 9150), ("bc_dem", 9150, 1e9)):
        dem = json.load(open(SP + "/%s.json" % name, encoding="utf-8"))
        part = (x >= low) & (x < high)
        now[part] = green.bilinear(dem["x"][0], dem["z"][0], dem["x"][1] - dem["x"][0], arr(dem["h"]), x[part], z[part])
    edge = np.minimum.reduce([x - x0, x1 - x, z - z0, z1 - z])
    weight = bc.ease(edge, 0, 80)
    d = away(points)
    old = np.where(d > 0, np.maximum(green.bilinear(x0, z0, step, h, x, z), 1.5), 1.5)
    height = np.maximum(now * (1 - weight) + old * weight, 1.5)
    # 低地依標高點修正,越近越準;10 公尺以上仍照等高線
    spots = arr(SPOTS)
    if len(points) != len(spots) or not np.allclose(points, spots[:, :2]):
        miss = spots[:, 2] - today(spots[:, :2])
        miss[today(spots[:, :2]) > 13] = 0
        k = np.exp(-((x[:, None] - spots[:, 0]) ** 2 + (z[:, None] - spots[:, 1]) ** 2) / (2 * 110.0 ** 2))
        height = height + (k * miss).sum(1) / (k.sum(1) + 0.12) * (1 - bc.ease(height, 9.5, 14))
    return np.where(d > 0, np.minimum(np.maximum(height, 1.5), np.maximum(d * 0.34, 0.2)), np.maximum(d * 0.22, -2.5))


SCARP = arr(OLD["沙崙陡坎"])


def scarp(points):
    """離沙丘陡坎多遠(內陸為正)、最近處的坎頂標高與往內陸緩降的距離"""
    fine = np.vstack([a + (b - a) * np.linspace(0, 1, 20, endpoint=False)[:, None] for a, b in zip(SCARP, SCARP[1:])] + [SCARP[-1:]])
    d, i = cKDTree(fine[:, :2]).query(points)
    return np.where(bc.inside(np.vstack([SCARP[:, :2], [(9500, 13670), (9500, 12395)]]), points), d, -d), fine[i, 2], fine[i, 3]


def natural(points):
    """1904 年的地面:油車口到沙崙改成水田、沙丘崖與沙嘴,其他照 today"""
    x, z = points.T
    height, edge = today(points), away(points)
    spots = arr(OLD["低地標高"])
    low = RBFInterpolator(spots[:, :2], spots[:, 2], smoothing=2000, kernel="thin_plate_spline")(points)
    low = np.clip(low, 2.0, 6.5)
    step = low / 0.6                                             # 水田一階一階往溪邊降,每階約 0.6 公尺
    low = (np.floor(step) + bc.ease(step % 1, 0.72, 1)) * 0.6
    d, top, fall = scarp(points)
    wave = np.sin(x / 23 + 1.3 * np.sin(z / 41)) * np.sin(z / 31 + 1.1 * np.sin(x / 37))
    sand = np.minimum(0.2 + edge * 0.05, 2.9 + 0.55 * wave)      # 崖下的沙灘與草丘
    inland = low + (np.maximum(top + 0.35 * wave, low) - low) * (1 - bc.ease(d, 4, 2.2 * fall))
    outer = np.maximum(np.where(inside("沙丘", points), sand, low), top + d * 0.6)
    old = np.where(d > 0, inland, outer)
    old = np.minimum(old, np.maximum(edge * 0.34, 0.2))
    weight = bc.ease(x, 9170, 9270) * (1 - bc.ease(z, 13720, 13880))
    return np.where(edge > 0, height * (1 - weight) + old * weight, height)


def streams():
    for path in paths("溪"):
        path = bc.dense(path, 4.0)
        if away(path).max() > 0:
            yield path


# --- 軌道 ---
def spans(mask, step, join, grow):
    """mask 為真的里程範圍,相隔不到 join 的併成一段,兩端各加長 grow"""
    result = []
    for s in np.flatnonzero(mask) * step:
        if result and s - result[-1][1] <= join:
            result[-1][1] = s
        else:
            result.append([s, s])
    return [(max(a - grow, 0.0), b + grow) for a, b in result]


def setup():
    m = bc.load("dh")
    data = json.load(open(SP + "/ts.json", encoding="utf-8"))
    m.D = data
    m.OUT, m.IN = m.trace(data["out"]), m.trace(data["in"])
    m.LENGTH = m.OUT[-1, 0]
    m.OUT_TREE, m.IN_TREE = cKDTree(m.OUT[:, 1:3]), cKDTree(m.IN[:, 1:3])
    m.STATIONS, m.DETAILED = [], {}
    for ref, name, x, z, size in data["stations"]:
        s = float(m.OUT[m.OUT_TREE.query((x, z))[1], 0])
        s = min(max(s, size / 2 + 7), m.LENGTH - size / 2 - 7)
        m.STATIONS.append((ref, name, s))
        m.DETAILED[ref] = (s - size / 2, s + size / 2)
    fine = np.arange(0, m.LENGTH, 2.0)
    rails = [np.array([m.off(s, u(s)) for s in fine]) for u in (lambda s: 0.0, m.gap)]
    near = np.minimum(*[away(p) for p in rails]) < WATERSIDE
    for path in streams():                                       # 跨過溪流也架橋
        near |= np.minimum(*[cKDTree(path).query(p)[0] for p in rails]) < 5
    m.BRIDGES = spans(near, 2.0, 45.0, 6.0)
    m.BRIDGES = [(a, min(b, m.LENGTH)) for a, b in m.BRIDGES]
    for p, q in m.DETAILED.values():                             # 橋的欄杆不進月台
        m.BRIDGES = [(a, p - 1) if a < p < b < q else (q + 1, b) if p < a < q < b else (a, b) for a, b in m.BRIDGES]
    ground = today((rails[0] + rails[1]) / 2)
    street = arr(STREET)
    part = (fine >= street[0, 0]) & (fine <= street[-1, 0])
    ground[part] = np.minimum(ground[part], np.interp(fine[part], *street.T))
    target = np.maximum(ground + 0.25, RAIL_LOW)
    for a, b in m.BRIDGES:
        part = (fine >= a) & (fine <= b)
        target[part] = np.maximum(target[part], RAIL_BRIDGE) if away(rails[0][part]).min() < WATERSIDE else target[part]
    smooth = gaussian_filter1d(target, 22, mode="nearest")
    for a, b in m.DETAILED.values():                             # 車站保持水平
        keep = 1 - bc.ease(np.maximum(a - 6 - fine, fine - b - 6), 0, 45)
        smooth = smooth * (1 - keep) + smooth[(fine >= a) & (fine <= b)].mean() * keep
    m.KNOTS = np.append(np.arange(0, m.LENGTH - m.KNOT / 2, m.KNOT), m.LENGTH)
    m.HEIGHT = np.interp(m.KNOTS, fine, smooth) - ZERO
    for a, b, _ in CROSSOVERS:                                   # 交叉軌整組同一坡度
        ends = [np.searchsorted(m.KNOTS, a, "right") - 1, np.searchsorted(m.KNOTS, b)]
        m.HEIGHT[ends[0]:ends[1] + 1] = m.HEIGHT[ends[0]:ends[1] + 1].mean()
    m.LAND = m.HEIGHT
    m.LEVEL_JUNCTIONS, m.CROSSWALKS, m.SOIL, m.SLAB, m.NOISE_WALLS = (), (), (), tuple(m.BRIDGES), ()
    m.GROUND_END, m.SHARED_END, m.EQUIPMENT = -100.0, -1.0, (-9.0, -8.0)
    m.LEVEL_BREAKS = sorted({float(k) for pair in m.SLAB + tuple(m.DETAILED.values()) for k in pair})
    m.lift = lambda s: 0.0
    return m


line = setup()


def bridged(s, more=0.0):
    return any(a - more <= s <= b + more for a, b in line.BRIDGES)


def track_distance(points):
    """離兩條軌道中心較近者的距離,與最近處的里程"""
    d, i = line.OUT_TREE.query(points)
    return np.minimum(d, line.IN_TREE.query(points)[0]), line.OUT[i, 0]


# --- 地形 ---
@functools.lru_cache(None)
def metro():
    """捷運淡水站與站外的軌道"""
    return ts_mrt.Station(green, line.OUT_TREE, REACH)


@functools.lru_cache(1)
def heights():
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    flat = np.c_[gx.ravel(), gz.ravel()]
    height, edge = natural(flat), away(flat)
    for path in streams():
        d = cKDTree(path).query(flat)[0]
        near, far = (5, 12) if path[0, 0] < 8000 else (9, 16)      # 沙崙的溪放水面,河床挖寬
        height = np.where((d < far) & (edge > 0), height - 1.8 * (1 - bc.ease(d, near, far)), height)
    height -= ZERO
    inner, port = harbour(flat)
    level_port = bc.ease(flat[:, 0], 10190, 10260) * bc.ease(inner, 0, 12) * (1 - bc.ease(flat[:, 1], 13110, 13180))      # 岸上的港區整平
    height = np.where(edge > 0, height * (1 - level_port) + (bc.QUAY - 0.05) * level_port, height)
    height = np.where(inner > -40, np.maximum(height, port), height)
    d, s = track_distance(flat)
    rail = np.interp(s, line.KNOTS, line.HEIGHT)
    over = np.array([bridged(k, 4) for k in s])
    for x, z, y in DECKS[DECKS[:, 1] > 12400]:                   # 大橋的引道:地面讓到路面下,往外緩升
        near = np.hypot(flat[:, 0] - x, flat[:, 1] - z)
        part = near < 50
        height[part] = np.minimum(height[part], y - 0.45 + 0.35 * np.maximum(near[part] - 16, 0))
    height = metro().grade(flat, height, bc.ease)
    for i, model in enumerate(MODELS):                           # 建物坐在平台上,外圍接回原坡面
        w = 1 - bc.ease(model_gap(model, flat), 9, 26)
        near = np.minimum.reduce([model_gap(m, flat) for m in MODELS]) >= model_gap(model, flat)
        w = np.where(near, w, 0) * bc.ease(metro().away(flat), 14, 22)
        height = height * (1 - w) + (model_level(i) - 0.05) * w
    # 捷運站區與輕軌之間只有約 10 公尺,站區那側的輕軌路基收窄,免得把站區壓低
    weight = np.where(over | (edge <= 0), 0, 1 - bc.ease(d, 14, np.where(metro().pad(flat) < 30, 20, 36)))
    height = height * (1 - weight) + (rail - 0.25) * weight
    height = np.where(over & (d < 16), np.minimum(height, rail - 1.9), height)       # 橋下留空
    height = np.where((edge <= 0) & (inner <= 0) & (model_gap(MODELS[-1], flat) > 26), np.minimum(height, SEA - 0.05), height)
    wharf = next(m for m in MODELS if m[0] == "淡水海關碼頭")        # 岸壁後 12 公尺內的坡面藏到水下,由模型的鋪面蓋住,岸壁前才不會露出土坡
    turn = math.radians(wharf[3])
    along, deep = (flat - wharf[1:3]) @ (math.cos(turn), math.sin(turn)), (flat - wharf[1:3]) @ (-math.sin(turn), math.cos(turn))
    height = np.where((np.abs(along) < 86) & (deep < -2.5) & (deep > -40), np.minimum(height, SEA - 0.5), height)
    shape = lambda v: v.reshape(gx.shape)
    return shape(height), shape((d < REACH) & (edge > -45) | (inner > -26)), shape(edge)


def level(points):
    points = np.atleast_2d(arr(points))
    return green.bilinear(GRID_X[0], GRID_Z[0], CELL, heights()[0], points[:, 0], points[:, 1])


def textures():
    noise = np.random.default_rng(4)
    save = lambda image, path: green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/" + path)
    grain = lambda size: noise.normal(0, 5, (size, size, 1))
    image = np.full((256, 256, 3), (118, 146, 78.0)) + grain(256)
    image[::9] -= 12
    image[:7] = image[:, :7] = (134, 118, 84)                    # 田埂
    save(image, PADDY)
    save(np.full((128, 128, 3), (168, 146, 112.0)) + grain(128) * 1.6, ROAD)
    house_textures()


def house_textures():
    ts_tex.build()
    rng = np.random.default_rng(7)
    image = green.Image.new("RGB", (256, 256), (104, 100, 92))
    draw = green.ImageDraw.Draw(image)
    for row in range(8):
        x = -int(rng.integers(0, 30))
        while x < 256:
            size, tone = int(rng.integers(30, 58)), int(rng.integers(-16, 17))
            draw.rounded_rectangle((x + 1, row * 32 + 1, x + size - 2, row * 32 + 30), 5, fill=(148 + tone, 142 + tone, 130 + tone))
            x += size
    image.quantize(32).save("textures/" + STONE)


# 1904 年堡圖上闊葉樹符號的位置;符號以外的坡地圖上是草地或水田,不當成樹林
LEAFY = [(7362, 11845), (7145, 11832), (8450, 12030), (8450, 12093), (8357, 12063), (8372, 12040), (8363, 11985), (8318, 11947), (8253, 12042),
         (8230, 12105), (8285, 12245), (8240, 12300), (8115, 12135), (8145, 12070), (8667, 12060), (8650, 12528), (8782, 12490), (8750, 12435),
         (8815, 12265), (9053, 12590), (9105, 12500), (9065, 12447), (9038, 12485), (9105, 12640), (9105, 12760), (9105, 12815), (9020, 12820), (9130, 12180), (9093, 12180)]


def terrain():
    height, show, edge = heights()
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    flat = np.c_[gx.ravel(), gz.ravel()]
    shape = lambda v: v.reshape(gx.shape)
    near = shape(track_distance(flat)[0])
    slope = np.hypot(*np.gradient(height, CELL))
    town, dune, paddy = (shape(inside(name, flat)) & (edge > 6) for name in ("街區", "沙丘", "水田"))
    beach = (edge <= 6) & (gx > 9700) & (gz > 12200)             # 沙岸的水邊也是沙,不是泥灘
    away_scarp = shape(scarp(flat)[0])
    tufts = dune & (edge > 45) & (away_scarp < -22) & (np.sin(gx / 29 + 1.7 * np.sin(gz / 53)) * np.sin(gz / 37 + 1.3 * np.sin(gx / 61)) > 0.35)
    dune = (dune | (np.abs(away_scarp) < 18) | beach) & ~tufts   # 沙嘴上的草叢依堡圖的荒地符號,疏密是示意
    inner = shape(harbour(flat)[0])
    mud = (edge <= 6) & ~beach & (inner <= 3) & (shape(model_gap(MODELS[-1], flat)) > 9)
    dune &= inner <= 3
    town |= shape(metro().pad(flat) < 6) & ~mud
    paddy &= ~town & ~dune & (slope < 0.08) & (near > 14)
    town &= ~dune
    slopes = shape(np.minimum.reduce([model_gap(m, flat) for m in OPEN[2:]])) <= 0        # 小白宮前的空坡是草地
    town &= ~slopes
    wood = shape(cKDTree(arr(LEAFY)).query(flat)[0]) < 46        # 堡圖的闊葉樹符號
    wood |= (slope > 0.2) & (gx > 7990) & (gx < 8790) & (gz < 12200)      # 市街到紅毛城後面的前坡:1900 年代照片上是密林
    wood &= ~(town | dune | paddy | mud | slopes) & (near > 24)
    grass = ~(town | dune | paddy | mud | wood)
    rows = ["#%s 沿線坡面(世界座標子場景),由 tools/scene_gen/ts.py 產生" % NAME]
    layers = (("樹林", wood, -0.3, "沿線/樹冠.png", 32), ("草地", grass, -0.12, "沿線/草地.png", 16), ("水田", paddy, -0.06, PADDY, 24),
              ("街區", town, 0, ts_tex.EARTH, 16), ("沙丘", dune, 0.03, "沿線/沙灘.png", 24), ("泥灘", mud, 0.05, MUD, 24))
    for name, mask, up, texture, size in layers:
        mask = show & green.grow(mask)
        js, xs = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
        part = np.s_[js[0]:js[-1] + 1, xs[0]:xs[-1] + 1]
        path = "地形_%s_%s.txt" % (NAME, name)
        green.write(path, ["#坡面高度(公尺),由 tools/scene_gen/ts.py 產生;山坡依國土測繪中心等高線,河岸依 1904 年臺灣堡圖", "%g" % CELL]
                    + [" ".join("%.2f" % v if q else "-" for v, q in zip(*row)) for row in zip(height[part], mask[part])])
        rows.append("terrain %s %g %g %g %s %d" % (path, GRID_X[xs[0]], up, GRID_Z[js[0]], texture, size))
    green.write("地形_%s.txt" % NAME, rows)
    return dict(樹林=wood, 草地=grass, 水田=paddy, 街區=town, 沙丘=dune, 泥灘=mud)


def river():
    rows, size = ["#淡水河河面(世界座標子場景),由 tools/scene_gen/ts.py 產生;高度為平均海平面"], 80.0
    for x in np.arange(6300, 11900, size):
        for z in np.arange(10100, 14300, size):
            q = np.array([(x + a * size, z + b * size) for a in np.linspace(0, 1, 5) for b in np.linspace(0, 1, 5)])
            if (track_distance(q)[0].min() < 1100 or HARBOUR_TREE.query(q)[0].min() < 350) and away(q).min() < 0:
                rows.append("building %.0f %.2f %.0f 0 0 0 %g %g 0.4 沿線/河口水面.png 0 0 0 2 8 6" % (x + size / 2, SEA - 0.4, z + size / 2, size, size))
    for path, wide in zip(paths("溪")[1:], (8.0, 6.0, 6.0)):     # 沙崙到油車口的溪
        path = bc.dense(path, 9.0)
        bed = np.minimum.accumulate(level(path)) + 0.3
        for p, q, a, b in zip(path, path[1:], bed, bed[1:]):
            line.beam(rows, p, q, max(a, SEA) - 0.3, max(b, SEA) - 0.3, wide, 0.3, "沿線/河口水面.png", "0 0 0 2 1 1")
    green.write("河面_%s.txt" % NAME, rows)


# --- 橋與道床 ---
def structures():
    bar, gap, yt, off = line.bar, line.gap, line.yt, line.off
    slab, bed, deck, pier, rail = [], [], [], [], []
    for a, b in line.pieces(0.0, line.LENGTH):
        ga, gb, middle = gap(a), gap(b), (a + b) / 2
        if bridged(middle):
            wide = max(ga, gb) + 5.6
            bar(deck, a, b, ga / 2, gb / 2, wide, -0.7, 0.7)
            bar(deck, a, b, ga / 2, gb / 2, wide * 0.62, -1.5, 0.8)
            for side in (-1, 1):
                u = [(g if side > 0 else 0) + side * 2.62 for g in (ga, gb)]
                bar(deck, a, b, *u, 0.3, 0.0, 0.3)
                for y in (0.6, 0.95):
                    bar(rail, a, b, *u, 0.05, y, 0.05, STEEL, PLAIN)
                for s in np.arange(math.ceil(a / 2.5) * 2.5, b, 2.5):
                    v = float(np.interp(s, (a, b), u))
                    bar(rail, s - 0.03, s + 0.03, v, v, 0.06, 0.3, 0.7, STEEL, PLAIN)
        else:
            for u, v in ((0, 0), (ga, gb)):
                bar(slab, a, b, u, v, 2.9, -0.7, 0.72)
        for u, v in ((0, 0), (ga, gb)):
            bar(bed, a, b, u, v, 2.86, 0.03, 0.095, line.level_bed(middle), "0 0 0 2 4 %.2f" % (3 * (b - a) / 2.8))
    for a, b, _ in CROSSOVERS:                                   # 交叉軌兩軌之間鋪平
        for p, q in line.pieces(a - 3, b + 3):
            bar(bed, p, q, gap(p) / 2, gap(q) / 2, gap(p) - 2.4, 0.02, 0.095)
    for a, b in line.BRIDGES:
        ends = [s for s in (a, b) if 1 < s < line.LENGTH - 1]
        count = max(1, round((b - a) / 20))
        for s in np.linspace(a, b, count + 1)[1:-1]:
            low = min(float(level(off(s, gap(s) / 2))[0]), SEA) - 1.5
            for u in (0.0, gap(s)):                              # 每軌下方一根柱,上面一道帽梁
                bar(pier, s - 0.5, s + 0.5, u, u, 1.0, 0, yt(s) - 2.1 - low, ground_y=low)
            bar(pier, s - 0.6, s + 0.6, gap(s) / 2, gap(s) / 2, gap(s) + 2.6, -2.2, 0.75)
        for s in ends:                                           # 橋台
            low = float(level(off(s, gap(s) / 2))[0]) - 2.0
            bar(pier, max(s - 0.8, 0), min(s + 0.8, line.LENGTH), gap(s) / 2, gap(s) / 2, gap(s) + 6.0, 0, yt(s) - 0.05 - low, ground_y=low)
    rows = ["#%s 的軌道版、道床與水上橋(世界座標子場景),由 tools/scene_gen/ts.py 產生" % NAME, "#線形:東段依 2020 年官方定線圖,西段依中正路中央(© OpenStreetMap contributors, ODbL);橋的樣式與高度是估計"]
    for title, part in (("軌道版", slab), ("道床", bed), ("橋面", deck), ("橋墩", pier), ("欄杆", rail)):
        rows += ["#" + title] + part
    green.write("軌道結構_%s.txt" % NAME, rows)


# --- 房屋與泥土路 ---
def block(p, ry, wide, deep, high, texture):
    """底面埋進坡面的長方塊;ry 是長邊(wide)的方向角,由 +X 往 +Z 量"""
    d, n = np.array((math.cos(ry), math.sin(ry))), np.array((-math.sin(ry), math.cos(ry)))
    foot = level([p + d * a * wide / 2 + n * b * deep / 2 for a in (-1, 0, 1) for b in (-1, 0, 1)])
    low = float(foot.min()) - 0.5
    return "building %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f %s 0 0 0 2 4 3" % (p[0], low, p[1], -math.degrees(ry), wide, deep, float(foot.max()) + high - low, texture)


def house(p, ry, wide, deep, high, kind):
    """有屋頂的房子;屋脊與臨街面平行。臨街面朝 ry 轉 -90 度的方向"""
    row = block(p, ry, wide, deep, high, STONE).split()
    pick = int(abs(p[0]) * 7 + abs(p[1]) * 3)                    # 依位置固定挑一種貼圖,不影響房屋的隨機排列
    texture = (ts_tex.FARM_WALLS if kind == "農家" else ts_tex.wall_names(kind))[pick % ts_tex.VARIANTS]
    roofing = ts_tex.roof_name(kind.startswith("灰泥") or kind == "農家", pick // 2 % ts_tex.VARIANTS)
    top = float(row[2]) + float(row[9])
    ground = top - high
    # 貼圖的臨街面在程式畫面上朝自身 +Z,所以牆體轉 180 度才會面向街道
    walls = "building %s %.2f %s 0 %.2f 0 %s %s %.2f %s 0 0 0 2 1 1" % (row[1], ground, row[3], float(row[5]) + 180, row[7], row[8], high, texture)
    roof = "gableroof %s %.2f %s 0 %.2f 0 %.2f %.2f %.2f 0 0.45 0.12 %s" % (row[1], top, row[3], float(row[5]) + 90, deep, wide, deep * 0.24, roofing)
    ridge = "building %s %.2f %s 0 %s 0 %.2f 0.34 0.26 %s 0 0 0 2 4 3" % (row[1], top + deep * 0.24 - 0.12, row[3], row[5], wide + 0.3, ts_tex.RIDGE)
    base = "building %s %s %s 0 %s 0 %.2f %.2f %.2f %s 0 0 0 2 %d 3" % (row[1], row[2], row[3], row[5], wide - 0.04, deep + 0.5, ground - float(row[2]), STONE, 4 * max(1, round(wide / 4)))
    return [walls, roof, ridge] + [base] * (ground - float(row[2]) > 0.55)


def manor(p, ry):
    """白牆、四坡頂的兩層洋樓"""
    row = block(p, ry, 12, 10, 6.4, STONE).split()
    top = float(row[2]) + float(row[9])
    turn = float(row[5])
    return ["building %s %.2f %s 0 %.2f 0 12 10 6.4 %s 0 0 0 2 1 1" % (row[1], top - 6.4, row[3], turn + 180, ts_tex.MANOR),
            "building %s %s %s 0 %.2f 0 12.3 10.3 %.2f %s 0 0 0 2 12 3" % (row[1], row[2], row[3], turn, top - 6.4 - float(row[2]) + 0.05, STONE),
            "flexroof %s %.2f %s 0 %.2f 0 13.2 11.2 3.4 0.3 2.7 0 0 %s" % (row[1], top, row[3], turn, ts_tex.HIP)]


def blocks():
    rng = np.random.default_rng(1904)
    taken, houses, farms, roads, count = [], [], [], [], {}

    def free(p, radius, clear=4.5):
        d = track_distance(p[None])[0][0]
        if BRIDGE_TREE.query(p)[0] < radius + 12 or metro().away(p)[0] < radius + 8 or min(model_gap(m, p)[0] for m in MODELS) < radius + 3 or HARBOUR_TREE.query(p)[0] < radius + 14 or min(model_gap(m, p)[0] for m in OPEN) < radius:
            return False
        return d > radius + clear and d < REACH - 60 and away(p)[0] > radius + 1 and all(math.hypot(*(p - q)) > radius + r for q, r in taken)
    def street(a, b, wide, uv):
        """路面取兩側較高的一邊,斜坡上才不會埋掉半邊;下方做厚,當作低側的駁坎"""
        side = np.array((a[1] - b[1], b[0] - a[0])) / math.hypot(*(b - a)) * wide / 2
        ends = [float(level([e - side, e, e + side]).max()) - 1.42 for e in (a, b)]
        line.beam(roads, a, b, *ends, wide, 1.5, ROAD, uv)

    keys = ("滬尾街道路", "淡水驛一帶道路", "西段道路")
    lanes = np.vstack([bc.dense(path, 2.0) for key in keys for path in paths(key)])
    lane_tree, manors = cKDTree(lanes), []
    spots = np.array([(x, z) for x in np.arange(7700, 8560, 6.0) for z in np.arange(11450, 12100, 6.0)])
    spots = spots[inside("街區", spots) & (away(spots) > 12) & (away(spots) < 75)]
    for p in spots[rng.permutation(len(spots))]:                 # 老照片裡市街靠河一側散著幾棟洋樓;位置是示意
        gap, i = lane_tree.query(p)
        if 9.5 < gap < 14 and all(math.hypot(*(p - q)) > 75 for q in manors) and free(p, 8, 5.0) and len(manors) < 6:
            to = lanes[i] - p
            houses += manor(p, math.atan2(to[1], to[0]) + math.pi / 2)
            manors.append(p)
            taken.append((p, 7.5))
    count["洋樓"] = len(manors)
    print("洋樓", [tuple(int(v) for v in p) for p in manors])
    for key in keys:
        for path in paths(key):
            path = bc.dense(path, 7.0)
            turn = np.gradient(path, axis=0)
            length = np.hypot(*turn.T)
            if len(path) < 3 or length.min() < 1e-6:
                continue
            turn /= length[:, None]
            for p, q in zip(path, path[1:]):
                if track_distance(((p + q) / 2)[None])[0][0] < REACH - 60 and away([p, q]).min() > 2 and metro().pad([p, q]).min() > 2 and min(model_gap(m, [p, q]).min() for m in MODELS) > 2.5:
                    street(p, q, 4.6, "0 0 0 2 4 5")
            runs = {}                                            # 連棟:幾戶相接,同深、同高、共用屋脊
            for row in (0, 1):                                   # 臨街一排、後面再一排
                for p, d, pitch in zip(path, turn, length):
                    for side in (-1, 1):
                        if runs.get((row, side), [0])[0] < 1:
                            tall = rng.random() < 0.25           # 市區改正以前多是平房
                            runs[row, side] = [int(rng.integers(2, 7)), rng.uniform(9, 12.5), tall, rng.uniform(5.4, 6.1) if tall else rng.uniform(3.0, 3.7), rng.random() < 0.5]
                        run = runs[row, side]
                        run[0] -= 1
                        _, deep, tall, high, white = run
                        wide = min(pitch, 7.4) + (0.06 if run[0] else -0.9)      # 每一排的最後一戶窄一點,留出防火巷
                        out = np.array((-d[1], d[0])) * side
                        q = p + out * (2.4 + deep / 2 + row * 14.5)
                        if inside("街區", q[None])[0] and free(q, 3.3, 5.0):
                            turned = math.atan2(d[1], d[0]) + (0 if side > 0 else math.pi)
                            kind = ("灰泥" if white else "磚") + ("_樓房" if tall else "_平房")
                            back = q + out * (deep / 2 + 2.1)    # 臨河的房子後面再接一間矮的
                            if away(back)[0] < 26 and free(back, 2.2, 5.0):
                                houses += house(back, turned, wide - 0.6, 4.4, 2.5, "灰泥_平房" if rng.random() < 0.5 else "磚_平房")
                                count["臨河後屋"] = count.get("臨河後屋", 0) + 1
                            houses += house(q, turned, wide, deep, high + rng.uniform(-0.05, 0.05), kind)
                            count["街屋"] = count.get("街屋", 0) + 1
                            taken.append((q, 2.9))
                            if row:                              # 後排屋前的巷子,在前排的屋後
                                a, b = (p + out * 15.7 + d * k * 3.8 for k in (-1, 1))
                                street(a, b, 2.2, "0 0 0 2 2 5")
    for ring in paths("農家"):
        ring = arr(ring)
        for _ in range(60):
            q = rng.uniform(ring.min(0), ring.max(0))
            if bc.inside(ring, q[None])[0] and free(q, 9):
                farms += house(q, rng.uniform(0, math.pi), rng.uniform(12, 18), rng.uniform(6, 8), rng.uniform(2.8, 3.3), "農家")
                count["農家"] = count.get("農家", 0) + 1
                taken.append((q, 9))
    print(count, "道路段", len(roads))
    green.write("方塊_%s.txt" % NAME, ["#%s 的房屋與泥土路(世界座標子場景),由 tools/scene_gen/ts.py 產生" % NAME, "#位置:街區、道路與農家依 1904 年臺灣堡圖;個別房屋是示意",
                                     "#泥土路"] + roads + ["#街屋"] + houses + ["#農家"] + farms)
    farms = [p for p, r in taken if r == 9]
    return arr([[float(v) for v in (row.split()[1], row.split()[3])] for row in roads]), arr([p for p, _ in taken]), arr(farms)


# --- 樹木 ---
LEAF, SHRUB, BAMBOO = ("沿線/樹_闊葉.png", "沿線/樹_平原深.png", "沿線/樹_平原淺.png"), "沿線/樹_平原灌叢.png", "沿線/樹_竹叢1904.png"
SEEN = 470.0                                     # 離軌道多遠以內種立體的樹,更遠的只有坡面的樹冠貼圖
# 各處古蹟保留視線的里程範圍;其他位置讓樹自然遮擋
KEEP_VIEW = {"紅毛城": (1480, 1800), "領事官邸": (1480, 1800), "小白宮": (1180, 1330), "馬偕故居": (1330, 1460), "牛津學堂": (1460, 1560),
             "滬尾礮臺": (2230, 2420), "滬尾偕醫館": (930, 1040), "鄞山寺": (300, 420), "淡水福佑宮": (640, 780)}


def bamboo():
    """竹叢:細竿往外彎,上半是葉"""
    rng, image = np.random.default_rng(12), green.Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = green.ImageDraw.Draw(image)
    for _ in range(64):
        x, top, lean = 128 + rng.normal(0, 30), rng.uniform(8, 120), rng.normal(0, 62)
        curve = [(x + lean * t ** 2, 250 - (250 - top) * t) for t in np.linspace(0, 1, 9)]
        curve = [(min(max(a, 12), 244), b) for a, b in curve]
        tone = int(rng.integers(-16, 17))
        draw.line(curve, fill=(118 + tone, 134 + tone, 66 + tone // 2, 255), width=3)
        for a, b in curve[3:]:
            for _ in range(11):
                u, v, k = a + rng.normal(0, 15), max(b + rng.normal(0, 12), 6), int(rng.integers(-24, 25))
                draw.ellipse((u - 8, v - 3, u + 8, v + 4), fill=(78 + k, 112 + k, 48 + k // 2, 255))
    image = np.array(image)
    image[:3] = image[-3:] = image[:, :3] = image[:, -3:] = 0
    green.Image.fromarray(image).save("textures/" + BAMBOO)


def clear_view(p, base, high):
    """樹擋到車上看古蹟的視線時,最高能長多高"""
    limit = high.copy()
    for i, (name, x, z, turn, (x0, x1, z0, z1)) in enumerate(MODELS):
        if name not in KEEP_VIEW:
            continue
        c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        for part in (0.12, 0.5, 0.88):
            a = x0 + (x1 - x0) * part
            goal = np.array((x + a * c, z + a * n))
            for s in np.arange(*KEEP_VIEW[name], 20):
                eye = arr(line.off(s, line.gap(s) / 2))
                to = goal - eye
                far = np.hypot(*to)
                if far > 900:
                    continue
                t = (p - eye) @ to / far ** 2
                side = np.abs((p - eye) @ (-to[1], to[0])) / far
                up = line.yt(s) + 2.6
                sight = up + (model_level(i) + 1.8 - up) * t
                hit = (t > 0.02) & (t < 0.97) & (side < 3.5)
                limit = np.where(hit, np.minimum(limit, sight - base), limit)
    return limit


def treeline(path, seed, sparse=False):
    """稜線用的一片樹影:上緣高低起伏,左右兩端收低,前後片交疊時看不出接縫"""
    rng, wide, tall = np.random.default_rng(seed), 768, 256
    image = green.Image.new("RGBA", (wide, tall), (0, 0, 0, 0))
    draw = green.ImageDraw.Draw(image)
    for x in np.arange(26, wide - 20, 22):
        body = min(1, math.sin(math.pi * x / wide) * 2.2)        # 兩端收低
        if sparse:                                               # 草坡的稜線:一兩棵、一小群,中間空著
            body *= 0.62 if math.sin(x / 47 + seed) * math.sin(x / 83 + 2 * seed) > 0.12 else 0
            if body < 0.2:
                continue
        top = 238 - body * (168 + 22 * math.sin(x / 61 + seed) + rng.uniform(-34, 24))
        for _ in range(170):
            u, v = x + rng.normal(0, 17), top + rng.uniform(0, 1) ** 1.3 * (246 - top)
            size, k = rng.uniform(5, 12), int(rng.integers(-16, 17) - (v - top) * 0.16)
            draw.ellipse((u - size, max(v - size, 6), u + size, v + size * 0.8), fill=(104 + k, 138 + k, 72 + k // 2, 255))
    image = np.array(image)
    image[:4] = image[-4:] = 0                                   # 上下留透明列,貼圖重複時才不會冒出細線
    image[:, :3] = image[:, -3:] = 0
    green.Image.fromarray(image).save("textures/" + path)


RIDGE_TREES = ("沿線/樹影稜線1904_0.png", "沿線/樹影稜線1904_1.png", "沿線/樹影稜線1904_2.png", "沿線/樹影稜線1904_3.png")      # 前兩張是樹林,後兩張是草坡上零星的樹


def ridges(wood, allowed):
    """從軌道往兩側看,找出丘陵與天空交界的稜線,沿線立平面樹影;看得到古蹟的里程不擋視線"""
    for k, path in enumerate(RIDGE_TREES):
        treeline(path, 31 + k, k > 1)
    reach = np.arange(90.0, 1000.0, 8.0)
    turns = np.radians(np.arange(0, 360, 1.5))
    ways = np.c_[np.cos(turns), np.sin(turns)]
    shown, wooded = heights()[1], green.grow(wood)
    pick = lambda grid, q: grid[np.clip(np.rint((q[:, 1] - GRID_Z[0]) / CELL).astype(int), 0, len(GRID_Z) - 1), np.clip(np.rint((q[:, 0] - GRID_X[0]) / CELL).astype(int), 0, len(GRID_X) - 1)]
    found = {}
    for s in np.arange(10, line.LENGTH, 30):
        eye, up = arr(line.off(s, line.gap(s) / 2)), line.yt(s) + 2.6
        q = (eye + ways[:, None] * reach[None, :, None]).reshape(-1, 2)
        y = np.where(pick(shown, q), level(q), -99.0).reshape(len(ways), -1)
        best = ((y - up) / reach).argmax(1)
        for i, j in enumerate(best):
            p = eye + ways[i] * reach[j]
            if y[i, j] > up + 5:                                 # 只要比視線高的丘陵,平地的遠處不放
                found.setdefault(tuple(np.floor(p / 18).astype(int)), []).append((*p, *ways[i]))
    wide, rows, count = 34.0, {}, 0
    seen = arr([np.mean(v, axis=0) for v in found.values() if len(v) >= 2])
    p, way = seen[:, :2], seen[:, 2:] / np.hypot(*seen[:, 2:].T)[:, None]
    along = np.c_[-way[:, 1], way[:, 0]]
    ends = np.stack([p - along * wide / 2, p, p + along * wide / 2])
    good = np.all([pick(allowed, e) for e in ends], axis=0)
    for e in ends:
        good &= (np.minimum.reduce([model_gap(m, e) for m in MODELS]) > 22) & (BRIDGE_TREE.query(e)[0] > 14) & (metro().away(e) > 10) & (track_distance(e)[0] > 130)
    base = np.min([level(e) for e in ends], axis=0) - 0.6
    high = np.random.default_rng(1906).uniform(5.6, 7.6, len(p))
    for e in ends:
        good &= clear_view(e, base, high) >= high
    for k in np.flatnonzero(good):
        path = RIDGE_TREES[k % 2 + (0 if pick(wooded, p[k][None])[0] else 2)]
        ry = math.degrees(math.atan2(way[k, 0], way[k, 1]))
        rows.setdefault(path, []).append("building %.1f %.2f %.1f 0 %.1f 0 %g 0.02 %.1f %s 0 0 0 2 4 3" % (p[k, 0], base[k], p[k, 1], ry, wide, high[k], path))
        count += 1
    print("稜線樹影 %d 片,略過 %d" % (count, (~good).sum()))
    green.write("稜線_%s.txt" % NAME, ["#%s 丘陵稜線的平面樹影(世界座標子場景),由 tools/scene_gen/ts.py 產生;依軌道上的視線找出稜線,樹是示意" % NAME] + [row for key in sorted(rows) for row in rows[key]])


def crown(name, tone, blobs, trunk, seed, size=5.0, squash=0.8):
    """畫一張去背的樹:blobs 是一團團樹冠 (x, y, 橫半徑, 直半徑, 葉數),座標 0 到 256"""
    rng, image = np.random.default_rng(seed), green.Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = green.ImageDraw.Draw(image)
    for line_ in trunk:
        draw.line(line_[1:], fill=(92, 78, 62, 255), width=line_[0])
    for x, y, a, b, count in blobs:
        turn, far = rng.uniform(0, 2 * math.pi, count), np.sqrt(rng.uniform(0, 1, count))
        u, v = x + a * far * np.cos(turn), y + b * far * np.sin(turn)
        for p, q in sorted(zip(u, v), key=lambda w: -w[1]):      # 由下往上畫,上面亮、下面暗
            k = int(rng.integers(-13, 14) - (q - y) / b * 20)
            draw.ellipse((p - size, q - size * squash, p + size, q + size * squash), fill=(tone[0] + k, tone[1] + k, tone[2] + k // 2, 255))
    image = np.array(image)
    image[:3] = image[:, :3] = image[:, -3:] = 0
    green.Image.fromarray(image).save("textures/" + name)


BANYAN, ACACIA, PINE, SCREW, GROVE = ("沿線/樹_%s1904.png" % k for k in ("榕樹", "相思樹", "馬尾松", "林投", "遠林"))


def species():
    """榕樹:寬圓濃密;相思樹:疏、偏黃綠;馬尾松:層層平展;林投:貼地的劍形葉;遠林:四、五棵畫成一張,給遠處用"""
    crown(BANYAN, (70, 100, 52), [(128, 104, 104, 78, 1500), (62, 128, 50, 46, 420), (194, 128, 50, 46, 420), (128, 62, 66, 44, 460)], [(20, 128, 254, 128, 140), (9, 116, 254, 84, 150), (9, 142, 254, 178, 146)], 41)
    crown(ACACIA, (116, 134, 66), [(98, 92, 50, 40, 330), (160, 80, 52, 42, 330), (128, 48, 40, 32, 230), (190, 118, 32, 24, 130), (64, 124, 32, 24, 130)], [(9, 124, 254, 112, 160), (7, 112, 160, 92, 90), (7, 118, 180, 164, 84), (5, 112, 160, 64, 124), (5, 140, 130, 190, 118)], 42, 4.0)
    crown(PINE, (64, 92, 58), [(126, 34, 34, 13, 190), (104, 66, 44, 13, 230), (160, 82, 48, 13, 240), (92, 110, 50, 13, 240), (156, 134, 44, 12, 190)], [(8, 132, 254, 126, 32), (4, 128, 88, 100, 66), (4, 129, 104, 164, 82), (4, 130, 134, 90, 110), (4, 131, 154, 160, 134)], 43, 4.5, 0.6)
    rng, image = np.random.default_rng(44), green.Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = green.ImageDraw.Draw(image)
    for x, y in [(x, 236 - 95 * math.sin(math.pi * x / 256) * rng.uniform(0.3, 1)) for x in rng.uniform(34, 222, 46)]:
        for turn in rng.uniform(-math.pi * 1.05, math.pi * 0.05, 15):
            k, long = int(rng.integers(-20, 21)), rng.uniform(26, 44)
            draw.line((x, y, x + long * math.cos(turn), max(y + long * math.sin(turn), 6)), fill=(104 + k, 132 + k, 84 + k // 2, 255), width=4)
    image = np.array(image)
    image[:3] = image[:, :3] = image[:, -3:] = 0
    green.Image.fromarray(image).save("textures/" + SCREW)
    crown(GROVE, (82, 110, 58), [(46, 206, 40, 44, 420), (100, 176, 50, 60, 700), (160, 188, 50, 56, 620), (212, 208, 40, 42, 420), (130, 222, 110, 30, 700)], [], 45, 4.0)


NEAR = 210.0                                     # 離軌道這麼近的樹一棵一棵種;更遠的樹林改種「遠林」,一張抵四、五棵


def trees(layers, roads, homes, farms):
    """樹林範圍依堡圖的闊葉樹符號與 1900 年代的照片;樹種依當地低海拔常見的樹,每棵的位置與比例是示意"""
    bamboo()
    species()
    wood, grass, dune, town = (layers[k] for k in ("樹林", "草地", "沙丘", "街區"))
    rng = np.random.default_rng(1905)
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    edge = wood & ~(np.roll(wood, 1, 0) & np.roll(wood, -1, 0) & np.roll(wood, 1, 1) & np.roll(wood, -1, 1))
    slope = np.hypot(*np.gradient(heights()[0], CELL))
    noise, chance = np.sin(gx / 31 + 1.9 * np.sin(gz / 47)) * np.sin(gz / 27 + 1.6 * np.sin(gx / 53)), rng.random(gx.shape)
    hill = grass & (slope > 0.05)
    shore = green.grow(dune) & grass | dune & (noise > 0.55)     # 沙丘邊緣與沙丘上的草叢
    LEAFS, BUSH, BAMBOOS, BIG, SPARSE, COAST = range(6)
    spot, kinds = [], []
    for mask, count, kind in ((wood, 2, LEAFS), (edge, 1, BUSH), (hill & (noise > 0.6) & (chance < 0.5), 1, SPARSE), (hill & (chance > 0.985), 1, SPARSE),
                              (hill & (noise > 0.35) & (chance < 0.4), 1, BUSH), (shore & (chance < 0.45), 1, COAST), (town & (chance < 0.05), 1, BIG)):
        cells = np.c_[gx[mask], gz[mask]]
        for _ in range(count):
            spot.append(cells + rng.uniform(-5, 5, cells.shape))
            kinds.append(np.full(len(cells), kind))
    for q in farms:                                              # 農家旁一側的竹圍
        turn = rng.uniform(0, 2 * math.pi)
        a = turn + np.linspace(-1.1, 1.1, 6) + rng.normal(0, 0.1, 6)
        spot.append(q + (13 + rng.uniform(0, 2.5, (6, 1))) * np.c_[np.cos(a), np.sin(a)])
        kinds.append(np.full(6, BAMBOOS))
    p, kind = np.vstack(spot), np.concatenate(kinds)
    d = track_distance(p)[0]
    good = (d > np.where(kind == BAMBOOS, 9, 11)) & (d < np.where(kind == BAMBOOS, 700, SEEN)) & (away(p) > 3) & (cKDTree(roads).query(p)[0] > 5.5) & (cKDTree(homes).query(p)[0] > np.where(kind == BAMBOOS, 10.5, 7))
    good &= (BRIDGE_TREE.query(p)[0] > 12) & (HARBOUR_TREE.query(p)[0] > 14) & (metro().away(p) > 8)
    good &= np.minimum.reduce([model_gap(m, p) for m in MODELS]) > 5
    good &= np.minimum.reduce([model_gap(m, p) for m in OPEN]) > 1
    for path in streams():
        good &= cKDTree(path).query(p)[0] > 8
    p, kind, d = p[good], kind[good], d[good]
    base = level(p) - 0.45
    low, tall = arr([(5.5, 9.0), (1.8, 3.0), (4.6, 7.8), (8.0, 11.0), (4.5, 7.0), (1.6, 2.8)])[kind].T
    high = rng.uniform(low, tall)
    limit = clear_view(p, base, high)
    cut = (limit < high) & (limit >= 1.5)
    kind, high = np.where(cut, BUSH, kind), np.minimum(high, limit)
    keep = high >= 1.5
    pick = {LEAFS: ((LEAF[0], LEAF[1], BANYAN, ACACIA), (0.38, 0.22, 0.2, 0.2)), BUSH: ((SHRUB,), (1,)), BAMBOOS: ((BAMBOO,), (1,)), BIG: ((BANYAN,), (1,)),
            SPARSE: ((ACACIA, PINE), (0.6, 0.4)), COAST: ((SCREW, SHRUB), (0.75, 0.25))}
    rows, far = {}, {}
    for (x, z), y, h, k, away_ in zip(p[keep], base[keep], high[keep], kind[keep], d[keep]):
        if away_ > NEAR and k == LEAFS:
            far.setdefault((int(x // 15), int(z // 15)), []).append((x, y, z, h))
            continue
        texture = pick[k][0][int(rng.choice(len(pick[k][0]), p=pick[k][1]))]
        rows.setdefault(texture, []).append("tree %.1f %.2f %.1f %.1f %s" % (x, y, z, h, texture))
    merged = sum(map(len, far.values()))
    for group in far.values():                                   # 圖上樹冠頂約在六成高,放大後與單棵同高
        x, y, z, h = np.mean(group, axis=0)
        rows.setdefault(GROVE, []).append("tree %.1f %.2f %.1f %.1f %s" % (x, min(g[1] for g in group), z, h / 0.55, GROVE))
    print("樹木", {k.split("_")[1][:-4]: len(v) for k, v in rows.items()}, "遠處 %d 棵併成 %d 張" % (merged, len(far)), "為了視線改矮 %d、不種 %d" % (cut.sum(), (~keep).sum()))
    green.write("樹木_%s.txt" % NAME, ["#%s 的樹(世界座標子場景),由 tools/scene_gen/ts.py 產生;樹林範圍依 1904 年堡圖與老照片,樹種比例與位置是示意,擋到古蹟視線的已改矮或不種" % NAME]
                + [row for key in sorted(rows) for row in rows[key]])


# --- 碼頭 ---
# 1904 年堡圖沿岸畫出的突堤與渡船頭:(名稱, 岸端, 外端, 寬);位置由圖上量出,寬度與構造是示意。海關碼頭另有模型
JETTIES = [("淡水驛旁突堤", (7325, 11193), (7362, 11138), 5.0), ("淡水驛西側碼頭 1", (7401, 11250), (7413, 11208), 4.0),
           ("淡水驛西側碼頭 2", (7416, 11258), (7429, 11214), 4.0), ("淡水驛西側碼頭 3", (7431, 11266), (7445, 11224), 4.0),
           ("滬尾街渡船頭", (8078, 11622), (8091, 11580), 13.0), ("街尾碼頭 1", (8268, 11802), (8284, 11768), 7.0),
           ("街尾碼頭 2", (8326, 11852), (8334, 11812), 11.0), ("油車口碼頭", (9117, 12130), (9117, 12078), 9.0)]


def jetties(homes):
    top, rows, wood = SEA + 1.9, [], "沿線/舊站房木牆.png"
    for name, a, b, wide in JETTIES:
        a, b = arr(a), arr(b)
        long = float(np.hypot(*(b - a)))
        d = (b - a) / long
        n = np.array((-d[1], d[0]))
        ry = math.degrees(math.atan2(d[0], d[1]))
        print(name, "長 %.0f" % long, "岸端離水 %.0f 外端 %.0f" % (away(a)[0], away(b)[0]), "離軌道 %.0f" % track_distance(np.linspace(a, b, 9))[0].min())
        c = (a + b) / 2
        rows.append("#" + name)
        rows.append("building %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f 4.5 %s 0 0 0 2 %d 6" % (c[0], top - 4.5, c[1], ry, wide, long, STONE, 4 * round(long / 4)))
        rows.append("building %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f 0.14 %s 0 0 0 2 %.1f %.1f" % (c[0], top, c[1], ry, wide + 0.2, long + 0.2, STONE, wide, long * 0.75))
        for k in np.arange(long - 1, 3, -7):                     # 繫船的木樁
            for side in (-1, 1):
                q = a + d * k + n * side * (wide / 2 - 0.35)
                if away(q)[0] < -2 and track_distance(q[None])[0][0] > 5:
                    rows.append("building %.2f %.2f %.2f 0 %.2f 0 0.24 0.24 0.9 %s 0 0 0 2 1 1" % (q[0], top, q[1], ry, wood))
        for side, k in ((-1, long - 6), (1, long - 13)):         # 靠岸的舢舨
            q = a + d * k + n * side * (wide / 2 + 1.7)
            if away(q)[0] > -5 or track_distance(q[None])[0][0] < 9:
                continue
            rows.append("flexroof %.2f %.2f %.2f 0 %.2f 0 1.1 4.6 2.1 7.4 0.95 0 0 %s" % (q[0], SEA - 0.3, q[1], ry, wood))
            rows.append("building %.2f %.2f %.2f 0 %.2f 0 1.6 2.4 0.85 沿線/竹篷1904.png 0 0 0 2 4 3" % (q[0], SEA + 0.6, q[1], ry))
    rows.append("#街前的亂石灘")
    rng, shore, stones = np.random.default_rng(31), bc.dense(SHORE, 2.6), 0
    town = inside("街區", shore) | (cKDTree(np.vstack([bc.dense(ring, 5.0) for ring in paths("街區")])).query(shore)[0] < 30)
    for p in shore[town & (shore[:, 0] > 7450) & (shore[:, 0] < 8560)]:
        q = p + rng.normal(0, 1.5, 2)
        if track_distance(q[None])[0][0] < 5 or min(model_gap(m, q)[0] for m in MODELS) < 2 or min(np.hypot(*(arr(a) + (arr(b) - arr(a)) * t - q)) for _, a, b, _ in JETTIES for t in (0, .5, 1)) < 9:
            continue
        size = rng.uniform(0.7, 1.9)
        low = min(float(level(q)[0]), SEA) - 0.6
        rows.append("building %.2f %.2f %.2f %.0f %.0f %.0f %.2f %.2f %.2f %s 0 0 0 2 1 1" % (q[0], low, q[1], rng.uniform(-28, 28), rng.uniform(0, 180), rng.uniform(-28, 28), size, size * rng.uniform(0.6, 1), max(float(level(q)[0]), SEA) + rng.uniform(0.15, 0.7) - low, ts_tex.ROCK))
        stones += 1
    print("亂石", stones)
    spots = np.array([(x, z) for x in np.arange(8150, 8620, 4.0) for z in np.arange(11700, 12060, 4.0)])       # 海關東邊岸上的長棚
    gap, reach = away(spots), track_distance(spots)[0]
    lanes = cKDTree(np.vstack([bc.dense(path, 2.0) for path in paths("滬尾街道路") + paths("西段道路")]))
    fit = (gap > 7) & (gap < 40) & (reach > 9) & (lanes.query(spots)[0] > 8) & (np.min([model_gap(m, spots) for m in MODELS + OPEN], 0) > 14) & (cKDTree(homes).query(spots)[0] > 18)
    print("長棚候選", int(fit.sum()), spots[fit][:3].tolist())
    if fit.any():
        p = spots[fit][np.argmin(gap[fit])]
        near = SHORE_TREE.query(p)[1]
        d = bc.straight(SHORE, 1.0)
        d = d[min(near + 8, len(d) - 1)] - d[max(near - 8, 0)]
        ry = math.atan2(d[1], d[0])
        row = block(p, ry, 22, 6.5, 2.7, STONE).split()
        along, across, top = np.array((math.cos(ry), math.sin(ry))), np.array((-math.sin(ry), math.cos(ry))), float(row[2]) + float(row[9])
        rows.append("#岸邊長棚(位置是示意)")
        for k in np.linspace(-10.5, 10.5, 6):
            for side in (-3, 3):
                q = p + along * k + across * side
                rows.append("building %.2f %s %.2f 0 %s 0 0.26 0.26 %.2f %s 0 0 0 2 1 1" % (q[0], row[2], q[1], row[5], top - float(row[2]), wood))
        rows += ["gableroof %s %.2f %s 0 %.2f 0 6.5 22 1.5 0 0.8 0.5 %s" % (row[1], float(row[2]) + float(row[9]), row[3], float(row[5]) + 90, ts_tex.SHED)]
    green.write("碼頭_%s.txt" % NAME, ["#%s 沿岸的碼頭與舢舨(世界座標子場景),由 tools/scene_gen/ts.py 產生" % NAME, "#位置依 1904 年臺灣堡圖,寬度、構造與船是示意"] + rows)


# --- 戎克船(ts_junk.py 的模型)---
# (種類, 里程, 離水邊多遠, 船頭相對於往淡水站方向的角度):停泊的順著水流同向,數量與位置是示意
JUNKS = [("戎克船_停泊", 455, 104, -5), ("戎克船_停泊", 600, 75, 9), ("戎克船_停泊", 715, 104, 2), ("戎克船_停泊", 760, 78, -8), ("戎克船_停泊", 930, 88, 5), ("戎克船_停泊", 1190, 70, -4),
         ("戎克船_停泊", 1330, 92, 8), ("戎克船_揚帆", 1010, 285, 172), ("戎克船_揚帆", 1500, 210, 12), ("戎克船_揚帆", 1960, 165, 168), ("戎克船_揚帆", 2260, 230, 8)]
# 岸邊成群的河船 (里程, 離水邊, 艘數):老照片上一群一群靠在街前
RIVER_BOATS = [(330, 40, 4), (560, 38, 5), (660, 40, 4), (850, 40, 5), (1040, 42, 4), (1260, 40, 3), (1690, 60, 1), (2330, 70, 2)]


def junks():
    rows = []
    rng = np.random.default_rng(1908)
    small = [("淡水河船", s + 9.5 * (k - (n - 1) / 2), out + 5 * (k % 2) + rng.uniform(-1.5, 1.5), rng.uniform(-14, 14) + 180 * (rng.random() < 0.3)) for s, out, n in RIVER_BOATS for k in range(n)]
    for kind, s, out, turn in JUNKS + small:
        a, b = arr(line.off(s, 0)), arr(line.off(s + 4, 0))
        d = (b - a) / np.hypot(*(b - a))
        n = np.array((-d[1], d[0]))
        n = n if away(a + n * 150)[0] < away(a - n * 150)[0] else -n
        reach = np.arange(0, 700, 2.0)
        found = np.flatnonzero(away(a + n * reach[:, None]) <= -out)
        if not len(found):
            print("河面不夠寬,略過", kind, s)
            continue
        p = a + n * reach[found[0]]
        gaps = [track_distance(p[None])[0][0], BRIDGE_TREE.query(p)[0], HARBOUR_TREE.query(p)[0]] + [min(np.hypot(*(p - q)) for q in (u, v)) for _, u, v, _ in JETTIES]
        if gaps[0] < (28 if kind != "淡水河船" else 14) or gaps[1] < 45 or gaps[2] < 60 or min(gaps[3:]) < (24 if kind != "淡水河船" else 12):
            print("太靠近軌道、橋或碼頭,略過", kind, s, [round(float(v)) for v in gaps[:3]], round(float(min(gaps[3:]))))
            continue
        heading = math.atan2(-d[1], -d[0]) + math.radians(turn)  # 船頭方向;匯入角度 θ 的 +z 朝 (-sinθ, cosθ)
        rows.append("import %s.txt %.1f %.2f %.1f %.1f" % (kind, p[0], SEA, p[1], math.degrees(math.atan2(-math.cos(heading), math.sin(heading)))))
    print("戎克船與河船", len(rows), "艘")
    return ["#戎克船與河船:位置與數量是示意"] + rows


# --- 車站 ---
# 站名括號裡的舊地名:堡圖上離站最近的地名;漁人碼頭站附近沒有地名,依地貌取
OLD_NAMES = {"V21": "淡水驛", "V22": "滬尾街", "V23": "領事館", "V24": "油車口", "V25": "竹仔林", "V26A": "中崙", "V26": "沙丘"}


def sign(ref, name):
    """站名牌貼圖,字數多時縮小;檔名「站名看板單」供網頁版認出車站"""
    image = green.Image.new("RGB", (1024, 64), (206, 36, 52))
    draw = green.ImageDraw.Draw(image)
    font = lambda size: green.ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", size)
    size = 38
    while draw.textlength(name + "站", font=font(size)) > 400:
        size -= 1
    left = 256 - (64 + draw.textlength(name + "站", font=font(size))) / 2
    for x in (left, left + 512):
        draw.ellipse((x, 6, x + 52, 58), fill="white")
        draw.text((x + 26, 32), ref, (206, 36, 52), font=font(20 if len(ref) > 3 else 22), anchor="mm")
        draw.text((x + 64, 32), name + "站", "white", font=font(size), anchor="lm")
    image.save("textures/沿線/%s站看板單.png" % name)
    return "沿線/%s站看板單.png" % name


def totem(ref, name):
    """直式站名柱:站號圓圈、直書站名,舊地名用較小的字"""
    image = green.Image.new("RGB", (128, 1024), (62, 65, 74))
    draw = green.ImageDraw.Draw(image)
    font = lambda size: green.ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", size)
    draw.rectangle((0, 0, 127, 190), fill=(200, 36, 48))
    draw.rectangle((8, 8, 119, 182), fill="white")
    for x in (28, 54, 80):                                       # 三道斜線
        draw.polygon([(x, 130), (x + 14, 130), (x + 30, 62), (x + 16, 62)], fill=(0, 128, 128))
    draw.ellipse((24, 205, 104, 285), fill="white")
    draw.text((64, 245), ref, (206, 36, 52), font=font(28 if len(ref) > 3 else 34), anchor="mm")
    now, old = name.rstrip("）").split("（")
    rows = [(now, 40)] if now.startswith("V") else [(c, 60) for c in now]
    rows += [("站", 60), ("︵", 44)] + [(c, 48) for c in old] + [("︶", 44)]
    scale = min(1, 700 / sum(size * 1.14 for _, size in rows))
    y = 305
    for text, size in rows:
        size *= scale
        draw.text((64, y + size * 0.57), text, "white", font=font(int(size)), anchor="mm")
        y += size * 1.14
    image.save("textures/沿線/%s站名柱.png" % name)
    return "沿線/%s站名柱.png" % name


def clear_glass():
    """透明玻璃側牆:引擎只分全透與不透,所以只留細框,其餘全透"""
    image = green.Image.new("RGBA", (512, 256), (226, 240, 242, 0))
    draw = green.ImageDraw.Draw(image)
    draw.rectangle((0, 0, 5, 255), fill=(236, 240, 240, 255))
    image.save("textures/沿線/輕軌玻璃_透明.png")
    return "沿線/輕軌玻璃_透明.png"


def stations():
    bc.line = line                                               # bc_sta.py 的零件改用這條線
    import bc_sta
    line.sign, bc_sta.sta.totem_texture = sign, totem            # 用這條線自己的站名,不改淡海線共用的貼圖
    rows = ["#%s 的七座車站(世界座標子場景),由 tools/scene_gen/ts.py 產生;沿用藍海線的平面車站,位置東段依定線圖,V24 以西是推定" % NAME]
    for ref, name, s in line.STATIONS:
        a, b = line.DETAILED[ref]
        title = "%s（%s）" % ("輕軌淡水" if ref == "V21" else name, OLD_NAMES[ref])
        part = bc_sta.side_station(ref, title) if ref == "V21" else bc_sta.island(ref, title, -1 if ref == "V26" else 1, max(5, round((b - a) / 10)))
        rows += [row.replace(bc_sta.GLASS, clear_glass()) for row in part] if ref == "V22" else part      # 滬尾街站的側牆看得到河
        print(ref, name, "里程 %.0f" % s, "軌面標高 %.2f" % (line.yt(s) + ZERO), "兩軌相距 %.1f" % line.gap(s), "在橋上" if bridged(s) else "")
    green.write("輕軌站_%s.txt" % NAME, rows)


# --- 小地圖底圖與主場景 ---
def base_map(layers):
    """每像素 2 公尺,上北左西"""
    colors = dict(樹林=(150, 182, 128), 草地=(214, 222, 190), 水田=(190, 212, 160), 街區=(226, 204, 184), 沙丘=(236, 222, 180), 泥灘=(196, 184, 160))
    edge = heights()[2]
    image = np.full((*edge.shape, 3), (214, 222, 190), float)
    for name, mask in layers.items():
        image[mask] = colors[name]
    image = green.Image.fromarray(image[::-1, ::-1].astype("uint8")).resize((edge.shape[1] * 5, edge.shape[0] * 5), green.Image.BICUBIC)
    draw = green.ImageDraw.Draw(image)
    left, top = GRID_X[-1] + CELL / 2, GRID_Z[-1] + CELL / 2
    pixel = lambda points: [((left - x) / 2, (top - z) / 2) for x, z in points]
    draw.polygon(pixel(RING), fill=(170, 201, 222), outline=(70, 110, 140))
    mask = harbour(np.c_[[v.ravel() for v in np.meshgrid(GRID_X, GRID_Z)]].T)[0].reshape(edge.shape) > 0
    for j, i in zip(*np.nonzero(mask & (edge <= 0))):
        draw.rectangle((*pixel([(GRID_X[i] + 5, GRID_Z[j] + 5)])[0], *pixel([(GRID_X[i] - 5, GRID_Z[j] - 5)])[0]), fill=(222, 222, 216))
    for key in ("滬尾街道路", "淡水驛一帶道路", "西段道路"):
        for path in paths(key):
            draw.line(pixel(path), fill=(150, 120, 90), width=2)
    for path in paths("溪"):
        draw.line(pixel(path), fill=(120, 165, 200), width=2)
    image.save("textures/map_%s.png" % NAME)
    return (GRID_X[0] + GRID_X[-1]) / 2, (GRID_Z[0] + GRID_Z[-1]) / 2


def scene(center):
    crossing = [[], []]
    for item in CROSSOVERS:
        line.CROSSOVER = item
        for k, part in enumerate(line.crossover()[:2]):
            crossing[k] += part
    rows = ["#淡海輕軌二期(淡水漁人碼頭站到淡水站)走在 1904 年的淡水,由 tools/scene_gen/ts.py 產生(整個檔會被改寫)", "#線形依現況計畫,地勢、河岸、街區依 1904 年臺灣堡圖描繪,水上架橋;房屋造型與樹木是示意",
            "#資料來源: © OpenStreetMap contributors (ODbL)、國土測繪中心等高線、新北市政府捷運工程局定線圖", "map map_%s.png %g %g 2" % (NAME, *center), "latlon 25.0657556 121.5181223",
            "vehiclesound roll 行駛_滾動.wav 1", "vehiclesound motor 行駛_馬達.wav 1 220", "vehiclesound brake 行駛_煞車.wav 1",
            "#平板車廂,同 scene_淡海輕軌.txt", "vehicle 7 2.65 0.35 0.6 1.8 0 1.85", SKY["in"] % "西"]
    rows += ["import %s_%s.txt %s" % (name, NAME, green.ANCHOR) for name in ("地形", "河面", "軌道結構", "輕軌站", "方塊", "碼頭", "樹木", "稜線")]
    rows += ["#淡江大橋:1904 年還不存在,和輕軌一樣是現代元素", "import 淡江大橋.txt %s" % green.ANCHOR]
    rows += ["#漁人碼頭:現代的港區,1904 年北側是沙灘、南側是水面"] + ["import %s.txt %s" % (name, green.ANCHOR) for name in HARBOUR]
    rows += ["#歷史建築"] + ["import %s.txt %.2f %.2f %.2f %g" % (name, x, model_level(i), z, turn) for i, (name, x, z, turn, _) in enumerate(MODELS)]
    rows += junks()
    rows += ["#捷運淡水站:同樣是現代元素,站體與淡水線共用", metro().import_line(), "import 捷運淡水站外_%s.txt %s" % (NAME, green.ANCHOR)]
    for title, way, marks in (("淡水漁人碼頭站往淡水站", "in", crossing[1]), ("淡水站往淡水漁人碼頭站", "out", crossing[0])):
        change = zip(SKY_CHANGE, (("中", "西") if way == "out" else ("東", "中")))
        begin, part = line.commands(line.D[way], line.on_main, 0.0, None, marks + [(k, SKY[way] % name) for k, name in change])
        rows += ["#" + title, begin, SKY[way] % ("東" if way == "out" else "西")] + part
    green.write(MAIN, rows)


def main():
    print("全長 %.1f" % line.LENGTH, "最大坡度 %.1f‰" % (np.abs(np.diff(line.HEIGHT) / np.diff(line.KNOTS)).max() * 1000),
          "架橋", [(round(a), round(b)) for a, b in line.BRIDGES], "共 %.0f 公尺" % sum(b - a for a, b in line.BRIDGES))
    textures()
    layers = terrain()
    river()
    structures()
    ridges(layers["樹林"], layers["樹林"] | layers["草地"])
    town = blocks()
    trees(layers, *town)
    jetties(town[1])
    stations()
    green.write("捷運淡水站外_%s.txt" % NAME, ["#捷運淡水站外的高架與軌道(世界座標子場景),由 tools/scene_gen/ts_mrt.py 產生;只供觀看,不能行駛",
                                           "#線形: © OpenStreetMap contributors (ODbL)"] + metro().rows(level) + metro().footing())
    scene(base_map(layers))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
