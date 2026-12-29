"""淡海輕軌藍海線(濱海沙崙到淡水漁人碼頭):scene_淡海輕軌.txt 裡另起的兩條路線,以及地形、出海口與海面、道床、引道橋、電車線。

線形在 bc.json(bc_fit.py),標高在 bc_dem.json(dh_dem.py)加上電子地圖的標高點;場景高度 = 標高 - 6.5,所以海平面是 -6.5。
做法:把 dh.py 另外載入一份(下面的 line),換成藍海線的線形、縱斷面、路口與車站,dh.py 與 dh_town.py 的工具就能照里程使用。
里程 0 = 綠山線里程 6000(濱海沙崙站前),月台段與綠山線鋼軌重合。西邊 EAST_END 以外的東西由藍海線的程式產生,以東由綠山線的程式產生。
執行順序:dh.py、bc.py、bc_bridge.py、bc_sta.py、wharf.py、bc_town.py。
"""
import functools
import importlib.util
import json
import math
import os
import sys

import numpy as np
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from scipy.spatial import cKDTree

import dh as green
from sky import SUNSET

SP = green.SP
SEA = -6.45                                      # 海面的場景高度(平均海平面)
GREEN_X = green.BLUE_X                           # 地形的接縫(世界 X,格線上)
BEGIN, END = "#<藍海線軌道:由 tools/scene_gen/bc.py 產生,以下到結束標記會被改寫>", "#<藍海線軌道結束>"

# 軌道旁路面或橋面的標高:(里程, 標高)。濱海沙崙路口 20.3、16、13、12、7、6、5 是電子地圖的標高點,橋面為估計
LEVEL = [(0, 20.34), (196, 20.34), (258, 17.6), (320, 15.8), (440, 13.4), (452, 13.2), (487, 12.8), (534, 12.2), (600, 12.2), (700, 10.0),
         (719, 9.7), (890, 7.4), (970, 6.9), (1012, 6.8), (1075, 7.3), (1158, 10.8), (1217, 11.4), (1277, 10.9), (1342, 9.7), (1450, 6.0), (1500, 5.4),
         (1665, 5.0), (1775, 5.0), (1905, 5.6), (1950, 5.6), (2100, 5.0), (2255, 5.0), (2470, 5.0)]
JUNCTIONS = ((452, 487), (612, 638), (698, 719), (970, 1006), (1726, 1768), (1911, 1945), (2262, 2329))      # 黃色鋪面(2024 年航照)
CROSSWALKS = ((66, 1), (153, 1), (460, 1), (477, 1), (594.5, 1), (634, 1), (703, 1), (715, 1), (1009, 0), (1717, 1), (1770, 1), (1913, 1), (1940, 1), (2263.6, 1), (2280, 1))
DETAILED = {"V28": (539.0, 589.0), "V27": (1671.0, 1711.0), "V26": (2415.0, 2445.0)}
SLAB = ((1006, 1580), (1640, 1726), (1900, 1911), (1945, 1962), (2330, 2465))        # 整片混凝土
SOIL = ((487, 698), (719, 738))
CROSSOVER, PORTAL = (2353.0, 2404.0, 50.0), 2372.0       # 漁人碼頭站前交叉軌的兩端與道岔半徑、跨越它的門型電桿(2024 年航照)
# 站前轉彎處直走穿過路口的兩條留置軌:(哪個方向的軌道, 分岔里程, 末段直線的方向, 止衝擋);位置依 OSM
TAILS = (("out", 2295.0, (-20.3, -48.8), (9911.0, 12833.9)), ("in", 2294.0, (-19.8, -48.5), (9906.9, 12835.8)))
TAIL_WALKS, TAIL_GRASS = (12902.3, 12873.5), 12870.0     # 留置軌上兩條行人穿越道的世界 Z、以南鋪草
DECK = 1075.0, 1450.0                            # 兩旁有護欄的引道與橋(OSM 的 bridge 段)
ARCH = 1158.0, 1277.5                            # 藍海橋拱橋段(bc_bridge.py)
VIADUCT = 1277.5, 1396.0                         # 拱橋西側架空的引道橋,淡海路 280 巷從下面通過
# 兩側車道中心的側移:(里程, 北側, 南側);量自航照。寬度見 bc_town.py
LANES = [(170, -8.6, 17.4), (390, -9.6, 18.6), (440, -9.0, 17.0), (540, -10.8, 15.6), (640, -9.6, 14.8), (790, -9.2, 14.8), (960, -8.8, 14.6),
         (1000, -9, 14.6), (1435, -6.3, 18.3), (1490, -6.6, 17.4), (1590, -7.6, 14.8), (1670, -8.6, 14.8), (1726, -8.6, 14.8), (1770, -6.6, 8.4), (1900, -6.6, 8.2),
         (1950, -6.6, 8.0), (2262, -6.6, 8.6), (2470, -11, 14)]

# 海岸線:2024 年正射影像上的水邊,(像素 x, y),左上角是世界 (10500, 14150)、每像素 0.6667 公尺
_PIXEL = lambda points: [(10500 - x / 1.5, 14150 - y / 1.5) for x, y in points]
BEACH = _PIXEL([(-1000, 1290), (-700, 1130), (-400, 960), (-150, 850), (0, 760), (100, 735), (200, 690), (300, 620), (400, 565), (480, 505), (540, 440), (600, 380), (680, 315),
                (740, 270), (840, 252), (880, 265), (893, 300), (903, 350), (888, 388)])
WEST_BANK = _PIXEL([(893, 440), (930, 490), (960, 560), (985, 610), (1003, 660), (993, 720), (990, 790), (1010, 840), (1050, 890), (1100, 920), (1150, 937),
                    (1200, 930), (1235, 890), (1255, 850), (1300, 810), (1360, 775), (1430, 740), (1500, 725), (1560, 712), (1640, 690)])
