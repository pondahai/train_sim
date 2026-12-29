"""淡海輕軌綠山線(紅樹林到崁頂):獨立主場景 scene_淡海輕軌.txt 的軌道、橋、站台與地形。

線形在 dh.json(OSM,由 dh_fit.py 產生),標高在 dh_dem.json(國土測繪中心等高線,由 dh_dem.py 產生);場景高度 = 標高 - 6.5。
橋面高度、站台與橋墩位置是示意:高架段至少高出地面 7.6 公尺,坡度不超過 5%。
紅樹林站周圍直接匯入淡水線的子場景檔,本程式不改它們,也不改 scene.txt;
輕軌紅樹林站本體取自 輕軌_紅樹林.txt(lrt.py 產生)的站台段,lrt.py 重跑後要再跑本程式。
scene_淡海輕軌.txt 只會改寫兩行標記之間的軌道,其餘可以手動修改。
"""
import contextlib
import io
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import linprog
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
CLEAR, TOP, MAX_GRADE = 7.6, 7.6, 0.05           # 高架離地、紅樹林站軌道高度、最大坡度
FLOOR, GROUND_END = 4850.0, 5119.0               # 開始下坡、落到平面的里程(後者依 OSM)
BUFFER = 24.0                                    # 紅樹林站止衝擋的里程,軌道從這裡開始
ISLAND, EDGE, SIDE_WIDTH = 5.6, 1.72, 3.0        # 兩軌相距多少以上用島式站台、站台邊緣離軌道中心、側式站台寬
KNOT = 25.0                                      # 坡度變化點的間距
WALL, WHITE, STEEL = "沿線/混凝土長面.jpg", "沿線/輕軌白.png", "沿線/鋼軌灰.png"
PLAIN = "0 0 0 2 4 3"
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


SHARED = []                                      # 淡水線既有的坡面:(x0, z0, 格距, 高度)
for _line in open("地形_紅樹林.txt", encoding="utf-8"):
    if _line.startswith("terrain"):
        _t = _line.split()
        _cell, _grid = terrain.load_grid(_t[1])
        SHARED.append((float(_t[2]), float(_t[4]), _cell, _grid + float(_t[3])))


def shared(x, z):
    """既有坡面高度,沒有的地方是 NaN"""
    result = np.full(np.shape(x), np.nan)
    for x0, z0, cell, grid in SHARED:
        inside = (x >= x0) & (z >= z0) & (x <= x0 + cell * (grid.shape[1] - 1)) & (z <= z0 + cell * (grid.shape[0] - 1))
        value = np.where(inside, bilinear(x0, z0, cell, grid, x, z), np.nan)
        result = np.where(np.isnan(value), result, value)
    return result


# --- 車站里程 ---
STATIONS = [(ref, name, float(OUT[OUT_TREE.query((x, z))[1], 0])) for ref, name, x, z in D["stations"]]


# --- 縱斷面:線性規劃,貼近地勢又不超過坡度限制 ---
def profile():
    knots = np.append(np.arange(0, LENGTH - KNOT / 2, KNOT), LENGTH)
    n, step = len(knots), np.diff(knots)
    fine = np.arange(0, LENGTH, 5.0)
    p = np.array([at(s)[0] for s in fine])
    old = shared(p[:, 0], p[:, 1])
    land = np.where(np.isnan(old), contour(p[:, 0], p[:, 1]), np.maximum(old, 0))
    need = np.array([land[np.abs(fine - s) <= KNOT].max() for s in knots])
    mean = np.array([land[np.abs(fine - s) <= KNOT].mean() for s in knots])
    # 變數:高度 y、與目標的差 d、坡度變化量 c
    target = np.where(knots < FLOOR, need + CLEAR, mean)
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
        elif knots[i] >= FLOOR:
            add([(i, -1)], -(mean[i] - 1.5))
    for i in range(n - 1):
        near = any(knots[i + 1] > s - 24 and knots[i] < s + 24 for _r, _n, s in STATIONS) or knots[i] < 100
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


def yt(s):
    return float(np.interp(s, KNOTS, HEIGHT))


def lift(s):
    """軌道離地高度"""
    return yt(s) - float(np.interp(s, KNOTS, LAND))


