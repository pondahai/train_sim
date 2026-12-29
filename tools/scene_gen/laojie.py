"""淡水老街.txt:淡水站前方、中山路與淡水河之間的老街(中正路、公明街)房屋與巷道,以及 老街_*.png 貼圖。

資料在 laojie.json:每戶的外框、高度、樓層取自國土測繪中心三維建物模型(新北市分棟版),屋頂顏色取自正射影像;
街道中線來自 OSM,寬度量兩側房屋的間距。立面、招牌內容與側牆是示意。
為了不拖慢畫面,所有房屋只用兩張拼在一起的貼圖:老街_立面.png(8 種立面,由下往上 1 到 10 樓)、
老街_牆頂.png(下半 8 種側牆,上半 8 種屋頂),每戶用貼圖起點與重複次數取其中一塊。
會刪掉 房屋_北投至淡水.txt 裡同範圍的房屋,以及 地形_紅樹林*.txt 裡長在新房屋位置的樹;hs.py、ter.py、dh.py 重跑後要再跑一次。參數 --tex 只重畫貼圖。
"""
import json
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_closing
from scipy.spatial import cKDTree

SP = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [SP, "tools", "."]
T = "textures/沿線/"
OUT, HEIGHT = "淡水老街.txt", "淡水老街_高度.txt"
ANCHOR = " 25.0657556 121.5181223"
ROOFS = [(150, 150, 145), (172, 184, 160), (196, 52, 44), (122, 82, 68), (222, 222, 214), (98, 98, 98), (208, 122, 78), (88, 146, 132)]
WALLS = [(168, 166, 158), (186, 178, 162), (150, 150, 146), (198, 192, 180), (160, 146, 130), (140, 150, 142), (178, 170, 166), (132, 130, 126)]
FRONTS = [(206, 200, 186), (178, 178, 172), (196, 164, 146), (222, 220, 212), (168, 112, 88), (190, 184, 160), (156, 160, 164), (212, 190, 166)]
SIGNS = [(196, 40, 36), (232, 178, 40), (30, 92, 160), (34, 120, 76), (240, 238, 230), (222, 110, 36), (120, 40, 110), (46, 46, 50)]