EAST_BANK = _PIXEL([(1640, 660), (1560, 680), (1500, 693), (1420, 715), (1340, 745), (1290, 770), (1240, 820), (1215, 870), (1180, 893), (1130, 885), (1080, 860), (1055, 815),
                    (1060, 740), (1085, 660), (1095, 590), (1085, 540), (1060, 490), (1030, 460), (1010, 420), (990, 370), (960, 310), (920, 255), (870, 215)])
SEAWALL = _PIXEL([(800, 180), (700, 145), (600, 95), (500, 60), (440, 35), (400, 0), (350, -100), (330, -300), (420, -600), (600, -850), (640, -1500)])
BAR = _PIXEL([(930, 440), (962, 446), (990, 500), (1004, 560), (980, 566), (945, 500)])               # 退潮時露出的沙洲
DUNE = _PIXEL([(-1000, 1420), (-700, 1260), (-400, 1080), (-150, 950), (0, 870), (80, 850), (150, 790), (300, 760), (400, 660), (540, 570), (590, 490), (680, 400), (800, 325),
               (860, 370), (888, 388)])                                                                # 沙灘內側的草叢線
# 淡水河北岸,由東往西: © OpenStreetMap contributors (ODbL)
RIVER_BANK = [(8780, 12080), (8886, 12098), (8966, 12098), (9041, 12121), (9170, 12160), (9314, 12180), (9381, 12166), (9462, 12148), (9527, 12155), (9577, 12186), (9616, 12215),
              (9657, 12238), (9685, 12244), (9760, 12278), (9803, 12319), (9880, 12316), (9907, 12316), (9924, 12341), (9932, 12374), (9954, 12382), (9974, 12428), (9956, 12459),
              (9986, 12524), (10022, 12591), (10066, 12649), (10096, 12720), (10114, 12737), (10206, 12758), (10451, 12799), (10583, 12822), (10807, 12859), (10955, 12883),
              (11092, 12907), (11222, 12926), (11349, 12930)]
# 漁人碼頭(2024 年正射影像):南防波堤內側、碼頭岸壁、北防波堤;由南堤堤頭往東繞港池一圈,接到沙灘西端
SOUTH_MOLE = [(11349, 12930), (11345, 12942), (11275, 12956), (11200, 12946), (11085, 12923)]
QUAYS = [(11085, 12923), (10960, 12903), (10900, 12898), (10899, 12917), (10842, 12908), (10775, 12896), (10768, 12890), (10757, 12872), (10680, 12860), (10583, 12845),
         (10500, 12940), (10498, 12955), (10515, 13010), (10530, 13045), (10622, 13058), (10687, 13001), (10745, 13008), (10800, 13020), (10847, 13026), (10851, 13103),
         (10986, 13131), (10989, 13056), (11060, 13050), (11055, 13240), (11078, 13240), (11080, 13180), (11147, 13179), (11156, 13158), (11195, 13140), (11215, 13098), (11250, 13080)]
NORTH_MOLE = [(11250, 13080), (11262, 13060), (11300, 13030), (11385, 13002), (11398, 13018), (11385, 13034), (11305, 13060), (11282, 13087), (11250, 13142), (11210, 13202),
              (11188, 13242), (11167, 13290)]
QUAY = 3.0 - 6.5                                 # 碼頭地面的場景高度(估計)
# 電子地圖的標高點
SPOTS = [(*p, h) for p, h in zip(_PIXEL([(803, 72), (1248, 88), (1420, 206), (1396, 395), (1450, 22), (808, 425), (690, 533), (662, 598), (772, 676), (831, 738), (546, 710),
                                         (436, 717), (480, 859), (790, 812), (906, 918), (132, 990), (6, 1126), (463, 1110), (1391, 773), (1498, 690), (1051, 970), (1484, 935),
                                         (1325, 1020), (935, 1142), (720, 1160)]),
                                 (7, 8, 16, 7, 23, 5, 6, 4, 5, 6, 6, 5, 5, 4, 6, 6, 4, 5, 6, 7, 4, 4, 6, 6, 6))]
SPOTS += [(10300, 13050, 5), (10250, 12800, 5), (10050, 12700, 5), (9900, 12750, 5), (10400, 12900, 4), (9800, 12950, 6), (9700, 13200, 6)]


def ease(v, a, b):
    return green.ground._ease(np.asarray(v, float), a, b)


def load(name, module=None, section=4):
    """載入 tools/scene_gen 的程式一份,裡面的 import dh 換成 module;section 是給它的分段參數"""
    spec = importlib.util.spec_from_file_location(name + "_blue", SP + "/%s.py" % name)
    result = importlib.util.module_from_spec(spec)
    keep, argv = sys.modules.get("dh"), sys.argv
    if module:
        sys.modules["dh"] = module
    sys.argv = [name, str(section)]
    try:
        spec.loader.exec_module(result)
    finally:
        sys.modules["dh"], sys.argv = keep, argv
    return result