# --- 軌道指令 ---
def commands(route, chainage, first=0.0, last=None):
    """只取 first 到 last(本方向里程)的一段;chainage(里程) -> 往崁頂軌道里程;在坡度變化處切段,彎道另切成偏差 2 公分以內的小段"""
    line = trace(route)
    size = line[-1, 0]
    main = chainage(line)
    cuts = [float(np.interp(k, main, line[:, 0])) if main[-1] > main[0] else
            float(np.interp(k, main[::-1], line[::-1, 0])) for k in KNOTS[1:-1]]
    last = size if last is None else last
    grades = []
    result, s = [], 0.0
    height = lambda v: yt(float(np.interp(v, line[:, 0], main)))
    for length, k in route["seg"]:
        low, high = max(s, first), min(s + length, last)
        s += length
        if high - low < 0.01:
            continue
        points = [low] + sorted(c for c in cuts if low + 1 < c < high - 1) + [high]
        for a, b in zip(points, points[1:]):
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


def on_main(line):
    s = OUT[OUT_TREE.query(line[:, 1:3])[1], 0]
    return np.maximum.accumulate(s) if s[-1] > s[0] else np.minimum.accumulate(s)


# --- 橋、路基、桿線 ---
def bar(rows, a, b, la, lb, width, y, high, texture=WALL, uv=None, ground_y=None):
    """沿軌道里程 a 到 b 的長方塊;y 是底面相對軌道的高度,給 ground_y 時改用絕對高度"""
    p, q = off(a, la), off(b, lb)
    ya, yb = (yt(a) + y, yt(b) + y) if ground_y is None else (ground_y, ground_y)
    d = q - p
    size = math.hypot(*d)
    m = (p + q) / 2
    uv = uv or "%.1f %.1f 0 2 %.2f %.2f" % (*rng.random(2), max(width, high) / 6, size / 8)
    rows.append("building %.2f %.2f %.2f %.2f %.2f 0 %.2f %.2f %.2f %s %s" % (
        m[0], (ya + yb) / 2, m[1], math.degrees(math.atan2(yb - ya, size)), math.degrees(math.atan2(d[0], d[1])),
        width, size + 0.12, high, texture, uv))


def pieces(a, b):
    while a < b - 0.5:
        k = np.abs(OUT[(OUT[:, 0] >= a) & (OUT[:, 0] <= a + 10), 4]).max(initial=1e-6)
        e = min(b, a + min(10.0, math.sqrt(8 * 0.08 / k)))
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