# ---- 貼圖 ----
def textures():
    rng = np.random.default_rng(12)

    def grain(image, amount):
        a = np.asarray(image).astype(float)
        a += rng.normal(0, amount, a.shape[:2])[..., None]
        return Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    # 立面:一欄 128 像素約 4.5 公尺,一層 102.4 像素
    image = Image.new("RGB", (1024, 1024))
    d = ImageDraw.Draw(image)
    for c, base in enumerate(FRONTS):
        x = c * 128
        d.rectangle((x, 0, x + 127, 1023), fill=base)
        if c in (0, 3, 4, 7):                    # 貼面磚的橫縫
            line = tuple(int(v * 0.93) for v in base)
            for y in range(0, 1024, 8):
                d.line((x, y, x + 127, y), fill=line)
        for f in range(1, 10):
            y1 = round(1024 - 102.4 * f)
            y0 = round(y1 - 102.4)
            d.rectangle((x, y1 - 7, x + 127, y1), fill=tuple(int(v * 0.78) for v in base))   # 樓板線
            wide = c % 4
            spans = [(12, 116)] if wide == 1 else [(10, 58), (70, 118)] if wide in (0, 3) else [(16, 82), (94, 116)]
            for a, b in spans:
                d.rectangle((x + a - 3, y0 + 25, x + b + 3, y1 - 20), fill=(224, 224, 218))
                d.rectangle((x + a, y0 + 28, x + b, y1 - 23), fill=(58, 72, 82))
                d.rectangle((x + a, y0 + 28, x + b, y0 + 40), fill=(98, 118, 130))
                for m in range(a + 16, b - 6, 17):
                    d.line((x + m, y0 + 28, x + m, y1 - 23), fill=(206, 208, 204), width=2)
                if (c + f) % 3 == 0:             # 鐵窗
                    for m in range(a - 2, b + 3, 6):
                        d.line((x + m, y0 + 24, x + m, y1 - 16), fill=(176, 178, 176))
                    d.rectangle((x + a - 4, y1 - 18, x + b + 4, y1 - 14), fill=(150, 150, 146))
            if (c * 3 + f) % 4 == 1:             # 冷氣機
                d.rectangle((x + 58, y1 - 22, x + 76, y1 - 8), fill=(216, 216, 210))
                d.ellipse((x + 61, y1 - 20, x + 72, y1 - 10), fill=(120, 122, 122))
            if f <= 2 and (c + f) % 2:           # 直式招牌,內容以色塊示意
                sign = SIGNS[(c * 3 + f) % 8]
                d.rectangle((x + 102, y0 + 8, x + 122, y1 - 4), fill=sign)
                ink = (250, 246, 232) if sum(sign) < 560 else (170, 30, 30)
                for m in range(y0 + 16, y1 - 14, 18):
                    d.rectangle((x + 107, m, x + 117, m + 11), outline=ink, width=2)
        # 一樓店面:橫招牌、鐵捲門盒、貨架與玻璃
        y0 = 1024 - 102
        sign = SIGNS[(c * 5 + 1) % 8]
        d.rectangle((x, y0, x + 127, 1023), fill=(120, 114, 106))
        d.rectangle((x + 2, y0 + 2, x + 125, y0 + 30), fill=sign)
        ink = (250, 246, 232) if sum(sign) < 560 else (170, 30, 30)
        for m in range(4):
            d.rectangle((x + 22 + m * 22, y0 + 8, x + 38 + m * 22, y0 + 24), outline=ink, width=3)
        d.rectangle((x + 8, y0 + 34, x + 119, 1023), fill=(44, 40, 38))
        if c in (2, 6):                          # 拉下的鐵捲門
            d.rectangle((x + 8, y0 + 34, x + 119, 1020), fill=(158, 162, 164))
            for m in range(y0 + 36, 1020, 5):
                d.line((x + 8, m, x + 119, m), fill=(128, 132, 134))
        else:
            d.rectangle((x + 8, y0 + 34, x + 119, y0 + 42), fill=(252, 236, 196))          # 店內燈光
            for r in range(3):
                for m in range(12, 116, 9):
                    tone = SIGNS[int(rng.integers(0, 7))]
                    d.rectangle((x + m, y0 + 50 + r * 16, x + m + 6, y0 + 60 + r * 16), fill=tone)
            d.rectangle((x + 54, y0 + 44, x + 74, 1023), fill=(74, 66, 58))
    grain(image, 4).save(T + "老街_立面.png")
    # 上半屋頂、下半側牆,各 8 欄
    image = Image.new("RGB", (1024, 512))
    d = ImageDraw.Draw(image)
    for c in range(8):
        x = c * 128
        d.rectangle((x, 0, x + 127, 255), fill=ROOFS[c])
        if c in (0, 5):                          # 水泥平頂:防水層補丁、水塔、樓梯間
            for _ in range(7):
                a, b = int(rng.integers(0, 90)), int(rng.integers(0, 210))
                shade = rng.uniform(0.86, 1.1)
                d.rectangle((x + a, b, x + a + 34, b + 40), fill=tuple(int(v * shade) for v in ROOFS[c]))
            d.ellipse((x + 20, 60, x + 44, 84), fill=(196, 200, 202))
            d.rectangle((x + 66, 130, x + 108, 180), fill=(186, 184, 176))
        else:                                    # 浪板
            for m in range(0, 256, 8):
                d.line((x, m, x + 127, m), fill=tuple(int(v * 0.84) for v in ROOFS[c]), width=2)
            d.rectangle((x + 62, 0, x + 66, 255), fill=tuple(int(v * 0.9) for v in ROOFS[c]))
        d.rectangle((x, 256, x + 127, 511), fill=WALLS[c])
        for _ in range(9):                       # 雨水漬
            a, b = int(rng.integers(0, 120)), int(rng.integers(40, 200))
            d.rectangle((x + a, 256, x + a + 5, 256 + b), fill=tuple(int(v * 0.93) for v in WALLS[c]))
        for f in range(5):
            if (c + f) % 3 != 1:
                a = 30 + (c * 29 + f * 17) % 60
                d.rectangle((x + a, 272 + f * 46, x + a + 12, 290 + f * 46), fill=(74, 86, 92))
    grain(image, 4).save(T + "老街_牆頂.png")