def setup():
    """藍海線版的 dh 模組"""
    m = load("dh")
    data = json.load(open(SP + "/bc.json", encoding="utf-8"))
    m.D = data
    m.OUT, m.IN = m.trace(data["out"]), m.trace(data["in"])
    m.LENGTH = m.OUT[-1, 0]
    m.OUT_TREE, m.IN_TREE = cKDTree(m.OUT[:, 1:3]), cKDTree(m.IN[:, 1:3])
    table = np.array(LEVEL, float)
    knots = np.arange(0, m.LENGTH - m.KNOT / 2, m.KNOT)
    m.KNOTS = np.append(knots, m.LENGTH)
    fine = np.arange(-60, m.LENGTH + 60, 1.0)                    # 變坡處以 60 公尺的移動平均磨圓,車站與大路口保持水平
    raw = np.interp(fine, table[:, 0], table[:, 1])
    flat = np.convolve(np.pad(raw, 30, "edge"), np.ones(61) / 61, "valid")
    for a, b in ((-60, 196), (520, 605), (1650, 1780), (2395, 2600)):
        keep = (1 - ease(np.maximum(a - fine, fine - b), 0, 30))
        flat = flat * (1 - keep) + raw * keep
    m.HEIGHT = np.interp(m.KNOTS, fine, flat) - green.ground.ZERO - m.SURFACE
    m.HEIGHT[m.KNOTS <= 180] = green.yt(6040)
    m.LAND = m.HEIGHT
    m.STATIONS = [(ref, name, sum(DETAILED[ref]) / 2) for ref, name in (("V28", "台北海洋大學"), ("V27", "沙崙"), ("V26", "淡水漁人碼頭"))]
    m.DETAILED, m.LEVEL_JUNCTIONS, m.CROSSWALKS, m.SOIL, m.SLAB = DETAILED, JUNCTIONS, CROSSWALKS, SOIL, SLAB
    m.LANES, m.GROUND_END, m.SHARED_END, m.NOISE_WALLS, m.EQUIPMENT = np.array(LANES, float), -100.0, -1.0, (), (-9.0, -8.0)
    m.LEVEL_BREAKS = sorted({float(k) for pair in JUNCTIONS + SLAB + SOIL + (DECK, ARCH, VIADUCT) + tuple(DETAILED.values()) for k in pair}
                            | {q + u for q, _ in CROSSWALKS for u in (-1.6, 1.6)})
    m.CROSSOVER = CROSSOVER
    m.lift, m.LEVEL_WIDTH = (lambda s: 0.0), 3.0
    m.road = lambda s: np.interp(s, m.KNOTS, m.HEIGHT) + m.SURFACE
    m.depot_distance = lambda points: np.full(len(np.atleast_2d(points)), 1e6)
    m.SECTIONS = {4: dict(first=START, last=m.LENGTH, out="街景_濱海沙崙至淡水漁人碼頭.txt", osm="bc_osm.json", map="bc_map.json", grid=(GRID_X, GRID_Z))}
    m.GRID_X, m.GRID_Z = GRID_X, GRID_Z
    m.streams, m.heights = streams, lambda: heights()[:2]
    return m


GRID_X, GRID_Z = np.arange(GREEN_X, 11421.0, 10.0), np.arange(12100.0, 14901.0, 10.0)
START = 180.0                                    # 濱海沙崙大路口的西緣;以東的道床與鋪面由 dh_town.py 產生
line = None


@functools.lru_cache(None)
def tails():
    """留置軌:各是一段圓弧接直線,與正線相切、到止衝擋為止。回傳 [(軌道, 里程, vbranch 指令, 折線 [(x, y, z), ...]), ...]"""
    result = []
    for way, s, last, end in TAILS:
        p, h = line.at(s)
        if way == "in":
            main = on_main(line.IN)
            own = np.interp(s, main[::-1], line.IN[::-1, 0])
            p, h = np.array([np.interp(own, line.IN[:, 0], line.IN[:, i]) for i in (1, 2)]), float(np.interp(own, line.IN[:, 0], line.IN[:, 3])) + math.pi
        p, f, d = np.asarray(p), np.array((math.cos(h), math.sin(h))), np.array(last) / math.hypot(*last)
        turn = math.atan2(f[0] * d[1] - f[1] * d[0], f @ d)
        u, v = np.linalg.solve(np.column_stack([f, d]), np.array(end) - p)
        radius, tail = u / math.tan(abs(turn) / 2), v - u
        assert radius > 100 and tail > 0, "留置軌的線形不合理"
        side = np.array((-f[1], f[0])) * math.copysign(1, turn)
        arc = [p + radius * (math.sin(a) * f + (1 - math.cos(a)) * side) for a in np.linspace(0, abs(turn), 23)]
        points = arc + [arc[-1] + d * k for k in np.linspace(0, tail, 9)[1:]]
        y = line.yt(s)
        print("留置軌 半徑 %.0f 轉角 %.1f 直線 %.1f" % (radius, math.degrees(turn), tail))
        result.append((way, s, "vbranch curve %.3f %.4f 0 %s %.3f" % (radius, math.degrees(turn), "forward" if way == "out" else "backward", tail),
                       [(q[0], y, q[1]) for q in points]))
    return result


def tail_distance(points):
    """到留置軌中線的距離、最近處的折線點(每公尺一點)與切線方向"""
    path = [dense(np.array(t[3])[:, [0, 2]], 1.0) for t in tails()]
    turn = np.concatenate([np.gradient(q, axis=0) for q in path])
    path = np.concatenate(path)
    distance, i = cKDTree(path).query(np.atleast_2d(points))
    return distance, path[i], turn[i] / np.hypot(*turn[i].T)[:, None]


# --- 水陸分界 ---
def inside(ring, points):
    """點是否在多邊形內(每個點往右穿過奇數條邊)"""
    a, points = np.asarray(ring, float), np.asarray(points, float)
    b = np.roll(a, -1, 0)
    keep = a[:, 1] != b[:, 1]
    a, b = a[keep], b[keep]
    result = np.zeros(len(points), bool)
    for i in range(0, len(points), 2000):
        x, z = points[i:i + 2000, 0, None], points[i:i + 2000, 1, None]
        cross = ((a[:, 1] > z) != (b[:, 1] > z)) & (x < (b[:, 0] - a[:, 0]) * (z - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0])
        result[i:i + 2000] = cross.sum(1) % 2 == 1
    return result


def straight(points, step=4.0):
    """折線加密但不磨圓"""
    points = np.array(points, float)
    size = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    s = np.unique(np.r_[size, np.arange(0, size[-1], step)])
    return np.c_[np.interp(s, size, points[:, 0]), np.interp(s, size, points[:, 1])]


def dense(points, step=4.0):
    points = np.array(points, float)
    size = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
    s = np.linspace(0, size[-1], max(2, round(size[-1] / step)))
    result = np.c_[np.interp(s, size, points[:, 0]), np.interp(s, size, points[:, 1])]
    kernel = np.ones(7) / 7                                      # 折線磨圓
    if len(result) > 14:
        result = np.c_[[np.convolve(np.pad(v, 3, "edge"), kernel, "valid") for v in result.T]].T
    return result


