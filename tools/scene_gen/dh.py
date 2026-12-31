"""淡海輕軌綠山線(紅樹林到崁頂):獨立主場景 scene_淡海輕軌.txt 的軌道、橋、站台與地形。

線形在 dh.json(OSM,由 dh_fit.py 產生),標高在 dh_dem.json(國土測繪中心等高線,由 dh_dem.py 產生);場景高度 = 標高 - 6.5。
里程 690 以後的地面、橋高與平面段軌道依淡金路、濱海路、沙崙路的路面標高(ROAD),國泰橋從軌道上方跨過;其餘路段的橋高與橋墩位置是示意。
竿蓁林到崁頂十站由 dh_sta.py 產生,這一段的道路、房屋與樹由 dh_town.py 分三段(SECTIONS)產生;本程式改了,都要重跑。
紅樹林站周圍直接匯入淡水線的子場景檔,本程式不改它們,也不改 scene.txt;
輕軌紅樹林站本體取自 輕軌_紅樹林.txt(lrt.py 產生)的站台段,lrt.py 重跑後要再跑本程式。
scene_淡海輕軌.txt 只會改寫兩行標記之間的軌道,其餘可以手動修改。
"""
import contextlib
import functools
import io
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import fsolve, linprog
from scipy.spatial import cKDTree

SP = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [SP, "tools", "."]


def quiet():
    """匯入的舊程式會印訊息並重設 stdout 編碼,用完整的文字串流接住"""
    return contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8"))


with quiet():
    import ground
    import scene_cli
import terrain

ANCHOR = "25.0657556 121.5181223"
MAIN = "scene_淡海輕軌.txt"
BEGIN, END = "#<軌道:由 tools/scene_gen/dh.py 產生,以下到結束標記會被改寫>", "#<軌道結束>"
CLEAR, HIGH, TOP, MAX_GRADE = 7.6, 9.0, 7.6, 0.05   # 高架離地、淡金路段離路面、紅樹林站軌道高度、最大坡度
# 淡金路、濱海路路面:(往崁頂軌道里程, 標高),讀自電子地圖;22、33、44、50、60、72、63、54、48、42、40、30、27、23、20、32、34 是圖上的標高點或等高線,其餘內插或估計
ROAD = np.array([(690, 19.4), (735, 22), (800, 21), (880, 20), (960, 19.5), (1080, 20.5), (1215, 26), (1440, 33),
                 (1610, 43.5), (1733, 50), (1870, 50.5), (1960, 52.5), (2255, 60), (2330, 62.2), (2620, 70.5), (2670, 72),
                 (2740, 71.5), (2800, 69), (2917, 63), (3012, 58.5), (3075, 56), (3180, 54.5), (3306, 54), (3400, 52),
                 (3480, 50.5), (3640, 49), (3797, 48), (3910, 48), (4050, 45), (4160, 42.5), (4285, 40.5), (4430, 42),
                 (4497, 40), (4573, 37.5), (4640, 35), (4700, 32.5), (4785, 31.5), (4913, 31), (5119, 30),
                 (5210, 31.4), (5322, 33), (5400, 32.3), (5470, 31.8), (5570, 31), (5732, 30), (5836, 27), (5938, 23), (6010, 20.4),
                 (6150, 20.2), (6213, 20.4), (6340, 26), (6455, 30), (6550, 30.8), (6650, 31.6), (6745, 32), (6880, 33), (7013, 34),
                 (7130, 35.4), (7250, 36.8), (7347, 37.6)], float)
VALLEY = 2325.0, 2350.0, 2590.0, 2622.0          # 金龍橋:淡金路自己也是橋,地面不跟著路面墊高(起、全深、全深、訖)
# 里程 2200 以後兩側車道中心的側移:(里程, 東側往北, 西側往南),量自電子地圖;4455 到 4545 是淡金路、濱海路的分岔
LANES = np.array([
    (2200, -9.8, 9.2), (2250, -9.4, 9.9), (2280, -9.8, 9.5), (2310, -13.2, 5.7), (2340, -17.7, 0.3), (2370, -22.6, -5.2),
    (2400, -25, -9.3), (2430, -26.6, -12.7), (2490, -26.6, -13.4), (2610, -26.6, -13.2), (2640, -23.7, -10), (2670, -17.5, -2.5),
    (2700, -12.2, 5.5), (2730, -10, 8.9), (2760, -8.6, 10.2), (2850, -8.2, 10.4), (2910, -8.3, 10.2), (2970, -8.6, 9.6),
    (3000, -8, 9), (3030, -6.7, 9.1), (3060, -5.5, 9.4), (3090, -5.5, 10), (3120, -5.3, 12.2), (3150, -4.9, 13.6),
    (3180, -5.2, 12.8), (3210, -6, 11.2), (3270, -6.8, 11), (3300, -6, 9.8), (3360, -7, 8.7), (3390, -7.4, 8.9), (3450, -8, 10.2),
    (3540, -8.5, 10.7), (3660, -8.3, 10.6), (3750, -7.9, 11.2), (3810, -7.8, 12), (3870, -6.2, 13), (3930, -6.6, 12.4),
    (3990, -6.9, 11.7), (4050, -7.3, 11.2), (4110, -8.1, 11.5), (4200, -8.7, 10.6), (4260, -8.5, 12), (4350, -6.7, 13), (4440, -5.3, 13.2),
    (4470, -9.3, 7.5), (4545, -18.2, 10.9), (4620, -18.3, 12), (4680, -17.8, 12.6), (4710, -13.2, 12.4), (4740, -9, 12.4),
    (4770, -5.6, 13.3), (4800, -4.8, 14.9), (4830, -4.7, 16.6), (4890, -4.7, 15.8), (4920, -4.9, 14.2), (4950, -5.6, 13.1),
    (5010, -6.6, 12.2), (5130, -6.2, 12), (5220, -5.5, 11.6), (5310, -5.7, 12.9), (5370, -6.1, 14.7), (5430, -6.6, 15.6), (5490, -6.9, 15.1),
    (5550, -6.5, 14.5), (5700, -6.8, 14.4), (5790, -6.4, 14.1), (5970, -6.9, 13.9), (6060, -7.4, 15), (6150, -11.2, 15.9), (6210, -10.7, 18),
    (6300, -10, 18), (6390, -10, 17), (6450, -10, 16.7), (6510, -10.6, 17.5), (6600, -10.8, 17.2), (6690, -10.1, 18), (6780, -9.9, 18.1),
    (6900, -9.9, 17.7), (7020, -11.2, 16.2), (7110, -10.1, 15.9), (7200, -10.4, 16), (7347, -10.4, 15.7)], float)
CULVERT = 4435.0, 4549.0                         # 商工橋路口:公司田溪從路面下的暗渠通過
LEVEL_WIDTH, SURFACE = 8.0, 0.13                 # 平面段單側車道寬、路面高出軌道基準(引擎的軌頂是 0.15)
LEVEL_JUNCTIONS = ((5108, 5129), (5371, 5405), (5721.6, 5737.6), (6070, 6146), (6470.2, 6500.6), (6723, 6757), (6983.8, 7017.5))   # 平交路口,黃色鋪面的範圍(2024 年航照)
CROSSWALKS = ((5111.8, 1), (5124.9, 1), (5375, 1), (5415.4, 0), (5724.5, 1), (6460.7, 1), (6502.6, 1), (6711, 0), (6764, 1), (6971.4, 1), (7024.5, 1))   # 行人穿越道中心里程;0 是中間不連續
SOIL, SLAB = ((5800, 6019), (6760, 7160)), ((7160, 7347),)   # 平面段軌道旁是紅土、整片混凝土的範圍,其餘鋪草(前方展望影片)
EQUIPMENT = 5936.0, 6012.0                       # 濱海沙崙站前兩軌之間的機房與箱體(航照)
# 高架段的弧形隔音牆:(起, 訖, 在哪幾側),1 是左(西)側;里程由前方展望影片的時間推算,誤差約 20 公尺
NOISE_WALLS = ((3425, 3745, (1,)), (3960, 4230, (1,)), (4810, 4950, (-1, 1)))
ROAD_WIDTH = 9.0                                 # 單側車道寬
SHARED_END = 2200.0                              # 這個里程以前的橋、地形、街景與淡水線主場景共用
# dh_map.py、dh_town.py 分段處理:淡金路起訖里程、輸出檔、資料檔
SECTIONS = {1: dict(first=722.0, last=SHARED_END, out="街景_竿蓁林至淡金鄧公.txt", osm="dh_osm.json", map="dh_map.json"),
            2: dict(first=SHARED_END, last=5110.0, out="街景_淡金鄧公至淡水行政中心.txt", osm="dh_osm_2.json", map="dh_map_2.json"),
            3: dict(first=5110.0, last=7346.5, out="街景_淡水行政中心至崁頂.txt", osm="dh_osm_3.json", map="dh_map_3.json")}