if "--tex" in sys.argv:
    textures()
    sys.exit()

from ground import G
from osm_buildings import min_area_rect, polygon_area

DATA = json.load(open(os.path.join(SP, "laojie.json"), encoding="utf-8"))
AREA = np.array(DATA["area"], float)


def num(v, digits=2):
    return ("%.*f" % (digits, v)).rstrip("0").rstrip(".") if digits else "%d" % v


def inside(points, polygon):
    p = np.atleast_2d(np.asarray(points, float))
    x1, y1 = polygon.T
    x2, y2 = np.roll(polygon, -1, 0).T
    hit = np.zeros(len(p), int)
    for a, b, c, e in zip(x1, y1, x2, y2):
        cross = (b > p[:, 1]) != (e > p[:, 1])
        hit += cross & (p[:, 0] < (c - a) * (p[:, 1] - b) / (e - b if e != b else 1e-9) + a)
    return hit % 2 == 1


def split(points):
    """外框切成矩形:[(中心 x, 中心 z, 寬, 深, ry)]"""
    polygon = [tuple(p) for p in points]
    area = polygon_area(polygon)
    mx, mz, w, d, angle = min_area_rect(polygon)
    if area / (w * d) > 0.62 or area < 70:       # 斜邊的長條屋:長度不變,寬度依面積縮小
        scale = area / (w * d)
        if w < d:
            w *= scale
        else:
            d *= scale
        c = np.array(rect_center(points, (mx, mz)))
        return [(c[0], c[1], w, d, -angle)]
    P = np.array(points, float)
    e = np.roll(P, -1, 0) - P
    a = math.atan2(*e[np.hypot(*e.T).argmax()])
    u, v = np.array([math.sin(a), math.cos(a)]), np.array([math.cos(a), -math.sin(a)])
    Q = np.c_[P @ v, P @ u]
    cuts = []
    for z in sorted(Q[:, 1]):
        if not cuts or z - cuts[-1] > 2.5:
            cuts.append(z)
    out = []
    for z0, z1 in zip(cuts, cuts[1:]):
        m, xs = (z0 + z1) / 2, []
        for (x1, y1), (x2, y2) in zip(Q, np.roll(Q, -1, 0)):
            if (y1 > m) != (y2 > m):
                xs.append(x1 + (m - y1) / (y2 - y1) * (x2 - x1))
        xs.sort()
        for x0, x1 in zip(xs[::2], xs[1::2]):
            if x1 - x0 > 2:
                c = v * (x0 + x1) / 2 + u * m
                out.append((c[0], c[1], x1 - x0, z1 - z0, math.degrees(a)))
    return out


def rect_center(points, fallback):
    """多邊形的面積中心"""
    P = np.array(points, float) - fallback
    Q = np.roll(P, -1, 0)
    k = P[:, 0] * Q[:, 1] - Q[:, 0] * P[:, 1]
    return tuple(((P + Q) * k[:, None]).sum(0) / (3 * k.sum()) + fallback) if abs(k.sum()) > 1 else fallback


# ---- 房屋佔用範圍(0.5 公尺點陣),用來判斷哪一面臨街 ----
CELL = 0.5
LOW = AREA.min(0) - 60
SIZE = ((AREA.max(0) + 60 - LOW) / CELL).astype(int)
mask = Image.new("1", tuple(SIZE.tolist()))
draw = ImageDraw.Draw(mask)
for lot in DATA["lots"]:
    draw.polygon([tuple(((np.array(p) - LOW) / CELL).tolist()) for p in lot["p"]], fill=1)