@functools.lru_cache(None)
def water_ring():
    far = [(14000, 15150), (14000, 12930)]                       # 外海
    return np.vstack([straight(SOUTH_MOLE + QUAYS[1:] + NORTH_MOLE[1:-1]), dense(BEACH + WEST_BANK), dense(EAST_BANK + SEAWALL), far])


@functools.lru_cache(None)
def river_ring():
    return np.vstack([dense(RIVER_BANK), [(14000, 12930), (14000, 10500), (8780, 10500)]])


def wet(points):
    return inside(water_ring(), points) | inside(river_ring(), points)


@functools.lru_cache(None)
def shore_lines():
    lines = [dense(BEACH), dense(WEST_BANK + EAST_BANK[:1])[:-1], dense(EAST_BANK), dense(SEAWALL), dense(RIVER_BANK), straight(SOUTH_MOLE), straight(QUAYS), straight(NORTH_MOLE)]
    return cKDTree(np.vstack(lines)), np.concatenate([np.full(len(p), k) for p, k in zip(lines, (0, 1, 1, 2, 2, 2, 3, 2))])


def shore(points):
    """離水邊的距離(陸地為正)與岸的種類:0 沙灘、1 河岸、2 海堤、3 碼頭岸壁"""
    tree, kind = shore_lines()
    d, i = tree.query(points)
    return np.where(wet(points), -d, d), kind[i]


def streams():
    """公司田溪上游兩段(濱海路北側,不通潮汐):格式同 dh.streams"""
    for item in json.load(open(SP + "/bc_osm.json", encoding="utf-8"))["water"]:
        if item["name"] == "公司田溪":
            points = np.array(item["line"], float)
            size = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
            s = np.linspace(0, size[-1], max(2, round(size[-1] / 4)))
            points = np.c_[np.interp(s, size, points[:, 0]), np.interp(s, size, points[:, 1])]
            keep = shore(points)[0] > 12
            if keep.sum() > 1:
                yield points[keep], 11.0, 3.2


# --- 地形 ---
_cache = {}


def base_land(flat):
    """10 公尺以上用等高線,低地用標高點、軌道與岸線內插;標高"""
    dem = json.load(open(SP + "/bc_dem.json", encoding="utf-8"))
    dx, dz, dh_ = np.array(dem["x"], float), np.array(dem["z"], float), np.array(dem["h"])
    rough = green.bilinear(dx[0], dz[0], dx[1] - dx[0], dh_, flat[:, 0], flat[:, 1])
    gx, gz = np.meshgrid(dx, dz)
    high = (dh_ >= 9.5) & (gx < 9700)
    table = np.array(LEVEL, float)
    s = np.arange(START, line.LENGTH, 15.0)
    s = s[(s < 1040) | (s > 1470)]
    rail = np.array([line.at(k)[0] for k in s])
    coast = np.vstack([dense(BEACH, 25), dense(WEST_BANK, 25), dense(EAST_BANK, 25), dense(SEAWALL, 25), dense(RIVER_BANK, 25)])
    spots = np.array(SPOTS, float)
    p = np.vstack([np.c_[gx[high], gz[high]][::3], rail, coast, spots[:, :2]])
    h = np.concatenate([dh_[high][::3], np.interp(s, table[:, 0], table[:, 1]) - 0.4, np.full(len(coast), 2.6), spots[:, 2]])
    low = LinearNDInterpolator(p, h)(flat)
    low = np.where(np.isnan(low), NearestNDInterpolator(p, h)(flat), low)
    return np.where(rough > 14, np.maximum(rough, low), low)


def heights():
    """坡面高度格、要畫的格點、離水邊的距離"""
    if "h" in _cache:
        return _cache["h"]
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    flat = np.c_[gx.ravel(), gz.ravel()]
    shape = lambda v: np.asarray(v).reshape(gx.shape)
    height = shape(base_land(flat)) - green.ground.ZERO
    # 接縫:東緣與綠山線的地形完全相同,往西 90 公尺漸漸換成自己的
    old, _ = green.heights()
    side = green.bilinear(green.GRID_X[0], green.GRID_Z[0], green.CELL, old, np.full(len(GRID_Z), GREEN_X), np.clip(GRID_Z, green.GRID_Z[0], green.GRID_Z[-1]))
    old = shape(green.bilinear(green.GRID_X[0], green.GRID_Z[0], green.CELL, old, np.minimum(flat[:, 0], green.GRID_X[-1]), flat[:, 1]))
    height = old + (height - old) * ease(gx, GREEN_X, GREEN_X + 120)
    # 濱海路與沙崙路:車道範圍整平到路面下
    s = np.arange(START - 40, line.LENGTH + 10, 3.0)
    clipped = np.minimum(s, line.LENGTH)
    middle = np.array([(line.off(k, a) + line.off(k, b)) / 2 for k, (a, b) in zip(clipped, map(sides, clipped))])
    half = np.array([(b - a) / 2 for a, b in map(sides, clipped)])
    d, i = cKDTree(middle).query(flat)
    grade = np.array([float(line.road(k)) for k in clipped])
    ramp = np.interp(s, (1000, 1020, 1130, 1150, 1390, 1445), (0, 0, 0, 1, 1, 0))         # 河岸到引道橋一帶,地面不跟著橋面
    ground = np.interp(s, (1020, 1155, 1290, 1445), (6.6, 4.6, 4.8, 5.4)) - green.ground.ZERO
    grade = np.where(ramp > 0, np.minimum(grade, ground), np.where((s > 1020) & (s < 1150), np.minimum(grade, ground), grade))
    weight = shape(1 - ease(d - half[i], 5, 34)) * ease(gx, GREEN_X, GREEN_X + 60)
    height = height * (1 - weight) + (shape(grade[i]) - 0.35) * weight
    for path, reach, depth in streams():
        away = shape(cKDTree(path).query(flat)[0])
        height = np.where((away < reach) & (gx > GREEN_X), height - depth * (1 - ease(away, reach * 0.55, reach)), height)
    # 留置軌:地面壓到軌道下
    away = shape(1 - ease(tail_distance(flat)[0], 9, 32))
    height = height + (np.minimum(height, line.yt(TAILS[0][1]) - 0.22) - height) * away
    # 漁人碼頭:港區整平
    flatten = ease(gx, 10190, 10260) * (1 - ease(gz, 13110, 13180))
    height = height * (1 - flatten) + QUAY * flatten
    # 岸:沙灘平緩、河岸與海堤較陡,往水下延伸,水線才會平順
    away, kind = map(shape, shore(flat))
    slope = np.choose(kind.astype(int), (0.05, 0.22, 0.34, 0))
    limit = SEA + np.where(kind == 3, np.maximum(away - 4, -2.2), 0) + np.where(kind == 3, 0, 1) * np.where(away > 0, away * slope, np.maximum(away * slope, -2.2))
    limit = np.where((kind == 0) & (away > 45), limit + (away - 45) * 0.12, limit)
    height = np.where(away > 60, height, np.minimum(height, limit))
    bar = shape(inside(BAR, flat))
    height = np.where(bar, SEA + 0.18, height)
    height[:, 0] = np.where((GRID_Z >= green.GRID_Z[0]) & (GRID_Z <= green.GRID_Z[-1]), side, height[:, 0])
    near = shape(line.OUT_TREE.query(flat)[0])
    show = ((near < 640) | (gx > 10100) & (gz < 13330)) & (away > -26)
    show |= (gx < GREEN_X + 60) & (shape(green.OUT_TREE.query(flat)[0]) < 600)
    _cache["h"] = height, show, away, kind
    return _cache["h"]