def structures(first):
    deck, support, wire = [], [], []
    for a, b in pieces(first - 0.2, LENGTH):
        ga, gb, high = gap(a), gap(b), lift((a + b) / 2)
        width, la, lb = max(abs(ga), abs(gb)) + 4.2, ga / 2, gb / 2
        if np.abs(OUT[(OUT[:, 0] >= a) & (OUT[:, 0] <= b), 4]).max(initial=0) > 1 / 100:
            width += 1.8
        if any(a < s + 21 and b > s - 21 and abs(gap(s)) <= ISLAND for _ref, _name, s in STATIONS):
            width += 2 * SIDE_WIDTH + 0.4                       # 側式站台所在的橋面加寬
        if high > 1.8:
            bar(deck, a, b, la, lb, width, -0.5, 0.5)
            bar(deck, a, b, la, lb, width * 0.55, -1.6, 1.1)
            for side in (-1, 1):
                bar(deck, a, b, la + side * (width / 2 - 0.1), lb + side * (width / 2 - 0.1), 0.2, -0.6, 1.55, WHITE, PLAIN)
        else:
            bar(deck, a, b, la, lb, width - 0.8, -0.6 - max(high, 0), 0.62 + max(high, 0))
    for s in np.arange(first + 12, LENGTH - 5, 31.0):
        if lift(s) > 3:
            low = yt(s) - lift(s) - 2
            bar(support, s - 0.9, s + 0.9, gap(s) / 2, gap(s) / 2, 2.2, 0, yt(s) - 1.6 - low, ground_y=low)
            bar(support, s - 1, s + 1, gap(s) / 2, gap(s) / 2, 5.6, -2.2, 0.7)
    for s in np.arange(first + 5, LENGTH - 5, 36.0):
        if any(abs(s - q) < 23 for _ref, _name, q in STATIONS):
            continue
        g = gap(s)
        side = 1 if g > 0 else -1
        p = off(s, g + side * 1.75)
        wire.append("cylinder %.2f %.2f %.2f 0 0 0 .11 6.6" % (p[0], yt(s) - 0.3, p[1]))
        bar(wire, s - 0.05, s + 0.05, g / 2 + side * 0.6, g / 2 + side * 0.6, abs(g) + 2.6, 6.0, 0.1, STEEL, PLAIN)
    a = first - 5
    while a < LENGTH - 14:
        k = np.abs(OUT[(OUT[:, 0] >= a) & (OUT[:, 0] <= a + 12), 4]).max()
        b = a + (12 if k < 1 / 150 else 5)
        for la, lb in ((0, 0), (gap(a), gap(b))):
            bar(wire, a, b, la, lb, 0.04, 5.7, 0.04, STEEL, PLAIN)
        a = b
    return deck, support, wire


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
    """示意站台:兩軌相距夠寬用島式,否則兩側各一座"""
    rows = []
    for ref, name, s in STATIONS:
        texture = sign(ref, name)
        g = gap(s)
        side = 1 if g > 0 else -1
        rows.append("#%s %s" % (ref, name))
        if ref == "V01":
            for q in (34, 62):
                bar(rows, q - 6, q + 6, gap(q) / 2, gap(q) / 2, 0.12, 4.6, 0.75, texture, PLAIN)
            continue
        if abs(g) > ISLAND:
            spots = [(lambda q: gap(q) / 2, None)]             # 寬度依各段的軌距
        else:
            away = EDGE + SIDE_WIDTH / 2
            spots = [(lambda q: -side * away, SIDE_WIDTH), (lambda q: gap(q) + side * away, SIDE_WIDTH)]
        for middle, width in spots:
            for a in np.arange(s - 20, s + 19, 10.0):
                ends = middle(a), middle(a + 10)
                wide = width or min(abs(gap(q)) for q in np.arange(a, a + 10.1, 2)) - 2 * EDGE
                bar(rows, a, a + 10, *ends, wide, -0.5, 1.22)
                bar(rows, a, a + 10, *ends, wide, 0.72, 0.13, "月台地板.png", "0 0 0 0 1 2")
                bar(rows, a, a + 10, *ends, wide, 3.9, 0.15, WHITE, PLAIN)
                for q in (a + 2, a + 8):
                    bar(rows, q - 0.1, q + 0.1, middle(q), middle(q), 0.2, 0.85, 3.05, WHITE, PLAIN)
            for q in (s - 10, s + 10):
                bar(rows, q - 6, q + 6, middle(q), middle(q), 0.26, 3.05, 0.75, texture, PLAIN)
        print(ref, name, "里程 %.0f" % s, "軌道高 %.1f" % yt(s), "離地 %.1f" % lift(s), "兩軌相距 %.1f" % abs(g),
              "島式" if abs(g) > ISLAND else "側式")
    return rows


# --- 地形 ---
def land():
    cell = 20.0
    x = np.arange(4980.0, 9181.0, cell)
    z = np.arange(10900.0, 15481.0, cell)
    gx, gz = np.meshgrid(x, z)
    flat = np.c_[gx.ravel(), gz.ravel()]
    distance = OUT_TREE.query(flat)[0].reshape(gx.shape)
    height = contour(gx, gz)
    old = shared(gx, gz)
    has = ~np.isnan(old)
    # 接縫:以既有坡面邊緣的高差漸漸修正到 150 公尺外
    tree = cKDTree(flat[has.ravel()])
    far, index = tree.query(flat)
    step = (old - height)[has][index].reshape(gx.shape)
    height = height - 0.5
    height = np.where(has, old - 0.05, height + (step + 0.5) * (1 - ground._ease(far.reshape(gx.shape), 0, 150)))
    # 平面段軌道旁整平
    level = OUT[OUT[:, 0] > GROUND_END - 60]
    both = np.vstack([level[:, 1:3], IN[IN_TREE.query(level[:, 1:3])[1], 1:3]])
    stations = np.r_[level[:, 0], level[:, 0]]
    near, index = cKDTree(both).query(flat)
    base = np.array([yt(s) - max(lift(s), 0) * (lift(s) > 1.8) for s in stations])[index].reshape(gx.shape) - 0.55
    weight = 1 - ground._ease(near.reshape(gx.shape), 26, 70)
    height = height * (1 - weight) + base * weight
    # 既有坡面內部不重複畫,只留邊緣一格相接
    edge = far.reshape(gx.shape) > 0
    grow = edge.copy()
    grow[1:] |= edge[:-1]
    grow[:-1] |= edge[1:]
    grow[:, 1:] |= grow[:, :-1]
    grow[:, :-1] |= grow[:, 1:]
    show = (distance < 700) & grow
    write("地形_淡海輕軌_高度.txt", ["#淡海輕軌沿線坡面高度(公尺),由 tools/scene_gen/dh.py 產生;高程來源:國土測繪中心等高線", "%g" % cell]
          + [" ".join("%.1f" % v if s else "-" for v, s in zip(*row)) for row in zip(height, show)])
    write("地形_淡海輕軌.txt", ["#淡海輕軌沿線坡面(世界座標子場景),由 tools/scene_gen/dh.py 產生",
                         "terrain 地形_淡海輕軌_高度.txt %g 0 %g 沿線/草地.png 16" % (x[0], z[0])])