FULL = np.asarray(mask)


def built(points):
    k = np.clip(((np.atleast_2d(points) - LOW) / CELL).astype(int), 0, SIZE - 1)
    return FULL[k[:, 1], k[:, 0]]


# ---- 街道:沿中線量兩側房屋間距 ----
ROAD = []                                        # (起點, 終點, 寬, 貼圖, 名稱)
STYLE = {"中正路": ("道路", 11.0), "公明街": ("廣場磚", 7.0), "中正路5巷": ("廣場磚", 5.5)}


def lane(road):
    P = np.array(road["p"], float)
    texture, widest = STYLE.get(road["n"], ("巷道", 5.0))
    default = {"道路": 8.0, "廣場磚": 5.0}.get(texture, 3.4)
    points = [P[0]]
    for a, b in zip(P, P[1:]):
        n = max(1, math.ceil(np.hypot(*(b - a)) / 8))
        points += [a + (b - a) * i / n for i in range(1, n + 1)]
    points = np.array(points)
    direction = np.gradient(points, axis=0)
    direction /= np.maximum(np.hypot(*direction.T), 1e-6)[:, None]
    side = np.c_[-direction[:, 1], direction[:, 0]]
    reach = np.arange(0, 9, 0.25)
    shift, width = [], []
    for p, s in zip(points, side):
        gap = []
        for sign in (-1, 1):
            hit = built(p + sign * s * reach[:, None])
            gap.append(reach[hit.argmax()] if hit.any() else None)
        if gap[0] is None and gap[1] is None:
            shift.append(0), width.append(default)
        elif gap[0] is None or gap[1] is None:   # 一側是空地:靠房屋那側貼齊
            near, sign = (gap[1], 1) if gap[0] is None else (gap[0], -1)
            shift.append(sign * (near - default / 2 - 0.3) if near < default / 2 + 0.3 else 0), width.append(default)
        else:
            shift.append((gap[1] - gap[0]) / 2), width.append(np.clip(gap[0] + gap[1] - 0.4, 2.2, widest))
    smooth = lambda v: np.convolve(np.pad(v, 1, "edge"), (0.25, 0.5, 0.25), "valid")
    middle = points + side * smooth(np.array(shift, float))[:, None]
    width = smooth(np.array(width, float))
    for i in range(len(middle) - 1):
        c = (middle[i] + middle[i + 1]) / 2
        if inside(c, AREA)[0] and np.hypot(*(middle[i + 1] - middle[i])) > 0.3:
            ROAD.append((middle[i], middle[i + 1], float(width[i] + width[i + 1]) / 2, texture, road["n"]))


for road in DATA["roads"]:
    if road["k"] != "pedestrian" or road["n"] != "淡水老街廣場":
        lane(road)
order = {"巷道": 0, "廣場磚": 1, "道路": 2}
ROAD.sort(key=lambda r: order[r[3]])
lines = {}


def emit(texture, text):
    lines.setdefault(texture, []).append(text + " 沿線/%s" % texture)


for i, (a, b, w, texture, _) in enumerate(ROAD):
    ga, gb = G(a)[0], G(b)[0]
    length = math.hypot(*(b - a))
    run = math.hypot(length, gb - ga)
    m = (a + b) / 2
    top = -0.17 + 0.012 * order[texture]
    emit(texture + ".png", "building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f .4" % (
        m[0], (ga + gb) / 2 + top - 0.4, m[1], math.degrees(math.atan2(gb - ga, length)),
        math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])), w, run + 0.35))
    repeat = ("%.2f %.2f" % (4 * max(1, round(w / 4)), 3 * run / 4)) if texture == "廣場磚" else "4 %.2f" % (3 * run / 9)
    lines[texture + ".png"][-1] += " 0 %.2f 0 2 %s" % (i * 0.37 % 1, repeat)