def sides(s):
    """路廊兩側的側移:有車道就到車道外緣,沒有就是軌道帶"""
    a, b = line.level_lanes(s)
    if 1010 < s < 1432 or s > 2335:
        return -4.0, line.gap(s) + 4.0
    wide = 6.0 if s < 1010 else 3.6
    return a - wide - 2, b + wide + 2


def terrain():
    height, show, away, kind = heights()
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    flat = np.c_[gx.ravel(), gz.ravel()]
    shape = lambda v: np.asarray(v).reshape(gx.shape)
    data = json.load(open(SP + "/bc_map.json", encoding="utf-8"))
    wood = np.array([[c == "1" for c in row] for row in data["wood"]["rows"]])
    sand = shape(inside(np.vstack([dense(BEACH), dense(DUNE)[::-1]]), flat)) | (away < np.where(kind == 0, 9, 2)) & (kind < 2) | shape(inside(BAR, flat))
    wood = np.pad(wood, ((0, 0), (0, gx.shape[1] - wood.shape[1])))     # bc_map.json 只到世界 X 10900
    wood &= ~sand & (away > 14)
    spots = np.array([p for house in data["houses"] for p in house])
    d, i = line.OUT_TREE.query(flat)
    close = shape(cKDTree(spots).query(flat)[0]) < 20
    town = close & ~wood & ~sand & (shape(line.OUT[i, 0]) > 1460)
    rows = ["#淡海輕軌藍海線沿線坡面與沙灘(世界座標子場景),由 tools/scene_gen/bc.py 產生"]
    layers = (("樹林", wood, -0.3, "樹冠", 32), ("草地", ~wood & ~town & ~sand, -0.12, "草地", 16), ("街區", town, 0, "市區地面", 16), ("沙灘", sand, 0.03, "沙灘", 24))
    for name, mask, up, texture, size in layers:
        mask = show & green.grow(mask)
        js, xs = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
        part = np.s_[js[0]:js[-1] + 1, xs[0]:xs[-1] + 1]
        path = "地形_藍海線_%s.txt" % name
        green.write(path, ["#藍海線沿線坡面高度(公尺),由 tools/scene_gen/bc.py 產生;高程來源:國土測繪中心等高線與標高點,岸線依正射影像", "%g" % green.CELL]
                    + [" ".join("%.2f" % v if q else "-" for v, q in zip(*row)) for row in zip(height[part], mask[part])])
        rows.append("terrain %s %g %g %g 沿線/%s.png %d" % (path, GRID_X[xs[0]], up, GRID_Z[js[0]], texture, size))
    green.write("地形_藍海線.txt", rows)


# --- 出海口與海面 ---
def sea_textures():
    noise = np.random.default_rng(8)
    save = lambda image, name: green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/%s.png" % name)
    n = 256
    f = np.hypot(np.fft.fftfreq(n)[None, :], np.fft.fftfreq(n)[:, None])

    def field(size, stretch=1.0):
        g = np.hypot(np.fft.fftfreq(n)[None, :] * stretch, np.fft.fftfreq(n)[:, None])
        a = np.fft.ifft2(np.fft.fft2(noise.normal(size=(n, n))) * np.exp(-(g / size) ** 2)).real
        return a / a.std()
    grain = field(0.03)[..., None] * 5 + field(0.12)[..., None] * 3 + noise.normal(0, 4, (n, n, 1))
    save(np.array((196, 172, 134.0)) + grain, "沙灘")
    wave = field(0.05, 0.45)[..., None]                          # 波紋沿 u 方向拉長
    fine = field(0.16, 0.5)[..., None]
    save(np.array((84, 128, 146.0)) + wave * 6 + fine * 5 + np.clip(wave + fine - 2.1, 0, 2) * 46, "海面")
    save(np.array((104, 126, 122.0)) + wave * 4 + fine * 4, "河口水面")
    # 浪花:沿 u 重複的白色碎浪,一張長 24 公尺、寬 7 公尺
    u = np.arange(n) / n * 2 * np.pi
    image = np.zeros((128, n, 4))
    v = np.arange(128)[:, None]
    front = 46 + 9 * np.sin(u + 1) + 6 * np.sin(3 * u + 2) + 4 * np.sin(7 * u)
    back = 22 + 10 * np.sin(2 * u + 0.6) + 8 * np.sin(5 * u + 1.4)
    foam = (np.abs(v - front) < 5 + 3 * np.sin(4 * u)) | (v > front) & (v < front + back) & (field(0.10)[:128] > 0.35)
    image[..., :3] = np.array((236, 242, 242)) + noise.normal(0, 5, (128, n, 1))
    image[..., 3] = foam * 255
    save(image, "浪花")