GUOTAI, GUOTAI_CLEAR = 1763.0, 6.8               # 國泰橋(鄧公路)跨越處的里程、該處軌道高出淡金路多少
GUOTAI_DECK = 58.2                               # 國泰橋橋面的場景高度(標高約 64.7,兩端路面在 62 上下)
DETAILED = {"V02": (857.0, 904.0), "V03": (1780.0, 1841.0), "V04": (2777.0, 2839.0), "V05": (3354.0, 3417.0),
            "V06": (3860.0, 3923.0), "V07": (4698.0, 4743.0), "V08": (5429.0, 5466.0),
            "V09": (6019.0, 6057.0), "V10": (6665.0, 6702.0), "V11": (7289.0, 7326.0)}   # 由 dh_sta.py 製作的車站:月台起訖里程(OSM)
PASSAGES = 2831.0, 3405.0, 3912.0, 4697.5       # V04 到 V07 橫向連通道的里程(航照)
DEPOT_CROSSING = 8393.6, 14990.9, 10.0            # 機廠前新市六路口的黃色鋪面(dh_dep.py 畫):中心、這個半徑內不畫柏油
DEPOT_MARGIN = 6.0, 42.0                         # 淡海機廠平台:範圍外幾公尺內整平、多遠回到原地勢
METRO_CLEAR = 17.0                               # 捷運軌道兩側壓低坡面的寬度;要大於格距的對角線加半個路基寬
SEAM = 690.0                                     # 這個里程以後,軌道兩旁改用自己的地形
FLOOR, GROUND_END = 4850.0, 5119.0               # 開始下坡、落到平面的里程(後者依 OSM)
BLUE_X = 8880.0                                  # 濱海沙崙以西這條南北向的線以外是藍海線的範圍,地形與街景由 bc.py、bc_town.py 產生
SKIES = (("V01", "淡水河"), ("V03", "淡江大學"), ("V06", "行政中心"), ("V08", "淡海"))   # 天空圖與開始使用的車站,在月台中央切換;各以當地為觀景點(sky.py),觀音山只有四到七公里遠,一張圖用太長方位會偏
BUFFER = 24.0                                    # 紅樹林站止衝擋的里程,軌道從這裡開始
CROSSOVER = 86.5, 143.5, 50.0                  # 紅樹林站外的交叉軌:兩端里程(正射影像)、道岔半徑
CROSSOVER_POLES = 115.0, 144.0                   # 這一帶的電桿(正射影像);第一支在交叉點,改立在兩側
EDGE = 1.72                                      # 站台邊緣離軌道中心
KNOT = 25.0                                      # 坡度變化點的間距
WALL, WHITE, STEEL = "沿線/混凝土長面.jpg", "沿線/輕軌白.png", "沿線/鋼軌灰.png"
PLAIN = "0 0 0 2 4 3"
BRIGHT = "沿線/鋼軌亮.png"
STEP = "沿線/混凝土長面.jpg"
D = json.load(open(SP + "/dh.json", encoding="utf-8"))
rng = np.random.default_rng(11)