# ---- 房屋 ----
WALLROOF, FRONT = "老街_牆頂.png", "老街_立面.png"
US = 0.5 * 0.96                                  # 一欄占貼圖 1/8,兩側各留一點避免滲到隔壁
column = lambda c: num((c % 8) / 8 + 0.0025 - 0.25 * US, 4)
count = dict(戶=0, 牆=0, 立面=0)
for index, lot in enumerate(DATA["lots"]):
    parts = split(lot["p"])
    if not parts:
        continue
    count["戶"] += 1
    P = np.array(lot["p"], float)
    g = G(np.vstack([P, P.mean(0)]))
    base, low = float(g[-1] + g.max()) / 2, float(g.min())
    h, floors = lot["h"], max(1, min(10, lot["n"]))
    look = (index * 5 + int(P[0, 0])) % 8
    roof = int(np.abs(np.array(ROOFS) - lot["c"]).sum(1).argmin())
    for x, z, w, d, ry in parts:
        count["牆"] += 1
        foot = low - base - 0.9
        r = math.radians(ry)
        ax, az = np.array([math.cos(r), -math.sin(r)]), np.array([math.sin(r), math.cos(r)])
        c = np.array([x, z])
        place = "%.2f %%.2f %.2f 0 %.1f 0" % (x, z, ry % 360)
        emit(WALLROOF, ("building " + place + " %.2f %.2f %.2f") % (base + foot, w, d, h - foot - 0.4))
        lines[WALLROOF][-1] += " %s -.49 0 2 %.3f 1.45" % (column(look), US)
        emit(WALLROOF, ("building " + place + " %.2f %.2f .45") % (base + h - 0.4, w + 0.1, d + 0.1))
        lines[WALLROOF][-1] += " %s .505 0 2 %.3f 1.48" % (column(roof), US)
        for normal, along, half, span, turn in ((az, ax, d / 2, w, 0), (-az, ax, d / 2, w, 180), (ax, az, w / 2, d, 90), (-ax, az, w / 2, d, 270)):
            t = np.linspace(-0.42, 0.42, 7)[:, None] * span * along
            if min((~built(c + normal * (half + out) + t)).mean() for out in (1.2, 2.2, 3.0)) < 0.7:
                continue                         # 前方 3 公尺內有別的房屋,不算臨街
            n = max(1, round(span / 5.5))
            for i in range(n):
                q = c + normal * (half + 0.01) + along * span * ((i + 0.5) / n - 0.5)
                count["立面"] += 1
                emit(FRONT, "building %.2f %.2f %.2f 0 %.1f 0 %.2f .1 %.2f" % (q[0], base - 0.35, q[1], (ry + turn) % 360, span / n, h))
                rows = floors / 10
                lines[FRONT][-1] += " %s %s 0 2 %.3f %.3f" % (column(look + 3 * i), num(0.002 - rows, 4), US, rows * 0.995 / 0.33)

# ---- 地面:5 公尺格,道路下方壓低 ----
STEP = 5.0
x0, z0 = np.floor(AREA.min(0) / STEP) * STEP
gx, gz = np.meshgrid(np.arange(x0, AREA[:, 0].max() + STEP, STEP), np.arange(z0, AREA[:, 1].max() + STEP, STEP))
grid = np.c_[gx.ravel(), gz.ravel()]
height = G(grid) - 0.27
allowed = np.zeros(len(grid), bool)              # 只鋪街區:房屋與街道旁、老街廣場,以及夾在中間的空地
near_lot = cKDTree(np.vstack([np.linspace(a, b, max(2, int(np.hypot(*(np.array(b) - a)) / 2)))
                              for lot in DATA["lots"] for a, b in zip(lot["p"], lot["p"][1:] + lot["p"][:1])]))
allowed |= near_lot.query(grid)[0] < 5
for road in DATA["roads"]:
    if road["n"] == "淡水老街廣場":
        allowed |= inside(grid, np.array(road["p"], float))