def ocean():
    sea_textures()
    rng = np.random.default_rng(5)
    rows = ["#公司田溪出海口與沙崙海面(世界座標子場景),由 tools/scene_gen/bc.py 產生;岸線依 2024 年正射影像,水面高度為平均海平面", "#海面"]
    ring = water_ring()
    size, surface, river = 80.0, [], []
    for x in np.arange(8900, 11500, size):
        for z in np.arange(11940, 14900, size):
            q = np.array([(x + a * size, z + b * size) for a in np.linspace(0, 1, 9) for b in np.linspace(0, 1, 9)])
            if not wet(q).any() or line.OUT_TREE.query((x + size / 2, z + size / 2))[0] > (1450 if x > 10100 and z < 13350 else 960):
                continue
            up = x + size / 2 < 9990 and z > 12900                             # 河道裡水色較濁
            (river if up else surface).append("building %.0f %.2f %.0f 0 0 0 %g %g 0.4 沿線/%s.png 0 0 0 2 %.2f %.2f" % (
                x + size / 2, SEA - 0.4 - (0.0 if up else 0.02), z + size / 2, size, size, "河口水面" if up else "海面", 4 * size / 40, 3 * size / 40))
    rows += surface + ["#公司田溪(林子溪)河口"] + river + ["#碎浪"]
    path = dense(BEACH[:17], 6.0)
    ahead = np.gradient(path, axis=0)
    out = np.c_[ahead[:, 1], -ahead[:, 0]] / np.hypot(*ahead.T)[:, None]
    if inside(ring, path[len(path) // 2][None] + out[len(path) // 2] * 20)[0] == False:
        out = -out
    for reach, wide, gap_ in ((2.0, 5.0, 0.0), (17.0, 7.0, 0.25), (36.0, 8.0, 0.45), (62.0, 8.0, 0.62)):
        shift = path + out * reach
        run = 0.0
        for a, b, i in zip(shift[:-1:2], shift[2::2], range(len(shift))):
            length = math.hypot(*(b - a))
            if math.sin(i * 0.37 + reach) * 0.5 + 0.5 < gap_ or line.OUT_TREE.query((a + b) / 2)[0] > 800:
                continue
            # 貼圖 u 沿岸、v 朝外海:寬是沿岸方向,深是離岸方向
            d = (b - a) / length
            normal = out[min(2 * i, len(out) - 1)]
            m = (a + b) / 2
            ry = math.degrees(math.atan2(*normal))
            rows.append("building %.2f %.2f %.2f 0 %.2f 0 %.2f %.1f 0.02 沿線/浪花.png %.3f 0 0 2 %.3f 3" % (
                m[0], SEA + 0.05 + 0.02 * (i % 2), m[1], ry, length + 0.6, wide, (run / 24) % 1, 4 * length / 24))
            run += length
    # 海堤的消波塊與河岸拋石
    rows.append("#消波塊與拋石")
    for points, step, big in ((dense(SEAWALL, 3.4), 1, 2.1), (dense(EAST_BANK[9:], 4.6), 1, 1.0), (dense(RIVER_BANK, 4.6), 1, 1.2)):
        for p in points:
            if line.OUT_TREE.query(p)[0] > 620:
                continue
            for k in range(2 if big > 2 else 1):
                q = p + rng.uniform(-1.6, 1.6, 2) * big / 2
                w = big * rng.uniform(0.7, 1.15)
                rows.append("building %.2f %.2f %.2f %.0f %.0f %.0f %.2f %.2f %.2f 沿線/混凝土長面.jpg %.2f %.2f 0 2 1 1" % (
                    q[0], SEA - 0.4, q[1], rng.uniform(-25, 25), rng.uniform(0, 180), rng.uniform(-25, 25), w, w * rng.uniform(0.7, 1.2), w * 0.9, *rng.random(2)))
    green.write("沙崙出海口.txt", rows)


# --- 道床、引道橋、電車線 ---
def wall_or_deck(rows, a, b, height):
    """引道:橋面、兩側混凝土護欄與內側的扶手;拱橋段由 bc_bridge.py 產生"""
    bar, gap, yt, off = line.bar, line.gap, line.yt, line.off
    ga, gb = gap(a), gap(b)
    u = lambda side, more: tuple((g if side > 0 else 0) + side * more for g in (ga, gb))
    wide = max(ga, gb) + 6.4
    bar(rows, a, b, ga / 2, gb / 2, wide, -0.75, 0.75)
    middle = (a + b) / 2
    if not VIADUCT[0] <= middle < VIADUCT[1]:                    # 擋土牆段
        low = min(float(height(*off(s, gap(s) / 2 + k))) for s in (a, b) for k in (-6, 0, 6)) - 1.0
        for side in (-1, 1):
            foot, tall = u(side, 3.05), yt(middle) - 0.7 - low
            if tall > 0:
                bar(rows, a, b, *foot, 0.3, 0, tall, ground_y=low)
    else:
        bar(rows, a, b, ga / 2, gb / 2, wide * 0.6, -1.75, 1.0)
    parapet(rows, a, b, 3.05)


def parapet(rows, a, b, more):
    """護欄高 1.05 公尺,內側兩道扶手"""
    for side in (-1, 1):
        u = [(line.gap(s) if side > 0 else 0) + side * more for s in (a, b)]
        line.bar(rows, a, b, *u, 0.28, -0.75, 1.8, "沿線/藍海橋_護欄.png", "0 0 0 2 %.2f 3" % (4 * (b - a) / 4))
        v = [k - side * 0.62 for k in u]
        for y in (0.55, 0.95):
            line.bar(rows, a, b, *v, 0.05, y, 0.05, green.STEEL, green.PLAIN)
        line.bar(rows, a, a + 0.06, v[0], v[0], 0.06, 0, 1.0, green.STEEL, green.PLAIN)


def track():
    bar, gap, yt, off = line.bar, line.gap, line.yt, line.off
    height, _, _, _ = heights()
    ground = lambda x, z: green.bilinear(GRID_X[0], GRID_Z[0], 10.0, height, np.asarray(x), np.asarray(z))
    slab, bed, deck, wire = [], [], [], []
    image = np.full((96, 256, 3), (172, 170, 162.0)) + np.random.default_rng(6).normal(0, 4, (96, 256, 1))
    image[:9] -= 18                                              # 頂緣與分縫
    image[:, :3] -= 34
    green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/藍海橋_護欄.png")
    for a, b in line.pieces(START, line.LENGTH):
        middle = (a + b) / 2
        if DECK[0] <= middle < DECK[1]:
            if not ARCH[0] <= middle < ARCH[1]:
                wall_or_deck(deck, a, b, ground)
        else:
            for u, v in ((0, 0), (gap(a), gap(b))):
                bar(slab, a, b, u, v, 2.9, -0.7, 0.72)
        texture = line.level_bed(middle)
        if texture:
            texture = "沿線/輕軌道床.png" if any(p <= middle < q for p, q in SLAB) else texture
            for u, v in ((0, 0), (gap(a), gap(b))):
                bar(bed, a, b, u, v, 2.86, 0.03, 0.095, texture, "0 0 0 2 4 %.2f" % (3 * (b - a) / 2.8))
    for s in np.arange(VIADUCT[0] + 30, VIADUCT[1] - 8, 30.0):   # 引道橋橋墩
        low = float(ground(*off(s, gap(s) / 2))) - 1.5
        bar(deck, s - 0.8, s + 0.8, gap(s) / 2, gap(s) / 2, 4.6, 0, yt(s) - 1.75 - low, ground_y=low)
    for k in VIADUCT:                                            # 橋台
        low = float(ground(*off(k, gap(k) / 2))) - 1.5
        way = -1 if k == VIADUCT[0] else 1
        bar(deck, k + min(0, way) * 1.5, k + max(0, way) * 1.5, gap(k) / 2, gap(k) / 2, gap(k) + 6.0, 0, yt(k) - 0.8 - low, ground_y=low)
    # 電車線:兩軌中間的白色單柱與懸臂,依影片;站內與路口不立
    first = START + 6
    for s in np.arange(first, line.LENGTH - 4, 33.0):
        blocked = [(p - 1.5, q + 1.5) for p, q in JUNCTIONS] + [(q - 2.4, q + 2.4) for q, _ in CROSSWALKS] + [(p - 3, q + 3) for p, q in DETAILED.values()]
        hit = [pair for pair in blocked if pair[0] < s < pair[1]]
        if hit and hit[0][1] - hit[0][0] > 12:
            continue
        s = hit[0][1] + 0.3 if hit else s
        if CROSSOVER[0] < s < PORTAL:                            # 這一支改成跨越兩軌的門型
            line.rng.random(2)
            continue
        g = gap(s)
        p = off(s, g / 2)
        wire.append("cylinder %.2f %.2f %.2f 0 0 0 .15 7.6 %s 0 0 0 2 1 1" % (p[0], yt(s), p[1], green.WHITE))
        bar(wire, s - 0.3, s + 0.3, g / 2, g / 2, min(0.6, g - 3.3), 0, 0.5)
        for y, tilt in ((5.95, 0), (6.45, 14)):
            for side in (-1, 1):
                reach = abs(g) / 2 + 0.5
                bar(wire, s - 0.03, s + 0.03, g / 2 + side * reach / 2, g / 2 + side * reach / 2, reach, y, 0.06, green.STEEL, green.PLAIN, roll=side * tilt)
    a = 62.0
    while a < line.LENGTH - 8:
        k = np.abs(line.OUT[(line.OUT[:, 0] >= a) & (line.OUT[:, 0] <= a + 12), 4]).max()
        b = a + (12 if k < 1 / 150 else 5)
        for la, lb in ((0, 0), (gap(a), gap(b))):
            bar(wire, a, b, la, lb, 0.04, 5.7, 0.04, green.STEEL, green.PLAIN)
        a = b
    turnouts(slab, bed, wire)
    rows = ["#藍海線的道床、引道橋、擋土牆與電車線(世界座標子場景),由 tools/scene_gen/bc.py 產生", "#線形: © OpenStreetMap contributors (ODbL);橋面高度與橋墩位置為示意"]
    for title, part in (("軌道版", slab), ("道床", bed), ("引道與引道橋", deck), ("電車線", wire)):
        rows += ["#" + title] + part
    green.write("軌道結構_藍海線.txt", rows)


def turnouts(slab, bed, wire):
    """漁人碼頭站前的交叉軌與留置軌:接觸線、電桿、鋪面與止衝擋;鋼軌是 scene() 寫的 vbranch"""
    along, beam, steel = line.along, line.beam, (green.STEEL, green.PLAIN)
    for path in line.crossover()[2]:
        along(wire, path, 0, 0.04, 5.7, 0.04, *steel)
    g, wide = line.gap(PORTAL), line.gap(PORTAL) + 4.6
    for u in (-2.3, g + 2.3):
        p = line.off(PORTAL, u)
        wire.append("cylinder %.2f %.2f %.2f 0 0 0 .15 7.0 %s 0 0 0 2 1 1" % (p[0], line.yt(PORTAL), p[1], green.WHITE))
    line.bar(wire, PORTAL - 0.09, PORTAL + 0.09, g / 2, g / 2, wide, 6.7, 0.2, *steel)
    for u in (0, g):
        line.bar(wire, PORTAL - 0.02, PORTAL + 0.02, u, u, 0.04, 5.7, 1.0, *steel)
    paths = []
    for _way, _s, _text, path in tails():                        # 道床貼圖每 3 公尺左右一段,彎道才平順
        points = np.array(path)
        far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(points[:, [0, 2]], axis=0).T))])
        k = np.linspace(0, far[-1], round(far[-1] / 3) + 1)
        paths.append(np.column_stack([np.interp(k, far, points[:, i]) for i in range(3)]))
    for path in paths:
        along(wire, path[::4], 0, 0.04, 5.7, 0.04, *steel)
        along(slab, path, 0, 2.9, -0.7, 0.72, green.WALL, "0 0 0 2 2 1.2")
        along(bed, path[path[:, 2] < TAIL_GRASS + 4.5], 0, 2.86, 0.03, 0.095, "沿線/輕軌道床_草.png", "0 0 0 2 4 3.2")
    count = min(map(len, paths))                                 # 兩軌之間與兩旁:路口是黃色鋪面,過了路口鋪草
    middle = (paths[0][:count] + paths[1][:count]) / 2
    paved, grass = middle[middle[:, 2] > TAIL_GRASS - 1.5], middle[middle[:, 2] < TAIL_GRASS + 1.5]
    along(bed, paved, 0, 9.2, -0.3, 0.42, "沿線/黃色鋪面.png", "0 0 0 2 9.2 2.2")
    along(bed, grass, 0, 8.6, -0.5, 0.585, "沿線/草地.png", "0 0 0 2 2 3")
    for z in TAIL_WALKS:
        i = int(np.argmin(np.abs(middle[:, 2] - z)))
        d = middle[i + 1] - middle[i - 1]
        d = d[[0, 2]] / math.hypot(d[0], d[2])
        across, c = np.array((d[1], -d[0])), middle[i][[0, 2]]
        beam(bed, c - across * 5.2, c + across * 5.2, middle[i][1] - 0.1, middle[i][1] - 0.1, 3.0, 0.237, "沿線/穿越道_綠.png", "0 0 0 2 4 17.3")
    for i in (3, len(grass) - 3):                                # 兩軌中間的電桿
        x, y, z = grass[i]
        wire.append("cylinder %.2f %.2f %.2f 0 0 0 .15 7.6 %s 0 0 0 2 1 1" % (x, y, z, green.WHITE))
        d = grass[i + 1] - grass[i - 1]
        across = np.array((d[2], -d[0])) / math.hypot(d[0], d[2])
        for k in (5.95, 6.45):
            beam(wire, np.array((x, z)) - across * 2.6, np.array((x, z)) + across * 2.6, y + k, y + k, 0.06, 0.06, *steel)
    for path in paths:                                           # 止衝擋
        p, q = path[-2][[0, 2]], path[-1][[0, 2]]
        d, y = (q - p) / math.hypot(*(q - p)), path[-1][1]
        across = np.array((d[1], -d[0]))
        beam(bed, q - d * 0.85, q - d * 0.35, y + 0.75, y + 0.75, 2.6, 0.55, "沿線/黃黑緣石.png", "0 0 0 2 8 3")
        for k in (-0.85, 0.85):
            beam(bed, q - d * 0.8 + across * k, q + d * 1.0 + across * k, y + 0.1, y + 0.1, 0.25, 0.7, "沿線/月台警戒線.png", green.PLAIN)