def write(name, lines):
    with open(name, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(name, len(lines), "行")


# --- 平面線形 ---
def trace(route, step=1.0):
    """每 step 公尺一點:[里程, x, z, 航向, 曲率]"""
    x, z, h = route["start"]
    rows, s = [], 0.0
    for length, k in route["seg"]:
        n = max(1, round(length / step))
        d = length / n
        for _ in range(n):
            rows.append((s, x, z, h, k))
            x += math.cos(h + k * d / 2) * d
            z += math.sin(h + k * d / 2) * d
            h += k * d
            s += d
    rows.append((s, x, z, h, 0.0))
    return np.array(rows)


OUT, IN = trace(D["out"]), trace(D["in"])
LENGTH = OUT[-1, 0]
OUT_TREE, IN_TREE = cKDTree(OUT[:, 1:3]), cKDTree(IN[:, 1:3])


def at(s):
    p = np.array([np.interp(s, OUT[:, 0], OUT[:, i]) for i in (1, 2, 3)])
    return p[:2], p[2]


def off(s, left):
    """往崁頂軌道中心線里程 s、左側 left 公尺處"""
    p, h = at(s)
    return p + np.array((math.sin(h), -math.cos(h))) * left


def gap(s):
    """對向軌道在里程 s 的側移(正=左側)"""
    p, h = at(s)
    q = IN[IN_TREE.query(p)[1], 1:3] - p
    return float(q @ np.array((math.sin(h), -math.cos(h))))


# --- 地勢 ---
_dem = json.load(open(SP + "/dh_dem.json", encoding="utf-8"))
_dx, _dz, _dh = np.array(_dem["x"], float), np.array(_dem["z"], float), np.array(_dem["h"])


def bilinear(x0, z0, cell, grid, x, z):
    i = np.clip((x - x0) / cell, 0, grid.shape[1] - 1.001)
    j = np.clip((z - z0) / cell, 0, grid.shape[0] - 1.001)
    a, b = i.astype(int), j.astype(int)
    u, v = i - a, j - b
    return ((grid[b, a] * (1 - u) + grid[b, a + 1] * u) * (1 - v)
            + (grid[b + 1, a] * (1 - u) + grid[b + 1, a + 1] * u) * v)


def contour(x, z):
    return np.maximum(bilinear(_dx[0], _dz[0], _dx[1] - _dx[0], _dh, x, z) - ground.ZERO, 0)


def road(s):
    """淡金路、濱海路、沙崙路路面的場景高度;平面段跟著軌道"""
    table = np.interp(s, ROAD[:, 0], ROAD[:, 1]) - ground.ZERO
    if KNOTS is None:
        return table
    level = ground._ease(np.asarray(s, float), GROUND_END - 36, GROUND_END - 13)
    return table * (1 - level) + (np.interp(s, KNOTS, HEIGHT) + SURFACE) * level


def level_lanes(s):
    """平面段兩側車道中心的側移,讓開軌道與車站的拱架"""
    east, west = (float(np.interp(s, LANES[:, 0], LANES[:, i])) for i in (1, 2))
    room = LEVEL_WIDTH / 2 + 2.9
    return min(east, -room), max(west, gap(s) + room)


KNOTS = None                                     # 縱斷面算出來以後才有


def valley(s):
    """1 = 金龍橋下的溪谷,0 = 路面貼著地面"""
    a, b, c, d = VALLEY
    return ground._ease(np.asarray(s, float), a, b) * (1 - ground._ease(np.asarray(s, float), c, d))


SHARED = []                                      # 淡水線既有的坡面:(x0, z0, 格距, 高度)
for _line in open("地形_紅樹林.txt", encoding="utf-8"):
    if _line.startswith("terrain"):
        _t = _line.split()
        _cell, _grid = terrain.load_grid(_t[1])
        SHARED.append((float(_t[2]), float(_t[4]), _cell, _grid + float(_t[3])))


def own(x, z):
    """軌道兩旁不用既有坡面、改用自己地形的範圍"""
    d, i = OUT_TREE.query(np.c_[np.ravel(x), np.ravel(z)])
    return ((OUT[i, 0] > SEAM) & (d < 150)).reshape(np.shape(x))


def shared(x, z):
    """既有坡面高度,沒有或不採用的地方是 NaN"""
    result = np.full(np.shape(x), np.nan)
    for x0, z0, cell, grid in SHARED:
        inside = (x >= x0) & (z >= z0) & (x <= x0 + cell * (grid.shape[1] - 1)) & (z <= z0 + cell * (grid.shape[0] - 1))
        value = np.where(inside, bilinear(x0, z0, cell, grid, x, z), np.nan)
        result = np.where(np.isnan(value), result, value)
    return np.where(own(x, z), np.nan, result)


# --- 車站里程 ---
STATIONS = [(ref, name, float(OUT[OUT_TREE.query((x, z))[1], 0])) for ref, name, x, z in D["stations"]]
STATIONS = [(ref, name, sum(DETAILED[ref]) / 2 if ref in DETAILED else s) for ref, name, s in STATIONS]


# --- 縱斷面:線性規劃,貼近地勢又不超過坡度限制 ---
def profile():
    knots = np.append(np.arange(0, LENGTH - KNOT / 2, KNOT), LENGTH)
    n, step = len(knots), np.diff(knots)
    fine = np.arange(0, LENGTH, 5.0)
    p = np.array([at(s)[0] for s in fine])
    old = shared(p[:, 0], p[:, 1])
    land = np.where(np.isnan(old), contour(p[:, 0], p[:, 1]), np.maximum(old, 0))
    land = np.where((fine >= SEAM) & (fine <= ROAD[-1, 0]), road(fine), land)
    need = np.array([land[np.abs(fine - s) <= KNOT].max() for s in knots])
    mean = np.array([land[np.abs(fine - s) <= KNOT].mean() for s in knots])
    # 變數:高度 y、與目標的差 d、坡度變化量 c
    # 這段路約 6% 的上坡,比軌道陡:離路面高度往國泰橋漸減,過了淡金鄧公站再恢復
    need = np.where((knots >= SEAM) & (knots <= ROAD[-1, 0]), road(knots), need)
    clear = np.interp(knots, (400, 850, 1350, 1600, DETAILED["V03"][1] + 10, 2000, 2400),
                      (CLEAR, HIGH, HIGH, GUOTAI_CLEAR, GUOTAI_CLEAR, HIGH, CLEAR))
    target = np.where(knots < FLOOR, need + clear, mean)
    cost = np.r_[np.zeros(n), np.where(knots > GROUND_END, 3.0, 1.0), np.full(n - 2, 60.0)]
    rows, limit = [], []

    def add(pairs, bound):
        row = np.zeros(3 * n - 2)
        for i, v in pairs:
            row[i] += v
        rows.append(row)
        limit.append(bound)

    for i in range(n):
        add([(i, 1), (n + i, -1)], target[i])
        add([(i, -1), (n + i, -1)], -target[i])
        if knots[i] < FLOOR and knots[i] > 110:
            add([(i, -1)], -target[i])
            if abs(knots[i] - GUOTAI) < KNOT:
                add([(i, 1)], road(GUOTAI) + GUOTAI_CLEAR + 0.6)
        elif knots[i] >= FLOOR:
            add([(i, -1)], -(mean[i] - 1.5))
    for i in range(n - 1):
        near = any(knots[i + 1] > s - 24 and knots[i] < s + 24 for _r, _n, s in STATIONS) or knots[i] < 100
        near = near or any(knots[i + 1] > a and knots[i] < b for a, b in DETAILED.values())
        near = near or knots[i + 1] > 6060 and knots[i] < 6150   # 濱海沙崙站旁的大路口整個是平的
        g = 0.0 if near else MAX_GRADE
        add([(i + 1, 1), (i, -1)], g * step[i])
        add([(i + 1, -1), (i, 1)], g * step[i])
    for i in range(1, n - 1):
        bend = [(i + 1, 1 / step[i]), (i, -1 / step[i] - 1 / step[i - 1]), (i - 1, 1 / step[i - 1])]
        for sign in (1, -1):
            add([(j, sign * v) for j, v in bend] + [(2 * n + i - 1, -1)], 0)
    bounds = [(TOP, TOP) if s < 100 else (0, None) for s in knots] + [(0, None)] * n + [(0, 0.02)] * (n - 2)
    found = linprog(cost, A_ub=np.array(rows), b_ub=limit, bounds=bounds, method="highs")
    if not found.success:
        sys.exit("縱斷面無解: " + found.message)
    return knots, found.x[:n], np.interp(knots, fine, land)


KNOTS, HEIGHT, LAND = profile()
HEIGHT[(KNOTS >= 100) & (KNOTS <= 150)] = TOP    # 交叉軌整組在同一個平面上,過了才開始上坡


def yt(s):
    return float(np.interp(s, KNOTS, HEIGHT))


def lift(s):
    """軌道離地高度"""
    return yt(s) - float(np.interp(s, KNOTS, LAND))


# --- 軌道指令 ---
def commands(route, chainage, first=0.0, last=None, marks=()):
    """只取 first 到 last(本方向里程)的一段;chainage(里程) -> 往崁頂軌道里程;marks 是(往崁頂里程, 插入的指令);在坡度變化處切段,彎道另切成偏差 2 公分以內的小段"""
    line = trace(route)
    size = line[-1, 0]
    main = chainage(line)
    cuts = [float(np.interp(k, main, line[:, 0])) if main[-1] > main[0] else
            float(np.interp(k, main[::-1], line[::-1, 0])) for k in KNOTS[1:-1]]
    last = size if last is None else last
    order = 1 if main[-1] > main[0] else -1
    marks = sorted((float(np.interp(k, main[::order], line[::order, 0])), text) for k, text in marks)
    exact = [where for where, _ in marks]                       # 岔軌掛在這些地方,離線形的分界再近也要切
    grades = []
    result, s = [], 0.0
    height = lambda v: yt(float(np.interp(v, line[:, 0], main)))
    for length, k in route["seg"]:
        low, high = max(s, first), min(s + length, last)
        s += length
        if high - low < 0.01:
            continue
        points = [low] + sorted([c for c in cuts if low + 1 < c < high - 1] + [c for c in exact if low + 0.02 < c < high - 0.02]) + [high]
        for a, b in zip(points, points[1:]):
            while marks and a > marks[0][0] - 0.01:
                result.append(marks.pop(0)[1])
            slope = (height(b) - height(a)) / (b - a) * 1000
            grades.append(slope)
            straight = abs(k) < 1 / 30000
            parts = 1 if straight or (b - a) * abs(k) > math.radians(3) and 1 / abs(k) < 500 else max(1, math.ceil((b - a) / math.sqrt(8 * 0.02 / abs(k))))
            tail = "" if abs(slope) < 0.005 else " %.4f" % slope
            if straight and abs(k) < 1e-9:
                result.append("straight %.3f%s" % (b - a, tail))
            else:
                result += ["curve %.3f %.6f%s" % (1 / abs(k), math.degrees(k * (b - a)) / parts, tail)] * parts
    x, z, h = (float(np.interp(first, line[:, 0], line[:, i])) for i in (1, 2, 3))
    print("長 %.1f" % (last - first), "指令", len(result), "最大坡度 %.1f‰" % max(map(abs, grades)))
    return "start %.4f %.4f %.4f %.6f" % (x, height(first), z, math.degrees(h)), result


def crossover():
    """
    紅樹林站外的剪式交叉軌:四組道岔各是一段圓弧接直線,兩兩在中點相接。
    回傳 (往崁頂軌道的插入指令, 往紅樹林軌道的插入指令, 兩條橫渡線的折線 [(x, y, z), ...])
    """
    first, last, radius = CROSSOVER
    middle = yt((first + last) / 2)
    found, paths = {0: [], 1: []}, []

    def arc(p, h, turn, v):
        """由 p 沿航向 h 走弧長 v,turn 為 1 時航向增加"""
        k = turn / radius
        return p + np.array(((math.sin(h + k * v) - math.sin(h)) / k, -(math.cos(h + k * v) - math.cos(h)) / k)), h + k * v

    def spot(way, s):
        """軌道 way(0 往崁頂、1 往紅樹林)在里程 s 的位置與朝里程增加方向的航向"""
        p, h = at(s)
        if way == 0:
            return p, h
        own = np.interp(s, on_main(IN)[::-1], IN[::-1, 0])      # 與 commands() 相同的里程換算,才會接在切開的地方
        x, z, h = (float(np.interp(own, IN[:, 0], IN[:, i])) for i in (1, 2, 3))
        return np.array((x, z)), h + math.pi

    for way in (0, 1):                                          # way 是起點所在的軌道,終點在另一條
        (p, hp), (q, hq) = spot(way, first), spot(1 - way, last)
        hq += math.pi                                           # 由終點往回走
        side = 1 if math.cos(hp) * (q - p)[1] - math.sin(hp) * (q - p)[0] > 0 else -1

        def miss(v):
            (a, ha), (b, hb) = arc(p, hp, side, v[0]), arc(q, hq, side, v[1])
            d = b - a
            return [math.cos(ha) * d[1] - math.sin(ha) * d[0], math.sin(ha - hb)]

        va, vb = fsolve(miss, (radius * 0.2, radius * 0.2))
        (a, ha), (b, _hb) = arc(p, hp, side, va), arc(q, hq, side, vb)
        tail = math.hypot(*(b - a)) / 2
        path = []
        for track, s, v, start, h in ((way, first, va, p, hp), (1 - way, last, vb, q, hq)):
            slope = (middle - yt(s)) / (v + tail)
            forward = (track == 0) == (s == first)              # 分岔方向與這條軌道的行駛方向相同
            found[track].append((s, "vbranch curve %.3f %.4f %.4f %s %.3f" % (
                radius, side * math.degrees(v / radius), slope * 1000, "forward" if forward else "backward", tail)))
            part = [(*arc(start, h, side, w)[0], yt(s) + slope * w) for w in np.linspace(0, v, 6)]
            part.append((*(a + b) / 2, middle))
            path += part if start is p else part[-2::-1]
        paths.append([(x, y, z) for x, z, y in path])
        print("交叉軌 弧長 %.1f %.1f 轉角 %.1f 直線 %.1f" % (va, vb, math.degrees(va / radius), tail * 2))
    return found[0], found[1], paths


def along(rows, path, left, width, y, high, texture, uv=PLAIN):
    """沿折線 path 的長方塊,偏左 left 公尺;y 是底面相對軌道的高度"""
    points = np.array(path)
    d = np.gradient(points[:, [0, 2]], axis=0)
    d /= np.hypot(*d.T)[:, None]
    line = points[:, [0, 2]] + np.column_stack([d[:, 1], -d[:, 0]]) * left
    for p, q, ya, yb in zip(line, line[1:], points[:, 1], points[1:, 1]):
        beam(rows, p, q, ya + y, yb + y, width, high, texture, uv)


def on_main(line):
    s = OUT[OUT_TREE.query(line[:, 1:3])[1], 0]
    return np.maximum.accumulate(s) if s[-1] > s[0] else np.minimum.accumulate(s)


# --- 橋、路基、桿線 ---
def beam(rows, p, q, ya, yb, width, high, texture=WALL, uv=None, roll=0.0):
    """由 p 到 q 的長方塊,ya、yb 是兩端底面高度;roll 為正時行進方向左側較低"""
    d = q - p
    size = math.hypot(*d)
    m = (p + q) / 2
    uv = uv or "%.1f %.1f 0 2 %.2f %.2f" % (*rng.random(2), max(width, high) / 6, size / 8)
    rows.append("building %.2f %.2f %.2f %.2f %.2f %.4g %.2f %.2f %.2f %s %s" % (
        m[0], (ya + yb) / 2, m[1], math.degrees(math.atan2(yb - ya, size)), math.degrees(math.atan2(d[0], d[1])), roll,
        width, math.hypot(size, yb - ya) + 0.12, high, texture, uv))


def bar(rows, a, b, la, lb, width, y, high, texture=WALL, uv=None, ground_y=None, roll=0.0):
    """沿軌道里程 a 到 b 的長方塊;y 是底面相對軌道的高度,給 ground_y 時改用絕對高度"""
    ya, yb = (yt(a) + y, yt(b) + y) if ground_y is None else (ground_y, ground_y)
    beam(rows, off(a, la), off(b, lb), ya, yb, width, high, texture, uv, roll)


LEVEL_BREAKS = sorted({float(k) for pair in LEVEL_JUNCTIONS for k in pair} | {q + u for q, _ in CROSSWALKS for u in (-1.6, 1.6)}
                      | {float(k) for pair in SOIL + SLAB + tuple(DETAILED[r] for r in ("V08", "V09", "V10", "V11")) for k in pair})


def level_bed(s):
    """平面段里程 s 的道床貼圖;平交路口與行人穿越道上是鋪面,回傳 None"""
    if any(a < s < b for a, b in LEVEL_JUNCTIONS) or any(abs(s - q) < 1.6 for q, _ in CROSSWALKS):
        return None
    if s < GROUND_END + 6 or any(a < s < b for a, b in SLAB + tuple(DETAILED.values())):
        return "沿線/輕軌道床.png"
    return "沿線/輕軌道床_土.png" if any(a < s < b for a, b in SOIL) else "沿線/輕軌道床_草.png"


def walled(s):
    """有隔音牆的路段,橋面兩旁留有較寬的走道"""
    return any(a - 2 < s < b + 2 for a, b, _ in NOISE_WALLS)


def noise_wall(rows, a, b, ua, ub, side):
    """護欄上的弧形隔音牆:每 2 公尺一支往內彎的白色肋條,中間是透明板;ua、ub 是護欄在 a、b 的側移"""
    inward, y = 0.0, 0.93
    for tilt, high in ((4, 1.1), (17, 1.0), (33, 0.95)):
        lean = math.radians(tilt)
        bar(rows, a, b, ua - side * inward, ub - side * inward, 0.03, y, high, "沿線/隔音板.png", "0 0 0 2 %.2f 3" % (2 * (b - a)), roll=-side * tilt)
        for s in np.arange(math.ceil(a / 2) * 2, b - 0.01, 2.0):
            u = float(np.interp(s, (a, b), (ua, ub))) - side * inward
            bar(rows, s - 0.0, s + 0.02, u, u, 0.2, y, high + 0.04, WHITE, PLAIN, roll=-side * tilt)
        inward += high * math.sin(lean)
        y += high * math.cos(lean)


def pieces(a, b):
    while a < b - 0.5:
        k = np.abs(OUT[(OUT[:, 0] >= a) & (OUT[:, 0] <= a + 10), 4]).max(initial=1e-6)
        e = min(b, a + min(10.0, math.sqrt(8 * 0.08 / k)))
        knot = (math.floor(a / KNOT + 1e-6) + 1) * KNOT         # 在變坡點斷開,才會貼著軌道
        if a + 0.5 < knot < e:
            e = knot
        e = min([e] + [k for k in LEVEL_BREAKS if a + 0.05 < k < e])
        yield a, e
        a = e


def station_part():
    """輕軌_紅樹林.txt 裡站台段(橋的前 99 公尺)的物件,以及其橋面終點里程"""
    keep, stop = [], 0.0
    for line in open("輕軌_紅樹林.txt", encoding="utf-8"):
        t = line.split()
        if not t or t[0] not in ("building", "cylinder"):
            continue
        d, i = OUT_TREE.query((float(t[1]), float(t[3])))
        s = OUT[i, 0]
        if s > 97:
            continue
        if t[0] == "building" and abs(float(t[8]) - 54.08) < 0.1 and float(t[7]) > 2 and float(t[9]) < 1:
            t[7] = "%.2f" % (float(t[7]) - 0.95)                # 站台邊緣退到車輛淨空外
        keep.append(" ".join(t))
        if t[0] == "building" and t[9] == "0.50" and float(t[7]) > 5:
            stop = max(stop, s + float(t[8]) / 2)
    return keep, stop


def pier_posts(s):
    """橋墩柱的側移:平常一根在兩軌中間,有車道從下方穿過時改成車道兩旁各一根"""
    middle = gap(s) / 2
    if not SHARED_END < s < 5110:
        return [middle]
    lanes = [np.interp(s, LANES[:, 0], LANES[:, i]) for i in (1, 2)]
    if 4455 < s < 4545:                                         # 分岔路口:往南的車道斜穿過去
        lanes = []
    clear = lambda u, half: all(abs(u - k) > ROAD_WIDTH / 2 + half + 0.4 for k in lanes)
    if clear(middle, 1.1):
        return [middle]
    sides = [next(middle + g * u for u in np.arange(2, 40, 0.5) if clear(middle + g * u, 0.9)) for g in (-1, 1)]
    return sides


def structures(first):
    deck, support, wire, bed, wall = [], [], [], [], []
    last = None                                                 # 前一段的橋面寬
    for a, b in pieces(first - 0.2, LENGTH):
        ga, gb, high = gap(a), gap(b), lift((a + b) / 2)
        width, la, lb = max(abs(ga), abs(gb)) + 4.2, ga / 2, gb / 2
        if np.abs(OUT[(OUT[:, 0] >= a) & (OUT[:, 0] <= b), 4]).max(initial=0) > 1 / 100 or walled((a + b) / 2):
            width += 1.8
        if any(a < s1 + 3 and b > s0 - 10 for s0, s1 in DETAILED.values()):
            width = max(abs(ga), abs(gb)) + 11.0
        if high > 1.8:
            bar(deck, a, b, la, lb, width, -0.5, 0.5)
            bar(deck, a, b, la, lb, width * 0.55, -1.6, 1.1)
            extra = width - max(abs(ga), abs(gb))               # 護欄兩端各依當處軌距,接縫才會對齊
            for side in (-1, 1):
                bar(deck, a, b, la + side * ((abs(ga) + extra) / 2 - 0.1), lb + side * ((abs(gb) + extra) / 2 - 0.1), 0.2, -0.6, 1.55, WHITE, PLAIN)
                if last and abs(last - extra) > 0.5:            # 橋面寬度改變處的端牆
                    edge = la + side * (abs(ga) / 2 + (extra + last) / 4 - 0.1)
                    bar(deck, a - 0.1, a + 0.1, edge, edge, abs(extra - last) / 2 + 0.2, -0.6, 1.55, WHITE, PLAIN)
            for s0, s1, sides in NOISE_WALLS:
                if s0 <= (a + b) / 2 < s1:
                    for side in sides:
                        noise_wall(wall, a, b, la + side * ((abs(ga) + extra) / 2 - 0.1), lb + side * ((abs(gb) + extra) / 2 - 0.1), side)
            last = extra
        elif a < GROUND_END:
            bar(deck, a, b, la, lb, width - 0.8, -0.6 - max(high, 0), 0.62 + max(high, 0))
        else:                                                   # 平面段:每軌一條混凝土版,其餘是草地(dh_town.py)
            for u, v in ((0, 0), (ga, gb)):
                bar(deck, a, b, u, v, 2.9, -0.7, 0.72)
        ground = high <= 1.8 and (a + b) / 2 > LEVEL_JUNCTIONS[0][0]
        texture = level_bed((a + b) / 2) if ground else "沿線/輕軌道床.png"
        if texture:                                             # 道床蓋住引擎畫的道碴
            for la, lb in ((0, 0), (ga, gb)):
                bar(bed, a, b, la, lb, 2.86 if ground else 2.56, 0.03, 0.095 if ground else 0.105, texture, "0 0 0 2 4 %.2f" % (3 * (b - a) / 2.8))
    a, b, _radius = CROSSOVER                                   # 交叉軌範圍兩軌之間鋪平,蓋住引擎畫的道碴;頂面比正線道床低 1 公分
    for a, b in pieces(a - 3, b + 3):
        bar(bed, a, b, gap(a) / 2, gap(b) / 2, max(abs(gap(a)), abs(gap(b))) - 2.4, 0.02, 0.105, uv="%.2f 0 0 2 1.5 %.2f" % (a % 1, (b - a) / 8))     # 不取亂數,其他物件的貼圖位置才不會變
    for path in crossover()[2]:
        along(wire, path, 0, 0.04, 5.7, 0.04, STEEL)
    surface = heights()[0]
    for s in np.arange(first + 12, LENGTH - 5, 31.0):
        if lift(s) > 3:
            low = yt(s) - lift(s) - 2
            if s > SHARED_END:                                  # 溪谷裡的地面比路面低得多
                near = np.array([off(s, gap(s) / 2 + u) for u in (-6, 0, 6)])
                low = min(low, float(bilinear(GRID_X[0], GRID_Z[0], CELL, surface, near[:, 0], near[:, 1]).min()) - 1.5)
            posts = pier_posts(s)
            if len(posts) == 2:                                 # 車道從正下方穿過:門架式橋墩
                for left in posts:
                    bar(support, s - 0.9, s + 0.9, left, left, 1.8, 0, yt(s) - 2.7 - low, ground_y=low)
                bar(support, s - 1, s + 1, sum(posts) / 2, sum(posts) / 2, posts[1] - posts[0] + 2.4, -2.9, 1.4)
                continue
            bar(support, s - 0.9, s + 0.9, gap(s) / 2, gap(s) / 2, 2.2, 0, yt(s) - 1.6 - low, ground_y=low)
            bar(support, s - 1, s + 1, gap(s) / 2, gap(s) / 2, 7.2, -2.7, 1.2)
    for s in (*CROSSOVER_POLES, *np.arange(first + 5, LENGTH - 5, 36.0)[2:]):
        if any(abs(s - q) < 23 for _ref, _name, q in STATIONS) or any(a - 8 < s < b + 5 for a, b in DETAILED.values()) or abs(s - GUOTAI) < 9 or any(k - 2 < s < e + 2 for k, e in LEVEL_JUNCTIONS) \
                or any(abs(s - q) < 3 for q, _ in CROSSWALKS) or EQUIPMENT[0] < s < EQUIPMENT[1]:
            continue
        g = gap(s)
        if s == CROSSOVER_POLES[0]:                             # 交叉點上方:兩側立柱加橫梁
            rng.random(2)                                       # 維持亂數順序,其他物件的貼圖位置才不會變
            side = 1 if g > 0 else -1
            for u in (-side * 1.8, g + side * 1.8):
                p = off(s, u)
                wire.append("cylinder %.2f %.2f %.2f 0 0 0 .11 6.8 %s 0 0 0 2 1 1" % (p[0], yt(s) - 0.3, p[1], WHITE))
            for y in (5.95, 6.4):
                bar(wire, s - 0.05, s + 0.05, g / 2, g / 2, abs(g) + 3.6, y, 0.08, STEEL, PLAIN)
            continue
        if abs(g) < 4.5:                                        # 兩軌太近放不下中央桿,改立在外側
            side = 1 if g > 0 else -1
            p = off(s, g + side * 1.75)
            wire.append("cylinder %.2f %.2f %.2f 0 0 0 .11 6.6" % (p[0], yt(s) - 0.3, p[1]))
            bar(wire, s - 0.05, s + 0.05, g / 2 + side * 0.6, g / 2 + side * 0.6, abs(g) + 2.6, 6.0, 0.1, STEEL, PLAIN)
            continue
        if s > GROUND_END and g > 7.8:                          # 平面段兩軌離得遠:各立一支單懸臂桿
            for track, side in ((0, 1), (g, -1)):
                u = track + side * 2.35
                p = off(s, u)
                wire.append("cylinder %.2f %.2f %.2f 0 0 0 .15 7.6 %s 0 0 0 2 1 1" % (p[0], yt(s), p[1], WHITE))
                bar(wire, s - 0.3, s + 0.3, u, u, 0.6, 0, 0.45)
                for y, tilt in ((5.95, 0), (6.5, 14)):
                    bar(wire, s - 0.03, s + 0.03, u - side * 1.4, u - side * 1.4, 2.8, y, 0.06, STEEL, PLAIN, roll=-side * tilt)
            continue
        p = off(s, g / 2)                                       # 兩軌中間的白色單柱與兩側懸臂
        wire.append("cylinder %.2f %.2f %.2f 0 0 0 .17 7.6 %s 0 0 0 2 1 1" % (p[0], yt(s), p[1], WHITE))
        bar(wire, s - 0.4, s + 0.4, g / 2, g / 2, 0.7, 0, 0.7)
        for y, tilt in ((5.95, 0), (6.45, 14)):
            for side in (-1, 1):
                reach = abs(g) / 2 + 0.5
                bar(wire, s - 0.03, s + 0.03, g / 2 + side * reach / 2, g / 2 + side * reach / 2, reach, y, 0.06, STEEL, PLAIN, roll=side * tilt)
    a = first - 5
    while a < LENGTH - 14:
        k = np.abs(OUT[(OUT[:, 0] >= a) & (OUT[:, 0] <= a + 12), 4]).max()
        b = a + (12 if k < 1 / 150 else 5)
        for la, lb in ((0, 0), (gap(a), gap(b))):
            bar(wire, a, b, la, lb, 0.04, 5.7, 0.04, STEEL, PLAIN)
        a = b
    return deck, support, wire, bed, wall


def bed_texture():
    """混凝土道床:兩條鋼軌下的承軌台與扣件,一張長 2.8 公尺"""
    noise = np.random.default_rng(4)
    image = np.full((256, 256, 3), (150, 148, 142.0))
    image[:, 88:168] = (112, 110, 105)
    for x in (50, 206):                                         # 軌條在中心兩側 0.75 公尺
        image[:, x - 16:x + 16] = (172, 170, 163)
        for y in range(32, 256, 64):
            image[y - 9:y + 9, x - 14:x + 14] = (84, 70, 60)
    image += noise.normal(0, 5, (256, 256, 1))
    Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/輕軌道床.png")
    # 平面段:每條鋼軌下一道窄混凝土帶,其餘鋪草或紅土,一張寬 2.86 公尺
    grass = np.array(Image.open("textures/沿線/草地.png").convert("RGB").resize((256, 256)), float)
    soil = np.array((136, 104, 78.0)) + noise.normal(0, 9, (256, 256, 1)) + np.kron(noise.normal(0, 7, (32, 32)), np.ones((8, 8)))[..., None]
    patch = np.kron(noise.random((16, 16)) < 0.16, np.ones((16, 16), bool))
    for name, base in (("草", grass), ("土", np.where(patch[..., None], grass, soil))):
        image = base.copy()
        for x in (61, 195):
            image[:, x - 21:x + 21] = np.array((186, 178, 160.0)) + noise.normal(0, 5, (256, 42, 1))
        Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/輕軌道床_%s.png" % name)
    # 隔音板:透明,只留上下框與細橫紋;一張寬 2 公尺
    image = np.zeros((128, 128, 4), "uint8")
    image[:6] = image[-6:] = (214, 220, 222, 255)
    image[16:-12:14] = (206, 216, 220, 255)
    Image.fromarray(image).save("textures/沿線/隔音板.png")


def south_end(keep):
    """
    紅樹林站月台南端:往捷運驗票口的樓梯與電扶梯、東側走道、電梯。
    電梯與走道位置依 OSM,樓梯在西、電扶梯在東依照片;尺寸與細部為示意。
    """
    start, heading = at(0)
    ahead = np.array((math.cos(heading), math.sin(heading)))
    left = np.array((math.sin(heading), -math.cos(heading)))
    spot = lambda s, l: start + ahead * s + left * l
    rows = ["#V01 月台南端:樓梯、電扶梯、走道與電梯"]
    def box(a, b, l, width, y, high, texture=WALL, uv=None, yb=None):
        beam(rows, spot(a, l), spot(b, l), y, y if yb is None else yb, width, high, texture, uv)
    deck, floor, lobby = yt(0), yt(0) + 0.85, 1.0
    top, foot, end = 18.8, 4.8, 1.3                            # 樓梯頂、樓梯腳、與捷運站相接處的里程
    middle, reach = 5.0, 7.38                                  # 站台中線、弧形柱離中線的距離
    panel, glass = "沿線/輕軌灰板.png", "沿線/輕軌玻璃.png"
    # 兩側軌道下的橋面、梁與柱
    for l, width in ((-0.2, 3.8), (10.05, 4.1)):
        box(1.0, 19.0, l, width, deck - 0.5, 0.5)
        box(1.0, 19.0, l, 2.4, deck - 1.6, 1.1)
        for s in (3.5, 12.0):
            box(s - 0.5, s + 0.5, l, 1.0, -0.8, deck - 0.8)
    # 月台延伸到樓梯口;東側走道通到電梯
    box(top, 23.2, middle, 6.2, deck, 0.72)
    box(top, 23.2, middle, 6.2, deck + 0.72, 0.13, "沿線/室內_地磚.png", "0 0 0 0 1 1")
    box(-5.2, top, 2.5, 1.6, deck, 0.72)
    box(-5.2, top, 2.5, 1.6, deck + 0.72, 0.13, "沿線/室內_地磚.png", "0 0 0 0 1 4")
    # 樓梯與電扶梯
    count = 42
    rise, run = (floor - lobby) / count, (top - foot) / count
    for i in range(count - 1):
        a = foot + i * run
        box(a, a + run, 6.4, 3.0, lobby + (i + 1) * rise - 0.3, 0.3, STEP, "%.2f 0 0 2 1 0.1" % (i * 0.13 % 1))
    box(foot, top, 4.15, 1.3, lobby - 0.35, 0.3, "沿線/室內_電扶梯階.png", "0 0 0 2 1 40", floor - 0.35)
    for l, width in ((3.45, 0.12), (4.85, 0.12), (7.95, 0.1)):
        box(foot, top, l, width, lobby - 0.1, 1.0, glass, "0 0 0 2 4 8", floor - 0.1)
        box(foot, top, l, width + 0.04, lobby + 0.9, 0.08, "沿線/鋼軌灰.png", PLAIN, floor + 0.9)
    # 下層大廳與兩側牆:下半是灰板,上半是玻璃
    box(end, foot + 1, 5.7, 4.6, -0.4, lobby + 0.4 - 0.1)
    box(end, foot + 1, 5.7, 4.6, lobby - 0.1, 0.1, "沿線/室內_地磚.png", "0 0 0 0 1 1")
    box(end, top, 3.3, 0.12, -0.4, deck + 0.3, panel, "0 0 0 2 2 5")
    box(end, top, 8.06, 0.12, -0.4, 2.8, panel, "0 0 0 2 2 5")
    box(end, top, 8.06, 0.08, 2.4, deck - 2.9, glass, "0 0 0 2 4 12")
    # 開口四周的欄杆
    for a, b, l in ((-5.0, top, 3.3), (-5.0, 1.0, 1.75), (end, top, 8.06)):
        box(a, b, l, 0.06, floor, 1.05, glass, "0 0 0 2 4 3")
        box(a, b, l, 0.1, floor + 1.05, 0.06, "沿線/鋼軌灰.png", PLAIN)
    beam(rows, spot(end, 3.3), spot(end, 8.06), floor, floor, 0.06, 1.05, glass, "0 0 0 2 4 4")
    beam(rows, spot(end, 3.3), spot(end, 8.06), deck - 0.4, deck - 0.4, 0.3, 1.25, WHITE, PLAIN)
    # 通往捷運站的門與指示牌
    box(end - 0.05, end + 0.05, 5.7, 4.2, lobby, 2.6, "沿線/車站大廳.png", "0 0 0 2 4 3")
    image = Image.new("RGB", (1024, 128), (206, 36, 52))
    draw = ImageDraw.Draw(image)
    font = lambda size: ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", size)
    draw.text((40, 64), "捷運紅樹林站", "white", font=font(76), anchor="lm")
    draw.text((530, 68), "MRT Hongshulin Station", "white", font=font(38), anchor="lm")
    image.save("textures/沿線/往捷運紅樹林.png")
    box(end + 0.02, end + 0.1, 5.7, 4.4, lobby + 2.7, 0.55, "沿線/往捷運紅樹林.png", PLAIN)
    box(top - 0.1, top + 0.1, 5.7, 4.0, floor + 2.75, 0.5, "沿線/往捷運紅樹林.png", PLAIN)
    # 電梯
    box(-9.2, -5.2, 1.4, 4.2, -0.8, floor + 4.0, "沿線/輕軌磁磚.png", "0 0 0 2 6 14")
    box(-9.4, -5.0, 1.4, 4.6, floor + 3.2, 0.25, WHITE, PLAIN)
    box(-5.25, -5.1, 2.4, 1.5, floor, 2.3, "電梯門.png", "0 0 0 2 4 3")
    # 頂棚延伸到樓梯上方,並照 19 公尺處的弧形柱往南再立兩組
    for g in (-1, 1):
        box(1.0, 17.1, middle + g * (reach - 3.1), 3.4, deck + 6.75, 0.16, WHITE, PLAIN)
        box(1.0, 17.1, middle + g * (reach - 0.02), 0.06, deck + 0.9, 1.5, glass, "0 0 0 2 17 3")
    box(1.0, 17.1, middle, 5.0, deck + 6.85, 0.1, glass, "0 0 0 2 4 15")
    for line in keep:
        t = line.split()
        p = np.array((float(t[1]), float(t[3]))) - start
        if t[0] == "building" and "輕軌白" in t[10] and float(t[8]) < 1 and abs(p @ ahead - 19.1) < 0.5 and float(t[2]) > 7:
            for back in (8.5, 17.0):
                x, z = start + p - ahead * back
                rows.append(" ".join([t[0], "%.2f" % x, t[2], "%.2f" % z] + t[4:]))
    return rows


def sign(ref, name):
    """站名牌貼圖;檔名「站名看板單」供網頁版認出車站"""
    label = ("輕軌" if ref == "V01" else "") + name + "站"
    image = Image.new("RGB", (1024, 64), (206, 36, 52))
    draw = ImageDraw.Draw(image)
    font = lambda size: ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", size)
    for x in (256, 768):
        draw.ellipse((x - 190, 6, x - 138, 58), fill="white")
        draw.text((x - 164, 32), ref, (206, 36, 52), font=font(22), anchor="mm")
        draw.text((x - 120, 32), label, "white", font=font(38), anchor="lm")
    image.save("textures/沿線/%s看板單.png" % label)
    return "沿線/%s看板單.png" % label


def platforms():
    """紅樹林站的站名牌;其餘各站由 dh_sta.py 製作"""
    rows = []
    for ref, name, s in STATIONS:
        print(ref, name, "里程 %.0f" % s, "軌道高 %.1f" % yt(s), "離地 %.1f" % lift(s), "兩軌相距 %.1f" % abs(gap(s)))
        if ref == "V01":
            texture = sign(ref, name)
            rows.append("#%s %s" % (ref, name))
            for q in (34, 62):
                bar(rows, q - 6, q + 6, gap(q) / 2, gap(q) / 2, 0.12, 4.6, 0.75, texture, PLAIN)
    return rows


# --- 地形 ---
CELL = 10.0
GRID_X, GRID_Z = np.arange(4980.0, 9181.0, CELL), np.arange(10300.0, 15481.0, CELL)


def streams():
    """要挖出河道的溪流:(每 4 公尺一點的中線, 寬度一半, 深度);只做里程 2250 以後"""
    items, seen = [], set()
    for number in (2, 3):
        path = SP + "/" + SECTIONS[number]["osm"]
        if os.path.exists(path):
            items += json.load(open(path, encoding="utf-8"))["water"]
    for item in items:
        if str(item["line"]) in seen:                           # 兩段資料都有的同一條
            continue
        seen.add(str(item["line"]))
        line = np.array(item["line"])
        size = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
        steps = np.linspace(0, size[-1], max(2, round(size[-1] / 4)))
        points = np.c_[np.interp(steps, size, line[:, 0]), np.interp(steps, size, line[:, 1])]
        d, i = OUT_TREE.query(points)
        points = points[(OUT[i, 0] > 2250) & ~((d < 55) & (OUT[i, 0] > CULVERT[0]) & (OUT[i, 0] < CULVERT[1]))]
        if len(points) > 1:
            yield (points, 11.0, 3.6) if item["name"] == "公司田溪" else (points, 9.0, 2.6)


def depot_distance(points):
    """離淡海機廠範圍(dh_dep.json 的 ring)多遠,範圍內是 0"""
    ring = np.array(json.load(open(SP + "/dh_dep.json", encoding="utf-8"))["ring"])
    points = np.atleast_2d(np.asarray(points, float))
    inside, near = np.zeros(len(points), bool), np.full(len(points), np.inf)
    for a, b in zip(ring, np.roll(ring, -1, 0)):
        side = b - a
        if not side.any():
            continue
        t = np.clip((points - a) @ side / (side @ side), 0, 1)
        near = np.minimum(near, np.hypot(*(points - a - t[:, None] * side).T))
        if a[1] != b[1]:
            inside ^= ((a[1] > points[:, 1]) != (b[1] > points[:, 1])) & (points[:, 0] < side[0] * (points[:, 1] - a[1]) / side[1] + a[0])
    return np.where(inside, 0, near)


@functools.lru_cache(1)
def heights():
    """整片坡面的高度格,以及要畫出來的格點"""
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    flat = np.c_[gx.ravel(), gz.ravel()]
    distance = OUT_TREE.query(flat)[0].reshape(gx.shape)
    height = contour(gx, gz)
    old = shared(gx, gz)
    has = ~np.isnan(old)
    # 接縫:以既有坡面邊緣的高差漸漸修正到 90 公尺外
    far, index = cKDTree(flat[has.ravel()]).query(flat)
    far = far.reshape(gx.shape)
    step = (old - height)[has][index].reshape(gx.shape)
    height = height - 0.5 + (step + 0.5) * (1 - ground._ease(far, 0, 90))
    # 淡金路:兩側車道與人行道的範圍整平到路面下
    middle = np.array([off(s, gap(s) / 2) for s in OUT[::5, 0]])
    d, i = cKDTree(middle).query(flat)
    d, s = d.reshape(gx.shape), OUT[::5, 0][i].reshape(gx.shape)
    weight = (1 - ground._ease(d, 30, 62)) * ((s > SEAM - 20) & (s < ROAD[-1, 0])) * (1 - valley(s))
    height = height * (1 - weight) + (road(s) - 0.35) * weight
    # 平面段軌道旁整平
    level = OUT[OUT[:, 0] > GROUND_END - 60]
    both = np.vstack([level[:, 1:3], IN[IN_TREE.query(level[:, 1:3])[1], 1:3]])
    stations = np.r_[level[:, 0], level[:, 0]]
    near, index = cKDTree(both).query(flat)
    base = np.array([yt(s) - max(lift(s), 0) * (lift(s) > 1.8) for s in stations])[index].reshape(gx.shape) - 0.55
    base = np.where(stations[index].reshape(gx.shape) > GROUND_END, road(stations[index].reshape(gx.shape)) - 0.35, base)
    weight = 1 - ground._ease(near.reshape(gx.shape), 26, 70)
    height = np.where(has, old - 0.05, height * (1 - weight) + base * weight)
    depot = depot_distance(flat).reshape(gx.shape)               # 淡海機廠平台,與軌道終點同高
    weight = np.where(has, 0, 1 - ground._ease(depot, *DEPOT_MARGIN))
    height = height * (1 - weight) + (yt(LENGTH) - 0.4) * weight
    for line, reach, depth in streams():                        # 溪流:離中線 reach 公尺內的格點往下挖
        away = cKDTree(line).query(flat)[0].reshape(gx.shape)
        height = np.where(~has & (away < reach), height - depth * (1 - ground._ease(away, reach * 0.55, reach)), height)
    # 捷運軌道旁不能高過軌道:離軌道 METRO_CLEAR 公尺內壓到軌道以下,再往外才以緩坡升高
    metro = np.vstack(metro_lines())
    away, index = cKDTree(metro[:, [0, 2]]).query(flat)
    height = np.minimum(height, (metro[index, 1] - 0.6 + 0.5 * np.maximum(away - METRO_CLEAR, 0)).reshape(gx.shape))
    show = (distance < 600) & grow(~has) & (gx <= BLUE_X)
    return height, show


def grow(mask):
    """往外擴一格"""
    result = mask.copy()
    result[1:] |= mask[:-1]
    result[:-1] |= mask[1:]
    side = result.copy()
    result[:, 1:] |= side[:, :-1]
    result[:, :-1] |= side[:, 1:]
    return result


def land():
    """地形_淡海輕軌.txt 是全線;地形_淡海輕軌_南段.txt 只到 SHARED_END 一帶,給淡水線主場景用"""
    height, show = heights()
    wood = np.zeros_like(show)
    town = np.zeros_like(show)
    gx, gz = np.meshgrid(GRID_X, GRID_Z)
    for number, section in SECTIONS.items():
        data = SP + "/" + section["map"]
        if not os.path.exists(data):
            continue
        data = json.load(open(data, encoding="utf-8"))
        rows = np.array([[c == "1" for c in row] for row in data["wood"]["rows"]])
        j = int((data["wood"]["z"] - GRID_Z[0]) / CELL)
        if number == 1:
            wood[j:j + rows.shape[0], :rows.shape[1]] = rows
        d, i = OUT_TREE.query(np.c_[gx.ravel(), gz.ravel()])
        d, s = d.reshape(gx.shape), OUT[i, 0].reshape(gx.shape)
        if number > 1:
            part = np.zeros_like(wood)
            part[j:j + rows.shape[0], :rows.shape[1]] = rows
            wood = np.where(s > section["first"], part, wood)
        wood &= d > 24
        spots = np.array([p for house in data["houses"] for p in house])
        close = cKDTree(spots).query(np.c_[gx.ravel(), gz.ravel()])[0].reshape(gx.shape) < 22
        built = {1: (s < 960) & (s > SEAM - 40), 2: (s > 3090) & (s < 5150), 3: (s >= 5150) & (s < 5880)}[number]
        town |= built & (close | (d < 30)) & ~wood
    depot = depot_distance(np.c_[gx.ravel(), gz.ravel()]).reshape(gx.shape) < 8
    wood &= ~depot
    chainage = OUT[OUT_TREE.query(np.c_[gx.ravel(), gz.ravel()])[1], 0].reshape(gx.shape)
    for title, visible in (("地形_淡海輕軌", show), ("地形_淡海輕軌_南段", show & (chainage < SHARED_END + 60))):
        terrain_files(title, height, visible, wood, town)


def terrain_files(title, height, show, wood, town):
    rows = ["#淡海輕軌沿線坡面(世界座標子場景),由 tools/scene_gen/dh.py 產生"]
    for name, mask, lift_, texture, size in (("樹林", wood, -0.3, "樹冠", 32), ("草地", ~wood & ~town, -0.12, "草地", 16), ("街區", town, 0, "市區地面", 16)):
        mask = show & grow(mask)
        js, xs = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
        part = np.s_[js[0]:js[-1] + 1, xs[0]:xs[-1] + 1]
        path = "%s_%s.txt" % (title, name)
        write(path, ["#淡海輕軌沿線坡面高度(公尺),由 tools/scene_gen/dh.py 產生;高程來源:國土測繪中心等高線", "%g" % CELL]
              + [" ".join("%.1f" % v if s else "-" for v, s in zip(*row)) for row in zip(height[part], mask[part])])
        rows.append("terrain %s %g %g %g 沿線/%s.png %d" % (path, GRID_X[xs[0]], lift_, GRID_Z[js[0]], texture, size))
    write(title + ".txt", rows)


def shared_terrain():
    """地形_紅樹林.txt 去掉軌道兩旁改用自己地形的部分,其餘完全相同"""
    rows = ["#地形_紅樹林.txt 去掉淡海輕軌兩旁(里程 %g 以後)的部分,由 tools/scene_gen/dh.py 產生" % SEAM]
    for line in open("地形_紅樹林.txt", encoding="utf-8"):
        t = line.split()
        if not t or t[0] not in ("terrain", "tree"):
            continue
        if t[0] == "tree" and own(np.array(float(t[1])), np.array(float(t[3]))):
            continue
        if t[0] == "terrain":
            cell, grid = terrain.load_grid(t[1])
            gx, gz = np.meshgrid(float(t[2]) + np.arange(grid.shape[1]) * cell, float(t[4]) + np.arange(grid.shape[0]) * cell)
            cut = own(gx, gz)
            if (cut & ~np.isnan(grid)).any():
                t[1] = "地形_紅樹林_輕軌側.txt"
                write(t[1], ["#地形_紅樹林_高度.txt 去掉淡海輕軌兩旁的部分,由 tools/scene_gen/dh.py 產生", "%g" % cell]
                      + [" ".join("-" if c or np.isnan(v) else "%.1f" % v for v, c in zip(*row)) for row in zip(grid, cut)])
        rows.append(" ".join(t))
    write("地形_紅樹林_輕軌版.txt", rows)


def split_shared(rows):
    """依位置分成 SHARED_END 以前與以後兩份"""
    spots = np.array([[float(t[1]), float(t[3])] for t in map(str.split, rows)])
    south = OUT[OUT_TREE.query(spots)[1], 0] < SHARED_END
    return [r for r, k in zip(rows, south) if k], [r for r, k in zip(rows, south) if not k]


def light_rails(first):
    """淡水線主場景裡的輕軌鋼軌,只供觀看;站台段(first 以前)的鋼軌已在站體檔裡"""
    rows = ["#紅樹林到淡金鄧公的輕軌鋼軌(世界座標子場景),由 tools/scene_gen/dh.py 產生;只供淡水線主場景觀看,不能行駛"]
    for a, b in pieces(first, SHARED_END):
        for la, lb in ((0, 0), (gap(a), gap(b))):
            for side in (-0.75, 0.75):
                bar(rows, a, b, la + side, lb + side, 0.12, 0.13, 0.12, BRIGHT, PLAIN)
    for path in crossover()[2]:
        for side in (-0.75, 0.75):
            along(rows, path, side, 0.12, 0.13, 0.12, BRIGHT)
    return rows


@functools.lru_cache(1)
def metro_lines():
    """捷運往淡水、往象山兩條軌道每 2 公尺一點的 (x, y, z);線形取自 lay.py"""
    space = {}
    keep, sys.argv = sys.argv, ["x", SP]
    with quiet():
        exec(open(SP + "/lay.py", encoding="utf-8").read().split("if __name__")[0], space)
    sys.argv = keep
    return [space["trace"](way, 2.0) for way in ("out", "in")]


def metro_rails():
    """紅樹林站前後的捷運軌道,只供觀看,不是可行駛的路線"""
    # 引擎畫的鋼軌遠看至少有一像素寬;這裡只是方塊,所以加寬加亮,遠處才看得出是兩條軌道
    Image.new("RGB", (8, 8), (236, 231, 224)).save("textures/" + BRIGHT)
    rows = ["#紅樹林站前後的捷運軌道(世界座標子場景),由 tools/scene_gen/dh.py 產生;只供觀看,不能行駛"]
    for line in metro_lines():
        inside = np.flatnonzero(OUT_TREE.query(line[:, [0, 2]])[0] < 900)
        line = line[inside[0]:inside[-1] + 1:4]
        for p, q in zip(line, line[1:]):
            d = np.array((q[0] - p[0], q[2] - p[2]))
            size = math.hypot(*d)
            side = np.array((d[1], -d[0])) / size
            angle, tilt = math.degrees(math.atan2(*d)), math.degrees(math.atan2(q[1] - p[1], size))
            for left, width, y, high, texture in ((0, 2.5, 0, 0.1, "沿線/道碴.png"), (-0.75, 0.16, 0.1, 0.15, BRIGHT), (0.75, 0.16, 0.1, 0.15, BRIGHT)):
                m = ((p + q) / 2)[[0, 2]] + side * left
                rows.append("building %.2f %.2f %.2f %.2f %.2f 0 %g %.2f %g %s %s" % (
                    m[0], (p[1] + q[1]) / 2 + y, m[1], tilt, angle, width, size + 0.05, high, texture,
                    "0 0 0 2 4 10" if left == 0 else PLAIN))
    return rows


def metro_station():
    """紅樹林站在 scene.txt 的位置,換成世界座標的匯入行"""
    lines = open("scene.txt", encoding="utf-8").read().splitlines()
    stop = next(i for i, l in enumerate(lines) if l.startswith("import 紅樹林站.txt"))
    number = 1 + max(i for i in range(stop) if re.match(r"(straight|curve)\s", lines[i]))
    with quiet():
        scene, _ = scene_cli.parse("scene.txt")
    segment = next(s for s in scene.track.segments if s.source_line_number == number)
    x, y, z = segment.start_pos
    return "import 紅樹林站.txt %.4f %.4f %.4f %.5f" % (x, y, z, math.degrees(segment.start_angle_rad) - 90)


def main():
    keep, first = station_part()
    bed_texture()
    deck, support, wire, bed, wall = structures(first)
    parts = [("橋面與路基", deck), ("道床", bed), ("橋墩", support), ("電車線", wire), ("隔音牆", wall)]
    parts = [(title, *split_shared(rows)) for title, rows in parts]
    for index, name, where in ((1, "高架橋_紅樹林至淡金鄧公.txt", "里程 %g 以前,scene.txt 與 scene_淡海輕軌.txt 共用" % SHARED_END),
                               (2, "高架橋_淡海輕軌.txt", "里程 %g 以後" % SHARED_END)):
        rows = ["#淡海輕軌的橋、路基、橋墩與電車線(世界座標子場景),由 tools/scene_gen/dh.py 產生;" + where,
                "#線形: © OpenStreetMap contributors (ODbL);高度與橋墩位置為示意"]
        for part in parts:
            rows += ["#" + part[0]] + part[index]
        write(name, rows)
    signs = platforms()
    write("輕軌站_紅樹林.txt", ["#輕軌紅樹林站站台(世界座標子場景),由 tools/scene_gen/dh.py 產生;取自 輕軌_紅樹林.txt,scene.txt 與 scene_淡海輕軌.txt 共用"]
          + keep + signs)
    write("輕軌鋼軌_淡水線用.txt", light_rails(first))
    write("輕軌站_紅樹林南端.txt", ["#輕軌紅樹林站月台南端(世界座標子場景),由 tools/scene_gen/dh.py 產生;scene.txt 與 scene_淡海輕軌.txt 共用"] + south_end(keep))
    land()
    shared_terrain()
    write("捷運軌道_紅樹林.txt", metro_rails())
    track, turnouts = [BEGIN], crossover()
    back = float(IN[IN_TREE.query(at(BUFFER)[0])[1], 0])
    for title, route, first, last in (("紅樹林往崁頂", D["out"], BUFFER, None), ("崁頂往紅樹林", D["in"], 0.0, back)):
        inbound = route is D["in"]
        skies = ["skydome 天空_%s.png" % name for _ref, name in SKIES]
        where = [next(s for ref, _name, s in STATIONS if ref == start) for start, _name in SKIES[1:]]
        begin, rows = commands(route, on_main, first, last, list(zip(where, skies[:-1] if inbound else skies[1:])) + turnouts[inbound])
        track += ["#" + title, begin, skies[-1 if inbound else 0]] + rows
    track.append(END)
    if os.path.exists(MAIN):
        text = open(MAIN, encoding="utf-8").read()
        head, rest = text.split(BEGIN, 1)
        tail = rest.split(END, 1)[1]
        text = head + "\n".join(track) + tail
    else:
        shared_files = ["路基_北投至淡水", "沿線_北投至淡水", "地形_紅樹林_輕軌版", "軌旁_北投至淡水", "紅樹林淡水_軌旁",
                        "道路_北投至淡水", "房屋_北投至淡水", "近軌_民權西路至淡水_校正"]
        own = ["捷運軌道_紅樹林", "地形_淡海輕軌", "高架橋_紅樹林至淡金鄧公", "高架橋_淡海輕軌", "輕軌站_紅樹林", "輕軌站_紅樹林南端", "輕軌站_竿蓁林", "輕軌站_淡金鄧公", "街景_竿蓁林至淡金鄧公"]
        text = "\n".join([
            "#淡海輕軌綠山線(紅樹林到崁頂)主場景,與 scene.txt(捷運淡水線)同一套真實座標",
            "#資料來源: © OpenStreetMap contributors (ODbL)、國土測繪中心等高線",
            "map map_北投至淡水.png 4778.8 8746.2 1", "addmap map_淡海輕軌.png 7100 13695 1", "addmap map_藍海線.png 10145 13695 1",
            "latlon " + ANCHOR, "#列車聲音暫用捷運的音檔",
            "vehiclesound roll 行駛_滾動.wav 1", "vehiclesound motor 行駛_馬達.wav 1 220", "vehiclesound brake 行駛_煞車.wav 1",
            "skydome 天空_淡水河.png", "#紅樹林站周圍:與 scene.txt 共用同一批檔案"]
            + ["import %s.txt %s" % (f, ANCHOR) for f in shared_files] + [metro_station(), "#淡海輕軌"]
            + ["import %s.txt %s" % (f, ANCHOR) for f in own] + track) + "\n"
    with open(MAIN, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(MAIN, "已寫入")


if __name__ == "__main__":
    main()