old = []                                         # 既有道路也要讓出來
for text in open("道路_北投至淡水.txt", encoding="utf-8"):
    t = text.split()
    if text.startswith("building") and t[9] == "0.4" and float(t[7]) > 3 and np.abs(np.array([float(t[1]), float(t[3])]) - AREA.mean(0)).max() < 420:
        r, half = math.radians(float(t[5])), float(t[8]) / 2
        e = np.array([math.sin(r), math.cos(r)]) * half
        c = np.array([float(t[1]), float(t[3])])
        old.append((c - e, c + e, float(t[7]), None, None))
for a, b, w, *_ in ROAD + old:
    d = b - a
    u = np.clip(((grid - a) @ d) / max(d @ d, 1e-6), 0, 1)
    q = a + u[:, None] * d
    k = np.hypot(*(grid - q).T) < w / 2 + 4.5
    if k.any():
        height[k] = np.minimum(height[k], G(q[k]) - 0.27)
    allowed |= np.hypot(*(grid - q).T) < w / 2 + (0 if _[1] == "中正路5巷" else 3)
allowed = binary_closing(np.pad(allowed.reshape(gx.shape), 12), np.ones((3, 3)), 6)[12:-12, 12:-12].ravel()
height[~allowed] = np.nan
rows = height.reshape(gx.shape)
write = lambda f, L: open(f, "w", encoding="utf-8", newline="").write("\n".join(L) + "\n")
write(HEIGHT, ["#淡水老街地面高度(公尺),由 tools/scene_gen/laojie.py 產生", num(STEP)] + [" ".join("-" if np.isnan(v) else num(v) for v in row) for row in rows])

# ---- 刪掉 房屋_北投至淡水.txt 裡同範圍的舊房屋(一棟的各物件相連,以第一個物件判斷) ----
HOUSES = "房屋_北投至淡水.txt"
keep, block, dropped = [], [], 0


def flush():
    global dropped
    items = [l.split() for l in block if l.startswith(("building", "gableroof", "flexroof"))]
    if items and inside((float(items[0][1]), float(items[0][3])), AREA)[0]:
        dropped += 1
        while keep and keep[-1].startswith("#") and not keep[-1].startswith(("#已", "#資料", "#北投", "#示意")):
            keep.pop()                           # 屋名
    else:
        keep.extend(block)
    block.clear()


for text in open(HOUSES, encoding="utf-8").read().splitlines():
    if text.startswith("#") and block and any(not l.startswith("#") for l in block):
        flush()
    block.append(text)
flush()
write(HOUSES, keep)

# ---- 拿掉長在新房屋裡的舊樹 ----
cut = 0
for name in ("地形_紅樹林.txt", "地形_紅樹林_輕軌版.txt"):
    source = open(name, encoding="utf-8").read().splitlines()
    kept = [l for l in source if not (l.startswith("tree") and inside([float(v) for v in l.split()[1:4:2]], AREA)[0]
                                      and built([float(v) for v in l.split()[1:4:2]])[0])]
    cut += len(source) - len(kept)
    if len(kept) < len(source):
        write(name, kept)

O = ["#淡水老街(世界座標子場景):中正路、公明街到河邊的房屋與巷道,由 tools/scene_gen/laojie.py 產生",
     "#房屋位置與高度取自國土測繪中心三維建物模型,街道 © OpenStreetMap contributors (ODbL);立面與招牌是示意",
     "terrain %s %g 0 %g 沿線/市區地面.png 16" % (HEIGHT, x0, z0)]
for texture in ("巷道.png", "廣場磚.png", "道路.png", WALLROOF, FRONT):
    O += ["#" + texture] + lines.get(texture, [])
write(OUT, O)
textures()
scene = open("scene.txt", encoding="utf-8").read()
line = "import " + OUT + ANCHOR
if line not in scene:
    key = "import " + HOUSES + ANCHOR
    assert scene.count(key) == 1
    open("scene.txt", "w", encoding="utf-8", newline="").write(scene.replace(key, key + "\n" + line))
print(count, "街道段", len(ROAD), "物件", sum(map(len, lines.values())), "刪除舊房屋", dropped, "舊樹", cut, "地面格", int(np.isfinite(rows).sum()))