def metro_rails():
    """紅樹林站前後的捷運軌道,只供觀看,不是可行駛的路線;線形取自 lay.py"""
    space = {}
    keep, sys.argv = sys.argv, ["x", SP]
    with quiet():
        exec(open(SP + "/lay.py", encoding="utf-8").read().split("if __name__")[0], space)
    sys.argv = keep
    rows = ["#紅樹林站前後的捷運軌道(世界座標子場景),由 tools/scene_gen/dh.py 產生;只供觀看,不能行駛"]
    for way in ("out", "in"):
        line = space["trace"](way, 2.0)
        inside = np.flatnonzero(OUT_TREE.query(line[:, [0, 2]])[0] < 900)
        line = line[inside[0]:inside[-1] + 1:4]
        for p, q in zip(line, line[1:]):
            d = np.array((q[0] - p[0], q[2] - p[2]))
            size = math.hypot(*d)
            side = np.array((d[1], -d[0])) / size
            angle, tilt = math.degrees(math.atan2(*d)), math.degrees(math.atan2(q[1] - p[1], size))
            for left, width, y, high, texture in ((0, 2.5, 0, 0.1, "沿線/道碴.png"), (-0.75, 0.08, 0.1, 0.1, STEEL), (0.75, 0.08, 0.1, 0.1, STEEL)):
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
    deck, support, wire = structures(first)
    write("高架橋_淡海輕軌.txt", ["#淡海輕軌的橋、路基、橋墩與電車線(世界座標子場景),由 tools/scene_gen/dh.py 產生",
                         "#線形: © OpenStreetMap contributors (ODbL);高度與橋墩位置為示意", "#橋面與路基"] + deck
          + ["#橋墩"] + support + ["#電車線"] + wire)
    write("車站_淡海輕軌.txt", ["#淡海輕軌車站(世界座標子場景),由 tools/scene_gen/dh.py 產生;V01 取自 輕軌_紅樹林.txt,其餘為示意站台"]
          + keep + platforms())
    land()
    write("捷運軌道_紅樹林.txt", metro_rails())
    track = [BEGIN]
    back = float(IN[IN_TREE.query(at(BUFFER)[0])[1], 0])
    for title, route, first, last in (("紅樹林往崁頂", D["out"], BUFFER, None), ("崁頂往紅樹林", D["in"], 0.0, back)):
        begin, rows = commands(route, on_main, first, last)
        track += ["#" + title, begin, "skydome 天空_淡水河.png"] + rows
    track.append(END)
    if os.path.exists(MAIN):
        text = open(MAIN, encoding="utf-8").read()
        head, rest = text.split(BEGIN, 1)
        tail = rest.split(END, 1)[1]
        text = head + "\n".join(track) + tail
    else:
        shared_files = ["路基_北投至淡水", "沿線_北投至淡水", "地形_紅樹林", "軌旁_北投至淡水", "紅樹林淡水_軌旁",
                        "道路_北投至淡水", "房屋_北投至淡水", "近軌_民權西路至淡水_校正"]
        own = ["捷運軌道_紅樹林", "地形_淡海輕軌", "高架橋_淡海輕軌", "車站_淡海輕軌"]
        text = "\n".join([
            "#淡海輕軌綠山線(紅樹林到崁頂)主場景,與 scene.txt(捷運淡水線)同一套真實座標",
            "#資料來源: © OpenStreetMap contributors (ODbL)、國土測繪中心等高線",
            "map map_北投至淡水.png 4778.8 8746.2 1", "addmap map_淡海輕軌.png 7100 13700 1",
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