IMPORTS = ["地形_藍海線", "沙崙出海口", "軌道結構_藍海線", "藍海橋", "淡江大橋", "漁人碼頭", "情人橋", "情人塔與福容飯店", "輕軌站_台北海洋大學", "輕軌站_沙崙", "輕軌站_淡水漁人碼頭", "街景_濱海沙崙至淡水漁人碼頭"]


def on_main(rows):
    s = line.OUT[line.OUT_TREE.query(rows[:, 1:3])[1], 0]
    return np.maximum.accumulate(s) if s[-1] > s[0] else np.minimum.accumulate(s)


def scene():
    """兩條路線寫在綠山線軌道之後;匯入行只補缺少的"""
    track = [BEGIN]
    middle, crossing = sum(DETAILED["V28"]) / 2, line.crossover()
    sky = "skydome 天空_%s_日落.jpg {:g} {:g}".format(*SUNSET)            # 藍海線是日落,綠山線是白天;兩線要另外選站,途中不會突然變色
    for title, way, first, change in (("濱海沙崙往淡水漁人碼頭", "out", "淡海", "藍海"), ("淡水漁人碼頭往濱海沙崙", "in", "藍海", "淡海")):
        marks = [(middle, sky % change)] + list(crossing[way == "in"]) + [(s, text) for side, s, text, _ in tails() if side == way]
        begin, rows = line.commands(line.D[way], on_main, 0.0, None, marks)
        track += ["#" + title, begin, sky % first] + rows
    track.append(END)
    text = open(green.MAIN, encoding="utf-8").read()
    if BEGIN in text:
        head, rest = text.split(BEGIN, 1)
        text = head + "\n".join(track) + rest.split(END, 1)[1]
    else:
        text = text.replace(green.END, green.END + "\n" + "\n".join(track), 1)
    missing = ["import %s.txt %s" % (name, green.ANCHOR) for name in IMPORTS if "import %s.txt" % name not in text]
    if missing:
        text = text.replace(green.BEGIN, "\n".join(["#藍海線"] + missing) + "\n" + green.BEGIN, 1)
    with open(green.MAIN, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(green.MAIN, "已寫入")


def main():
    grades = np.diff(line.HEIGHT) / np.diff(line.KNOTS) * 1000
    print("全長 %.1f 最大坡度 %.1f‰" % (line.LENGTH, np.abs(grades).max()))
    for ref, name, s in line.STATIONS:
        print(ref, name, "里程 %.0f" % s, "軌道高 %.2f" % line.yt(s), "兩軌相距 %.1f" % line.gap(s))
    terrain()
    ocean()
    track()
    scene()


line = setup()

if __name__ == "__main__":
    main()
