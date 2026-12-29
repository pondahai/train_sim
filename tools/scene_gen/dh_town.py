"""街景_竿蓁林至淡金鄧公.txt、街景_淡金鄧公至淡水行政中心.txt、街景_淡水行政中心至崁頂.txt:淡海輕軌兩旁的淡金路、濱海路、沙崙路、巷道、橋、溪流、房屋、樹、路燈與車輛。

參數:第幾段(預設 1,分段見 dh.py 的 SECTIONS)。第 1 段里程 690 到 2200,第 2 段到 5110(高架橋落到平面處),第 3 段是平面段,到崁頂站。
房屋輪廓在 dh_map.json 到 dh_map_3.json(國土測繪中心,dh_map.py 產生),巷道、溪流與有樓層資料的房屋在 dh_osm.json 到 dh_osm_3.json(OSM);
再帶一個 Overpass JSON 檔作參數可重新擷取該段的 OSM 資料。未標樓層的房屋依位置與面積估計,車輛、路燈、樹的位置是示意。
先跑 dh.py。與淡水線共用的房屋、道路已經有的地方不重複畫。
"""
import json
import math
import os
import sys
import zlib

import numpy as np
from scipy.spatial import cKDTree

import dh
from dh import PLAIN, SP, SURFACE, WALL, beam, gap, off, road
from osm_buildings import latlon_to_en, min_area_rect, polygon_area

SECTION = int(sys.argv[1]) if len(sys.argv) > 1 else 1
OUT_FILE = dh.SECTIONS[SECTION]["out"]
FIRST, LAST = dh.SECTIONS[SECTION]["first"], dh.SECTIONS[SECTION]["last"]   # 主要道路起訖;722 以前由 道路_北投至淡水.txt 提供
SEAMED = 640.0 if SECTION == 1 else FIRST + 30     # 巷道、房屋、樹從這個里程開始
SIDE = 280.0
NORTH, LEVEL = SECTION > 1, SECTION >= 3                    # 淡金鄧公以北;平面段
LANE = dh.LEVEL_WIDTH if LEVEL else dh.ROAD_WIDTH          # 單側車道寬
WIDTH = {"secondary": 9, "tertiary": 8, "residential": 6, "unclassified": 6, "service": 4}
if NORTH:
    WIDTH.update({"primary": 9, "tertiary": 9, "primary_link": 6, "secondary_link": 6, "tertiary_link": 6})
rng = np.random.default_rng(22 + SECTION)


def extract(path):
    """由 Overpass 結果取出樣板段的巷道與房屋"""
    def world(p):
        e, n = latlon_to_en(p["lat"], p["lon"], 25.1343073, 121.4965158)
        return [round(2177.5 - e, 1), round(7577.7 + n, 1)]
    roads, houses, water, rails, sites = [], [], [], [], []
    for e in json.load(open(path, encoding="utf-8"))["elements"]:
        t = e.get("tags", {})
        shape = [world(p) for p in e.get("geometry") or [] if p]
        if len(shape) < 2:
            continue
        d, i = dh.OUT_TREE.query(shape)
        if not ((d < SIDE + 40) & (dh.OUT[i, 0] > FIRST - 162) & (dh.OUT[i, 0] < LAST + 60)).any():
            continue
        if t.get("highway") in WIDTH and not t.get("tunnel"):
            roads.append({"id": e["id"], "kind": t["highway"], "name": t.get("name", ""), "line": shape})
        elif t.get("building") and t["building"] not in ("train_station", "transportation", "construction", "roof"):
            houses.append({"id": e["id"], "kind": t["building"], "name": t.get("name", ""), "levels": t.get("building:levels", ""), "ring": shape})
        elif t.get("waterway") in ("river", "stream") and NORTH:
            water.append({"name": t.get("name", ""), "line": shape})
        elif LEVEL and t.get("railway") == "light_rail" and t.get("bridge") != "viaduct":
            rails.append(shape)
        elif LEVEL and t.get("landuse") == "construction" and d.min() < 60:
            sites.append({"name": t.get("name", ""), "ring": shape})
    data = {"source": "© OpenStreetMap contributors (ODbL)", "roads": roads, "houses": houses}
    if NORTH:
        data["water"] = water
    if LEVEL:
        data.update(rails=rails, sites=sites)
    with open(SP + "/" + dh.SECTIONS[SECTION]["osm"], "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("道路", len(roads), "房屋", len(houses))


if len(sys.argv) > 2:
    extract(sys.argv[2])
OSM = json.load(open(SP + "/" + dh.SECTIONS[SECTION]["osm"], encoding="utf-8"))
MAP = json.load(open(SP + "/" + dh.SECTIONS[SECTION]["map"], encoding="utf-8"))

# --- 地面高 ---
_HEIGHT, _ = dh.heights()


def ground_at(x, z):
    return dh.bilinear(dh.GRID_X[0], dh.GRID_Z[0], dh.CELL, _HEIGHT, np.asarray(x, float), np.asarray(z, float))


ANY_WATER = cKDTree(np.vstack([line for line, _, _ in dh.streams()])) if NORTH else None


def nearest(p):
    d, i = dh.OUT_TREE.query(p)
    return d, dh.OUT[i, 0]


# --- 矩形工具:(x, z, 寬, 深, 角度),角度與 building 的 ry 相同 ---
def in_depot(p, grow=0.0):
    """淡海機廠範圍內的東西由 dh_dep.py 產生,濱海沙崙以西的由藍海線的程式產生"""
    return SECTION == 3 and (bool(dh.depot_distance(p)[0] <= grow) or p[0] > dh.BLUE_X - 12)


def corners(x, z, w, d, ry, grow=0.0):
    r = math.radians(ry)
    w, d = w / 2 + grow, d / 2 + grow
    return np.array([(x + a * math.cos(r) + b * math.sin(r), z - a * math.sin(r) + b * math.cos(r))
                     for a, b in ((-w, -d), (-w, d), (w, d), (w, -d))])


def crosses(a, b):
    for p in (a, b):
        for i in range(2):
            e = p[i + 1] - p[i]
            u, v = a @ (-e[1], e[0]), b @ (-e[1], e[0])
            if u.max() <= v.min() or v.max() <= u.min():
                return False
    return True


class Boxes:
    """已經有東西的矩形,查有沒有重疊"""

    def __init__(self):
        self.items, self.cells = [], {}

    def keys(self, c):
        (x0, z0), (x1, z1) = c.min(0) // 40, c.max(0) // 40
        return [(i, j) for i in range(int(x0), int(x1) + 1) for j in range(int(z0), int(z1) + 1)]

    def add(self, c):
        for k in self.keys(c):
            self.cells.setdefault(k, []).append(len(self.items))
        self.items.append(c)

    def hit(self, c):
        return any(crosses(c, self.items[i]) for i in {i for k in self.keys(c) for i in self.cells.get(k, ())})


SOLID, PAVED = Boxes(), Boxes()                  # 房屋等高出地面的東西、路面


def load_existing():
    """淡水線共用檔裡、樣板段附近已經有的房屋與路面"""
    names = ["沿線_北投至淡水", "道路_北投至淡水", "房屋_北投至淡水", "輕軌站_竿蓁林", "輕軌站_淡金鄧公"]
    if NORTH:
        names = ["街景_竿蓁林至淡金鄧公", "輕軌站_淡江大學", "輕軌站_淡金北新", "輕軌站_新市一路", "輕軌站_淡水行政中心"]
    if SECTION == 4:
        names = []                                               # 藍海線,見 bc_town.py
    elif LEVEL:
        names = ["街景_淡金鄧公至淡水行政中心", "輕軌站_濱海義山", "輕軌站_濱海沙崙", "輕軌站_淡海新市鎮", "輕軌站_崁頂"]
    for name in names:
        for line in open(name + ".txt", encoding="utf-8"):
            t = line.split()
            if not t or t[0] != "building":
                continue
            x, z, ry, w, d, h = (float(t[i]) for i in (1, 3, 5, 7, 8, 9))
            distance, s = nearest((x, z))
            if distance > SIDE + 60 or s < FIRST - 222:
                continue
            if name.startswith(("道路", "街景")) and w > 3 and h == 0.4:
                PAVED.add(corners(x, z, w, d, ry))
            elif h > 2 and w > 1.5 and not name.startswith("道路"):
                SOLID.add(corners(x, z, w, d, ry, 0.5))


# --- 淡金路 ---
def lanes():
    """兩側車道中心的側移(里程的函數):中位數去雜點再平滑,並讓開橋面中央"""
    if LEVEL:
        return {name: lambda a, i=i: dh.level_lanes(a)[i] for i, name in enumerate(("east", "west"))}
    if NORTH:
        return {name: lambda a, i=i: float(np.interp(a, dh.LANES[:, 0], dh.LANES[:, i])) for name, i in (("east", 1), ("west", 2))}
    result = {}
    for name, sign in (("east", -1), ("west", 1)):
        s, v = np.array(MAP["roads"][name]).T
        half = np.array([sign * (x - gap(q) / 2) for q, x in zip(s, v)])          # 離兩軌中線
        q = np.arange(FIRST - 40, LAST + 41, 10.0)
        smooth = np.array([np.median(half[np.abs(s - a) <= 45]) if (np.abs(s - a) <= 45).any() else np.nan for a in q])
        smooth = np.interp(q, q[~np.isnan(smooth)], smooth[~np.isnan(smooth)])
        smooth = np.convolve(np.pad(np.clip(smooth, 9.0, 13.5), 3, "edge"), np.ones(7) / 7, "valid")
        result[name] = lambda a, q=q, w=smooth, sign=sign: gap(a) / 2 + sign * float(np.interp(a, q, w))
    return result


LANES = lanes()


JUNCTIONS = dh.LEVEL_JUNCTIONS if LEVEL else ((726, 748),) if SECTION == 1 else ((2640, 2692), (3284, 3326), (3792, 3816), (4418, 4552), (4766, 4802), (5100, 5130))   # 路口,中央分隔島留空
CANAL = 4549.0, 4685.0                           # 公司田溪緊貼輕軌東側的里程
FORK = (6070.0, 6146.0) if LEVEL else (4455.0, 4545.0)                            # 淡金路與濱海路的分岔:路面由 side_roads 依 OSM 畫;平面段是濱海路與沙崙路的大路口,由 crossroads 畫


def bridge_piers(rows, s, y):
    """金龍橋的橋墩;輕軌橋墩在同一排"""
    for left in (LANES["east"](s), LANES["west"](s)):
        p = off(s, left)
        low = float(ground_at(*p)) - 1.5
        if y - low < 5:
            continue
        beam(rows, off(s - 0.8, left), off(s + 0.8, left), low, low, 3.0, y - 2.6 - low, WALL)
        beam(rows, off(s - 0.9, left), off(s + 0.9, left), y - 2.7, y - 2.7, LANE + 1.5, 1.0, WALL)


def main_road(rows):
    rows.append(("#淡金路", "#淡金路、濱海路", "#濱海路、沙崙路")[SECTION - 1])
    for s in np.arange(FIRST, LAST, 10.0):
        e = min(s + 10, LAST)
        y0, y1 = float(road(s)), float(road(e))
        over = NORTH and dh.valley(s + 5) > 0.02
        if NORTH and FORK[0] <= s < FORK[1]:
            continue
        if over and s % 30 == 0:
            bridge_piers(rows, s, y0)
        for name, sign in (("east", -1), ("west", 1)):
            a, b = LANES[name](s), LANES[name](e)
            p, q = off(s, a), off(e, b)
            beam(rows, p, q, y0 - 0.4, y1 - 0.4, LANE, 0.4, "沿線/道路_單向2.png", "0 0 0 2 4 3.33")
            PAVED.add(corners(*((p + q) / 2), LANE, 10, math.degrees(math.atan2(*(q - p)))))
            if over:                                             # 橋梁與護欄
                beam(rows, p, q, y0 - 1.7, y1 - 1.7, LANE + 4.2, 1.3, WALL)
                rail = sign * (LANE / 2 + 2.2)
                beam(rows, off(s, a + rail), off(e, b + rail), y0 - 0.5, y1 - 0.5, 0.25, 1.5, WALL)
            elif NORTH and min(float(ground_at(*c)) for c in (p, q)) < min(y0, y1) - 1.0:   # 跨溪的短橋與路堤
                low = min(float(ground_at(*c)) for c in (p, q)) - 0.5
                if ANY_WATER is not None and ANY_WATER.query((p + q) / 2)[0] < 9:
                    beam(rows, p, q, y0 - 1.3, y1 - 1.3, LANE + 3, 0.9, WALL)
                else:
                    beam(rows, p, q, low, low, LANE + 3, min(y0, y1) - 0.4 - low, WALL)
            if NORTH and any(k < s + 5 < g for k, g in JUNCTIONS):
                continue                                         # 路口不鋪人行道
            walk = sign * (LANE / 2 + 1.1)
            beam(rows, off(s, a + walk), off(e, b + walk), y0 - 0.4, y1 - 0.4, 2.2, 0.52, "沿線/廣場磚.png", "0 0 0 2 4 15")
        if LEVEL:
            continue
        crossing = any(a < s + 5 < b for a, b in JUNCTIONS)
        if NORTH and crossing:                            # 路口中央鋪柏油
            u, v = [(LANES["east"](q) + LANES["west"](q)) / 2 for q in (s, e)]
            beam(rows, off(s, u), off(e, v), y0 - 0.41, y1 - 0.41, LANES["west"](s) - LANES["east"](s) - LANE + 0.6, 0.4, "沿線/素面黑.png", PLAIN)
        if not any(a < s < b for a, b in JUNCTIONS) and not (NORTH and crossing) and LANES["west"](s) - LANES["east"](s) > LANE + 1.5:
            a = [LANES[k](s) - g * (LANE / 2 + 0.3) for k, g in (("east", -1), ("west", 1))]
            b = [LANES[k](e) - g * (LANE / 2 + 0.3) for k, g in (("east", -1), ("west", 1))]
            if over:
                beam(rows, off(s, sum(a) / 2), off(e, sum(b) / 2), y0 - 0.4, y1 - 0.4, a[1] - a[0], 0.7, WALL)
                continue
            if NORTH and CANAL[0] < s < CANAL[1]:         # 輕軌東側是公司田溪的河道:只留橋下的草地,兩岸砌牆
                shore = [(off(s, k), off(e, k)) for k in (-3.2, a[0] + 0.3)]
                for p, q in shore:
                    low = min(float(ground_at(*c)) for c in (p, q)) - 4
                    beam(rows, p, q, low, low, 0.5, min(y0, y1) + 0.5 - low, WALL)
                a[0] = b[0] = -3.2
            if NORTH and dh.lift(e) < 1.8:                       # 橋已降到地面:草皮只鋪在路基外側,不蓋住鋼軌
                g, h = gap(s), gap(e)
                for u, v in (((a[0], -2.0), (b[0], -2.0)), ((g + 2.0, a[1]), (h + 2.0, b[1]))):
                    if min(u[1] - u[0], v[1] - v[0]) > 0.2:
                        beam(rows, off(s, sum(u) / 2), off(e, sum(v) / 2), y0 - 0.4, y1 - 0.4, (u[1] - u[0] + v[1] - v[0]) / 2, 0.58, "沿線/草地.png", "0 0 0 2 2 3")
                continue
            beam(rows, off(s, sum(a) / 2), off(e, sum(b) / 2), y0 - 0.4, y1 - 0.4, a[1] - a[0], 0.58, "沿線/草地.png", "0 0 0 2 2 3")
            if dh.lift(s) < 4.5:                                 # 輕軌降到平面,分隔島不種矮樹
                continue
            for x, y in zip(a, b):
                side = 1 if x < sum(a) / 2 else -1
                beam(rows, off(s, x + side * 0.6), off(e, y + side * 0.6), y0 + 0.1, y1 + 0.1, 0.05, 0.9, "沿線/灌木帶.png", "%.2f 0 0 2 12 3" % rng.random())


def level_textures():
    """平面段用的貼圖:黃色鋪面、綠底白條穿越道、黃黑緣石、號誌、機房等"""
    noise = np.random.default_rng(3)
    i, j = np.mgrid[0:128, 0:128]
    save = lambda image, name: dh.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/%s.png" % name)
    save(np.array((226, 184, 92.0)) + noise.normal(0, 5, (128, 128, 1)) + np.kron(noise.normal(0, 6, (16, 16)), np.ones((8, 8)))[..., None], "黃色鋪面")
    save(np.where((i % 64 < 32)[..., None], (226, 226, 220.0), (72, 148, 142.0)), "穿越道_綠")
    save(np.where(((i + j) % 64 < 32)[..., None], (232, 184, 40.0), (40, 40, 42.0)), "黃黑緣石")
    save(np.where(((i + j) % 32 < 14)[..., None], (214, 178, 92.0), noise.normal(0, 4, (128, 128, 1)) + (74, 74, 76)), "黃槽化線")
    save(np.broadcast_to((112, 184, 214.0), (16, 16, 3)), "輕軌淺藍")
    image = dh.Image.new("RGB", (256, 64), (24, 26, 28))
    draw = dh.ImageDraw.Draw(image)
    for x, color in ((40, (236, 52, 44)), (98, (78, 66, 26)), (156, (26, 66, 44)), (214, (26, 66, 44))):
        draw.ellipse((x - 23, 9, x + 23, 55), fill=color)
    image.save("textures/沿線/路口號誌.png")
    image = dh.Image.new("RGB", (64, 128), (22, 24, 26))         # 輕軌號誌:橫條是停、三角是出發
    draw = dh.ImageDraw.Draw(image)
    draw.rounded_rectangle((12, 26, 52, 38), 4, fill=(240, 240, 236))
    draw.polygon([(32, 72), (18, 98), (46, 98)], fill=(66, 68, 70))
    image.save("textures/沿線/輕軌號誌.png")
    image = dh.Image.new("RGBA", (128, 128), (0, 0, 0, 0))       # 菱形限速牌
    draw = dh.ImageDraw.Draw(image)
    draw.polygon([(64, 2), (126, 64), (64, 126), (2, 64)], fill=(30, 32, 34, 255))
    draw.polygon([(64, 9), (119, 64), (64, 119), (9, 64)], fill=(244, 244, 240, 255))
    draw.text((64, 64), "10", font=dh.ImageFont.truetype("arialbd.ttf", 54), fill=(24, 26, 28, 255), anchor="mm")
    image.save("textures/沿線/輕軌限速10.png")
    image = dh.Image.new("RGB", (256, 160), (206, 210, 208))     # 機房外牆:一張寬 5.5 公尺
    draw = dh.ImageDraw.Draw(image)
    draw.rectangle((0, 140, 255, 159), fill=(168, 170, 166))
    draw.rectangle((28, 52, 74, 140), fill=(178, 186, 186), outline=(126, 132, 132), width=2)
    draw.rectangle((128, 40, 206, 84), fill=(150, 156, 156))
    for y in range(44, 84, 6):
        draw.line((130, y, 204, y), fill=(196, 200, 200), width=2)
    draw.line((250, 0, 250, 140), fill=(184, 188, 186), width=2)
    image.save("textures/沿線/輕軌機房.png")


def reach(k, way):
    """路口在里程 k 這一端(way 是離開路口的方向),連同外側的行人穿越道一共到哪裡"""
    ends = [k] + [q + way * 1.8 for q, _ in dh.CROSSWALKS if -6 < (q - k) * way < 14]
    return max(ends) if way > 0 else min(ends)


# 兩軌之間的樹:(起, 訖, 間距, 最矮, 最高),依航照與前方展望影片
ISLAND_TREES = ((5485, 5715, 9, 3.2, 4.2), (5748, 5932, 8, 3.2, 4.4), (6240, 6250, 6, 4.5, 5.5), (6262, 6284, 5, 5, 6.2), (6310, 6402, 5, 5, 6.5),
                (6520, 6640, 9, 4, 5.2), (6785, 6960, 12, 3.5, 4.8))


def level_median(rows):
    """平面段的軌道帶:兩軌之間的綠帶與兩旁的草地、緣石;路口鋪黃色鋪面與行人穿越道,旁邊立號誌"""
    rows.append("#軌道帶與平交路口")
    walks = [(q - 1.6, q + 1.6) for q, _ in dh.CROSSWALKS]
    cuts = sorted({FIRST, LAST, *(k for pair in (*JUNCTIONS, *walks) for k in pair if FIRST < k < LAST), *(k for r in ("V08", "V09", "V10", "V11") for k in dh.DETAILED[r])})
    yt = dh.yt
    def strip(s, e, a, b, y, high, texture, uv):
        """a、b 是 (右緣, 左緣) 在里程 s、e 的側移"""
        if min(a[1] - a[0], b[1] - b[0]) > 0.1:
            beam(rows, off(s, sum(a) / 2), off(e, sum(b) / 2), yt(s) + y, yt(e) + y, (a[1] - a[0] + b[1] - b[0]) / 2, high, texture, uv)
    ends = [reach(k, way) for pair in JUNCTIONS for k, way in zip(pair, (-1, 1))]
    for first, last in zip(cuts, cuts[1:]):
        inside = lambda pairs: any(k <= first + 0.1 and last - 0.1 <= e for k, e in pairs)
        crossing, walk, stop = inside(JUNCTIONS), inside(walks), inside(dh.DETAILED.values())
        steps = [first]
        while steps[-1] < last - 0.1:
            steps.append(min(last, (math.floor(steps[-1] / 5 + 0.01) + 1) * 5))
        for s, e in zip(steps, steps[1:]):
            edge = lambda q: (LANES["east"](q) + LANE / 2, LANES["west"](q) - LANE / 2)
            a, b, g, h = edge(s), edge(e), gap(s), gap(e)
            if crossing and FORK[0] - 0.1 < s < FORK[1] - 0.1:
                continue                                         # 由 crossroads 畫
            if crossing or walk:
                whole = (a[0] - 0.1, a[1] + 0.1), (b[0] - 0.1, b[1] + 0.1)
                strip(s, e, *whole, -0.3, (0.3 if crossing else 0.29) + SURFACE, "沿線/黃色鋪面.png" if crossing else "沿線/素面黑.png",
                      "0 0 0 2 %.1f %.2f" % (a[1] - a[0], 3 * (e - s) / 4))
                continue
            for u, v in (((a[0] + 0.25, -1.43), (b[0] + 0.25, -1.43)), ((g + 1.43, a[1] - 0.25), (h + 1.43, b[1] - 0.25))):
                strip(s, e, u, v, -0.4, 0.51, "沿線/草地.png", "0 0 0 2 2 3")
            for u, v in ((a[0], b[0]), (a[1] - 0.25, b[1] - 0.25)):
                strip(s, e, (u, u + 0.25), (v, v + 0.25), -0.4, 0.4 + SURFACE + 0.15, WALL, PLAIN)
            if s > FORK[1] and e <= dh.DETAILED["V11"][0] + 0.1:   # 車道內緣的黃色槽化線
                for u, v in (((a[0] - 3.0, a[0]), (b[0] - 3.0, b[0])), ((a[1], a[1] + 3.0), (b[1], b[1] + 3.0))):
                    strip(s, e, u, v, SURFACE - 0.1, 0.115, "沿線/黃槽化線.png", "0 0 0 2 4 %.2f" % (3 * (e - s) / 3.0))
            if not stop:                                         # 兩軌之間:緣石圍起來的綠帶,靠路口處漆黃黑
                strip(s, e, (1.43, 1.75), (1.43, 1.75), -0.4, 0.51, "沿線/草地.png", "0 0 0 2 2 3")
                strip(s, e, (g - 1.75, g - 1.43), (h - 1.75, h - 1.43), -0.4, 0.51, "沿線/草地.png", "0 0 0 2 2 3")
                near = min(abs((s + e) / 2 - k) for k in ends) < 11
                for u, v in ((1.75, 1.75), (g - 1.95, h - 1.95)):
                    if near:                                     # 側面沿 u、頂面沿 v 重複,分成兩塊才不會拉長
                        strip(s, e, (u, u + 0.2), (v, v + 0.2), -0.4, 0.4 + SURFACE + 0.15, "沿線/黃黑緣石.png", "0 0 0 2 %.2f 3" % (4 * (e - s) / 0.9))
                        strip(s, e, (u, u + 0.2), (v, v + 0.2), SURFACE + 0.14, 0.03, "沿線/黃黑緣石.png", "0 0 0 2 1 %.2f" % (3 * (e - s) / 0.9))
                    else:
                        strip(s, e, (u, u + 0.2), (v, v + 0.2), -0.4, 0.4 + SURFACE + 0.17, WALL, PLAIN)
                strip(s, e, (1.95, g - 1.95), (1.95, h - 1.95), -0.4, 0.62, "沿線/草地.png", "0 0 0 2 2 3")
            middle = (s + e) / 2
            if stop:                                             # 拱架腳邊的矮樹籬
                hedge = [(-2.75, -2.75), (g + 2.75, h + 2.75)]
            elif g > 6.5 and not dh.EQUIPMENT[0] < middle < dh.EQUIPMENT[1] and not any(k - 3 < middle < q for k, q, *_ in ISLAND_TREES if k > 6200) \
                    and (int(s // 5) % 6 < 3 or near):
                hedge = [(g / 2 - 1.0, h / 2 - 1.0), (g / 2 + 1.0, h / 2 + 1.0)]
            else:
                hedge = []
            for u, v in hedge:
                strip(s, e, (u - 0.1, u + 0.1), (v - 0.1, v + 0.1), 0.08, 0.7, "沿線/灌木帶.png", "%.2f 0 0 2 8 3" % rng.random())
    for q, whole in dh.CROSSWALKS:
        a, b, y = LANES["east"](q) - LANE / 2, LANES["west"](q) + LANE / 2, yt(q) + SURFACE
        for u, v in ((a, b),) if whole else ((a, a + LANE), (b - LANE, b)):
            beam(rows, off(q, u), off(q, v), y - 0.2, y - 0.2, 3.0, 0.217, "沿線/穿越道_綠.png", "0 0 0 2 4 %.1f" % (3 * (v - u) / 1.8))
    for k, e in JUNCTIONS:
        for k, way in ((k, -1), (e, 1)):
            s = reach(k, way)
            if s < FIRST + 0.5 or s > LAST - 5:
                continue
            a, b, g = LANES["east"](s), LANES["west"](s), gap(s)
            for q in {k, s}:                                     # 綠帶端頭
                if q < FIRST + 0.5 or any(abs(q + way * 0.15 - w) < 1.6 for w, _ in dh.CROSSWALKS):
                    continue
                for u, v in ((a + LANE / 2, a + LANE / 2 + 1.0), (1.75, g - 1.75), (b - LANE / 2 - 1.0, b - LANE / 2)):
                    u, v = (u, min(v, -1.8)) if u < 0 else (max(u, g + 1.8), v) if v > g else (u, v)
                    if v - u > 0.2:
                        beam(rows, off(q + way * 0.15, u), off(q + way * 0.15, v), yt(q) - 0.4, yt(q) - 0.4, 0.3, 0.72, "沿線/黃黑緣石.png", "0 0 0 2 %.1f 3" % (4 * (v - u) / 0.9))
                        beam(rows, off(q + way * 0.15, u), off(q + way * 0.15, v), yt(q) + 0.31, yt(q) + 0.31, 0.3, 0.03, "沿線/黃黑緣石.png", "0 0 0 2 1 %.1f" % (3 * (v - u) / 0.9))
            # 號誌立在離開路口那一側的人行道,燈面朝來車
            lane = a if way > 0 else b
            out = -1 if way > 0 else 1
            foot = lane + out * (LANE / 2 + 0.8)
            m, s0 = off(s + way * 1.5, foot), s + way * 1.5
            rows.append("cylinder %.2f %.2f %.2f 0 0 0 .11 6.4 沿線/素面.png 0 0 0 2 1 3" % (m[0], yt(s0), m[1]))
            dh.bar(rows, s0 - 0.06, s0 + 0.06, foot - out * 2.6, foot - out * 2.6, 5.4, 5.9, 0.12, "沿線/素面.png", "0 0 0 2 1 1")
            dh.bar(rows, s0 - 0.18, s0 + 0.18, foot - out * 4.6, foot - out * 4.6, 1.6, 5.55, 0.42, "沿線/路口號誌.png", PLAIN)
            # 輕軌自己的號誌:進路口前,立在綠帶邊的淺藍色桿上
            if any(r0 - 6 < s + way * 2 < r1 + 6 for r0, r1 in dh.DETAILED.values()):
                s0, y = (6063.0, 0) if way < 0 and 6000 < s < 6072 else (s + way * 1.0, 0)
            else:
                s0 = s + way * 2.0
            u = 2.6 if way < 0 else g - 2.6
            if any(r0 < s0 < r1 for r0, r1 in dh.DETAILED.values()):
                continue
            m = off(s0, u)
            rows.append("cylinder %.2f %.2f %.2f 0 0 0 .08 3.7 沿線/輕軌淺藍.png 0 0 0 2 1 1" % (m[0], yt(s0), m[1]))
            dh.bar(rows, s0 - 0.13, s0 + 0.13, u, u, 0.42, 2.7, 0.84, "沿線/輕軌號誌.png", PLAIN)
    m = off(6061.0, 2.6)                                         # 大路口前的限速牌
    rows.append("cylinder %.2f %.2f %.2f 0 0 0 .05 3.4 沿線/素面.png 0 0 0 2 1 1" % (m[0], yt(6061), m[1]))
    dh.bar(rows, 6060.9, 6060.92, 2.6, 2.6, 0.85, 2.5, 0.85, "沿線/輕軌限速10.png", PLAIN)
    equipment(rows)


def equipment(rows):
    """站前兩軌之間的機房與箱體:位置依航照,高度與外觀依前方展望影片估計"""
    rows.append("#機房與箱體")
    for s, e, wide, high, texture in ((5938, 5942, 1.2, 1.5, "沿線/輕軌機房.png"), (5943.5, 5947, 1.2, 1.7, "沿線/輕軌機房.png"), (5954, 5976, 3.3, 3.7, "沿線/輕軌機房.png"),
                                      (5978.5, 5997, 3.3, 3.4, "沿線/輕軌機房.png"), (6000, 6004, 1.6, 2.2, "沿線/輕軌機房.png"), (6004.8, 6009, 1.4, 2.3, "沿線/輕軌機房.png"),
                                      (6653, 6660, 2.0, 2.4, "沿線/輕軌機房.png"), (7278, 7286.5, 3.0, 2.9, "沿線/輕軌機房.png")):
        u, v = gap(s) / 2, gap(e) / 2
        # 前後兩端與側面分開做,貼圖才不會被拉長
        dh.bar(rows, s, e, u, v, wide, 0.05, high, texture, "0 0 0 2 %d 3" % (4 * max(1, round((e - s) / 5.5))))
        for q, w in ((s, u), (e, v)):
            dh.bar(rows, q - 0.01, q + 0.01, w, w, wide, 0.05, high, texture, PLAIN)
        dh.bar(rows, s - 0.15, e + 0.15, u, v, wide + 0.3, 0.05 + high, 0.14, WALL, PLAIN)


HUB = np.array((8808.0, 13806.0))                 # 濱海路與沙崙路路口的中心
# 路口鋪面與黃色鋪面的範圍(世界座標,量自電子地圖與航照)
APRON = [off(6070, 19), off(6070, -11.5), (8771, 13806), (8777, 13818), off(6146, -15.2), off(6146, 20), (8823, 13831), (8835, 13826), (8863, 13826),
         (8863, 13792), (8845, 13785), (8838, 13776), (8838, 13768), (8798, 13768), (8796, 13775), (8788, 13780)]
HATCH = [(8766, 13786), (8766, 13799), (8782, 13806), (8790, 13816), (8790, 13838), (8806, 13841), (8816, 13826), (8836, 13815), (8858, 13813), (8858, 13801)]


def spans(ring, z):
    """水平線 z 穿過多邊形的 x 範圍"""
    ring = np.array(ring, float)
    hits = sorted(a[0] + (z - a[1]) / (b[1] - a[1]) * (b[0] - a[0]) for a, b in zip(ring, np.roll(ring, -1, 0)) if (a[1] > z) != (b[1] > z))
    return list(zip(hits[::2], hits[1::2]))


def on_apron(p):
    return any(a <= p[0] <= b for a, b in spans(APRON, p[1]))


def crossroads(rows):
    """濱海路與沙崙路路口:每 2 公尺一條東西向的鋪面,中間是黃色鋪面"""
    rows.append("#濱海路與沙崙路路口")
    y = float(road(6105))
    ring = np.array(APRON, float)
    def slab(x0, x1, z, texture, uv, high=0.4):
        if x1 - x0 > 0.05:
            beam(rows, np.array((x0, z)), np.array((x1, z)), y - 0.4, y - 0.4, 2.0, high, texture, uv)
    for z in np.arange(math.floor(ring[:, 1].min() / 2) * 2 + 1, ring[:, 1].max(), 2.0):
        yellow = [(2 * round(a / 2), 2 * round(b / 2)) for a, b in spans(HATCH, z)]
        for a, b in spans(APRON, z):
            inside = [(max(a, u), min(b, v)) for u, v in yellow if min(b, v) - max(a, u) > 1]
            cuts = [a] + [k for pair in inside for k in pair] + [b]
            for u, v in zip(cuts[::2], cuts[1::2]):
                slab(u, v, z, "沿線/素面黑.png", PLAIN, 0.397)
            for u, v in inside:
                slab(u, v, z, "沿線/黃色鋪面.png", "0 0 0 2 2 %.3f" % (3 * (v - u) / 4))
            PAVED.add(np.array([(a, z - 1), (a, z + 1), (b, z + 1), (b, z - 1)]))
            low = float(ground_at(np.linspace(a, b, 5), np.full(5, z)).min())
            if low < y - 0.5:
                beam(rows, np.array((a, z)), np.array((b, z)), low - 1, low - 1, 1.98, y - 0.41 - low + 1, WALL)
    for p, q in (((8840.0, 13783.4), (8834.4, 13826)), ((8800, 13771), (8838, 13771))):         # 西側與南側的行人穿越道
        p, q = np.array(p, float), np.array(q, float)
        beam(rows, p, q, y - 0.2, y - 0.2, 3.6, 0.212, "沿線/穿越道_綠.png", "0 0 0 2 4 %.1f" % (3 * math.hypot(*(q - p)) / 1.8))


def bridge_height(p):
    """路口往西的濱海路三段(含藍海線)與往南的沙崙路:跨過公司田溪,漸漸降到對岸;不在這一帶回傳 None"""
    distance, s = nearest(p)
    if not 6060 < s < 6160 or side_of(p, s) < 14:
        return None
    return float(np.interp(math.hypot(*(np.asarray(p) - HUB)), (55, 110, 290), (float(road(6105)), float(road(6105)) - 0.6, 4.0)))


def raised(rows, p, q, y, width):
    """高出地面的路面下方:溪谷上是橋梁與橋墩,其餘是擋土牆"""
    low = min(float(ground_at(*c)) for c in (p, q))
    if min(y) - low < 0.8:
        return
    if 58 < math.hypot(*((p + q) / 2 - HUB)) < 125:
        beam(rows, p, q, y[0] - 1.5, y[1] - 1.5, width + 0.6, 1.1, WALL)
        if zlib.crc32(b"%d,%d" % tuple((p + q) / 20)) % 2 == 0 and min(y) - low > 3:
            d = (q - p) / math.hypot(*(q - p)) * 0.6
            m = (p + q) / 2
            beam(rows, m - d, m + d, low - 3, low - 3, width * 0.7, min(y) - 1.5 - low + 3, WALL)
    else:
        beam(rows, p, q, low - 0.5, low - 0.5, width + 0.6, min(y) - 0.4 - low + 0.5, WALL)


_BLUE = json.load(open(SP + "/bc.json", encoding="utf-8"))
BLUE_TREE = cKDTree(np.vstack([dh.trace(_BLUE[way], 0.5)[:, 1:3] for way in ("out", "in")]))


def branch(rows):
    """往藍海線的三角線、站前橫渡線(OSM);只供觀看,崁頂站後的機廠由 dh_dep.py 產生"""
    rows.append("#岔線軌道")
    end, heading = dh.at(dh.LENGTH)
    ahead = np.array((math.cos(heading), math.sin(heading)))
    count = 0
    for line in OSM["rails"]:
        for a, b in zip(np.array(line), np.array(line)[1:]):
            size = math.hypot(*(b - a))
            n = max(1, math.ceil(size / 8))
            for i in range(n if size > 0.3 else 0):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                m = (p + q) / 2
                distance, s = nearest(m)
                beyond = float((m - end) @ ahead)
                main = min(((*tree.query(m), line) for tree, line in ((dh.OUT_TREE, dh.OUT), (dh.IN_TREE, dh.IN))), key=lambda k: k[0])
                turn = math.atan2(*(q - p)[::-1]) - main[2][main[1], 3]
                if BLUE_TREE.query(m)[0] < 0.9 or in_depot(m):         # 藍海線正線由引擎畫,往西的部分在 bc.py
                    continue
                if distance > 200 or beyond > 0.5 or main[0] < 0.9 and abs(math.sin(turn)) < 0.06 or s < 6060:   # 正線由引擎畫
                    continue
                y = []
                for r in (p, q):
                    far, k = nearest(r)
                    lift = bridge_height(r)
                    y.append(dh.yt(k) if far < 14 else (float(road(6105)) if lift is None else lift) - SURFACE)
                paved = on_apron(m)
                if not paved:
                    low = 0.025 if distance < 14 else 0  # 橫渡線的道床壓在正線道床下面
                    beam(rows, p, q, y[0] - 0.4, y[1] - 0.4, 2.6, 0.4 + 0.135 - low, "沿線/輕軌道床.png", "0 0 0 2 4 %.2f" % (3 * size / n / 2.8))
                    raised(rows, p, q, y, 2.9)
                d = (q - p) / math.hypot(*(q - p))
                side = np.array((d[1], -d[0])) * 0.75
                for k in (-1, 1):
                    beam(rows, p + side * k, q + side * k, y[0] + 0.1, y[1] + 0.1, 0.1, 0.055, dh.BRIGHT, PLAIN)
                count += 1
    print("岔線", count, "段")


def sites(rows):
    """工地:四周鐵皮圍籬;新海城另有興建中的樓體(2024 年航照的位置,高度為估計)"""
    rows.append("#工地")
    for site in OSM["sites"]:
        rows.append("#" + site["name"])
        ring = np.array(site["ring"])
        for a, b in zip(ring, ring[1:]):
            n = max(1, math.ceil(math.hypot(*(b - a)) / 10))
            for i in range(n):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                m = (p + q) / 2
                size = math.hypot(*(q - p))
                c = corners(*m, 0.4, size, math.degrees(math.atan2(*(q - p))))
                if nearest(m)[0] > SIDE or nearest(m)[1] > LAST or PAVED.hit(c) or SOLID.hit(c) or size < 0.5:
                    continue
                y = [float(ground_at(*r)) for r in (p, q)]
                beam(rows, p, q, y[0] - 0.4, y[1] - 0.4, 0.12, 2.8, "沿線/鐵皮.png", "0 0 0 2 %.1f 3" % (4 * size / 5))
        if site["name"] == "新海城":
            for a, b in ((6524, 6618), (6632, 6727)):
                for left, wide in ((47, 32), (122, 30)):
                    p, q = off(a, left), off(b, left)
                    low = min(float(ground_at(*r)) for r in (p, q))
                    for k in range(9):
                        beam(rows, p, q, low + 3.3 * k, low + 3.3 * k, wide, 0.35, WALL)
                        beam(rows, p, q, low + 3.3 * k + 0.35, low + 3.3 * k + 0.35, wide - 3, 2.95, "沿線/素面.png", PLAIN)
                    SOLID.add(corners(*((p + q) / 2), wide, b - a, math.degrees(math.atan2(*(q - p)))))


def side_roads(rows):
    rows.append("#巷道")
    count = 0
    bridge = guotai_ends() if SECTION == 1 else ()
    for item in OSM["roads"]:
        if item["name"] == "國泰橋":
            continue
        width = WIDTH[item["kind"]]
        texture = "道路" if width >= 8 else "巷道"
        line = np.array(item["line"])
        for a, b in zip(line, line[1:]):
            size = math.hypot(*(b - a))
            if size < 1:
                continue
            n = math.ceil(size / 10)
            for i in range(n):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                m = (p + q) / 2
                distance, s = nearest(m)
                if distance > SIDE or not SEAMED < s < LAST + 30 or in_depot(m) or LEVEL and math.hypot(*(m - dh.DEPOT_CROSSING[:2])) < dh.DEPOT_CROSSING[2]:
                    continue
                if LEVEL and s < dh.LENGTH - 0.5 and (LANES["east"](s) - LANE / 2 < side_of(m, s) < LANES["west"](s) + LANE / 2 or not item["name"] and distance < 20):
                    continue                                     # 軌道帶與主車道由 main_road、level_median 畫
                if LEVEL and item["name"].startswith("沙崙路") and distance < 32 and s < dh.LENGTH - 0.5 and not 6070 < s < 6145:
                    continue
                if NORTH and (item["kind"] == "primary" or item["name"].startswith("濱海路")) and distance < 32 and not (LEVEL and 6070 < s < 6145) and not FORK[0] - 15 < s < FORK[1] + 15:
                    continue                                     # 這些就是 main_road 畫的車道
                if not (LEVEL and s > dh.LENGTH - 0.5 and distance < 14) and PAVED.hit(corners(*m, 1.5, max(0.5, size / n - 2), math.degrees(math.atan2(*(q - p))))):
                    continue
                y = [max(float(ground_at(*(c + k)).max()) for k in side_offsets(p, q, width)) for c in (p, q)]
                if SECTION == 1 and item["name"].startswith("鄧公路"):               # 國泰橋兩端的引道,墊高到與橋面相接
                    ramp = [dh.GUOTAI_DECK - 0.05 - 0.06 * min(math.hypot(*(c - e)) for e in bridge) for c in (p, q)]
                    if max(ramp[0] - y[0], ramp[1] - y[1]) > 0.3:
                        low = min(y) - 1.0
                        y = [max(a, b) for a, b in zip(y, ramp)]
                        beam(rows, p, q, low, low, width + 0.8, min(y) - low - 0.35, WALL)
                        for k in side_offsets(p, q, width + 0.6)[:2]:
                            beam(rows, p + k, q + k, y[0] - 0.4, y[1] - 0.4, 0.2, 1.3, WALL)
                high = [bridge_height(c) for c in (p, q)] if LEVEL else [None]
                if None not in high and side_of(m, s) > 0:
                    y = [max(u, v - 0.07) for u, v in zip(y, high)]
                    raised(rows, p, q, y, width)
                    for k in side_offsets(p, q, width + 0.6)[:2]:
                        if math.hypot(*(m - HUB)) > 58:
                            beam(rows, p + k, q + k, y[0] - 0.4, y[1] - 0.4, 0.2, 1.3, WALL)
                elif LEVEL:              # 路口附近接到主車道的高度
                    near = [1 - float(dh.ground._ease(nearest(c)[0], 26, 48)) for c in (p, q)]
                    y = [u * (1 - w) + max(u, float(road(s)) - 0.09) * w for u, w in zip(y, near)]
                if ANY_WATER is not None and None in high and ANY_WATER.query(m)[0] < 11:   # 巷道跨溪:用兩岸較高的一側當橋面
                    y = [max(max(float(ground_at(*(c + k + (q - p) / size * n * j))) for j in (-14, 0, 14)) for k in side_offsets(p, q, width)) for c in (p, q)]
                    beam(rows, p, q, y[0] - 1.1, y[1] - 1.1, width + 0.8, 0.75, WALL)
                beam(rows, p, q, y[0] - 0.33 + 0.003 * (count % 7), y[1] - 0.33 + 0.003 * (count % 7), width, 0.4,
                     "沿線/%s.png" % texture, "0 0 0 2 4 %.2f" % (3 * size / n / 9))
                ROADS.append(corners(*m, width, size / n, math.degrees(math.atan2(*(q - p)))))
                count += 1
    for c in ROADS:
        PAVED.add(c)
    return count


ROADS = []


def side_of(p, s):
    """平面點在里程 s 處的側移(正=左側)"""
    c, h = dh.at(s)
    return float((np.asarray(p) - c) @ np.array((math.sin(h), -math.cos(h))))


def side_offsets(p, q, width):
    d = (q - p) / math.hypot(*(q - p))
    n = np.array((d[1], -d[0])) * width / 2
    return n, -n, n * 0


def guotai_ends():
    line = [np.array(r["line"]) for r in OSM["roads"] if r["name"] == "國泰橋"][0]
    return line[0], line[-1]


def guotai_bridge(rows):
    """國泰橋:鄧公路從輕軌與淡金路上方跨過"""
    rows.append("#國泰橋(鄧公路)")
    a, b = guotai_ends()
    size = math.hypot(*(b - a))
    d = (b - a) / size
    side = np.array((d[1], -d[0]))
    y0 = y1 = dh.GUOTAI_DECK
    for t in np.linspace(0, size, 5)[:-1]:
        p, q = a + d * t, a + d * (t + size / 4)
        beam(rows, p, q, y0 - 0.95, y1 - 0.95, 9.4, 0.93, WALL)
        beam(rows, p, q, y0 - 0.3, y1 - 0.3, 8.0, 0.3, "沿線/道路.png", "0 0 0 2 4 3.33")
        PAVED.add(corners(*((p + q) / 2), 9.4, 10, math.degrees(math.atan2(*d))))
        for k in (-1, 1):
            for low, high in ((0, 0.25), (0.6, 0.06), (1.05, 0.1)):
                beam(rows, p + side * k * 4.5, q + side * k * 4.5, y0 + low, y1 + low, 0.14, high, "沿線/鋼軌灰.png", dh.PLAIN)
            for m in (0, 0.25, 0.5, 0.75):
                c = p + (q - p) * m + side * k * 4.5
                rows.append("cylinder %.2f %.2f %.2f 0 0 0 .05 1.1 沿線/鋼軌灰.png 0 0 0 2 1 1" % (c[0], y0 + (y1 - y0) * m, c[1]))
    for c in (a + d * 0.8, b - d * 0.8):                         # 兩端橋台
        low = float(ground_at(*c)) - 1
        beam(rows, c - side * 4.6, c + side * 4.6, low, low, 1.6, y0 - 0.95 - low, WALL)


# --- 房屋 ---
def split(ring):
    """輪廓拆成幾個矩形;接近矩形或很小的直接用最小外接矩形"""
    p = np.array(ring, float)
    if math.hypot(*(p[0] - p[-1])) < 0.05:
        p = p[:-1]
    if len(p) < 3:
        return 0, []
    points = [tuple(q) for q in p]
    area, best = polygon_area(points), min_area_rect(points)
    if best is None or area < 24:
        return area, []
    if area / (best[2] * best[3]) > 0.78 or area < 160:
        return area, [(best[0], best[1], best[2], best[3], -best[4])]
    # 沿最長邊方向切成橫條,相鄰且同寬的合併
    r = math.radians(-best[4])
    u, v = np.array((math.sin(r), math.cos(r))), np.array((math.cos(r), -math.sin(r)))
    a, b = p @ v, p @ u
    n = max(2, min(8, round((b.max() - b.min()) / 6)))
    edges = np.linspace(b.min(), b.max(), n + 1)
    strips = []
    for low, high in zip(edges, edges[1:]):
        m, hits = (low + high) / 2, []
        for a0, b0, a1, b1 in zip(a, b, np.roll(a, -1), np.roll(b, -1)):
            if (b0 > m) != (b1 > m):
                hits.append(a0 + (m - b0) / (b1 - b0) * (a1 - a0))
        hits.sort()
        for x0, x1 in zip(hits[::2], hits[1::2]):
            if x1 - x0 > 3:
                same = [k for k in strips if abs(k[3] - low) < 0.01 and abs(k[0] - x0) < 2.5 and abs(k[1] - x1) < 2.5]
                if same:
                    same[0][3] = high
                else:
                    strips.append([x0, x1, low, high])
    result = []
    for x0, x1, low, high in strips:
        c = v * (x0 + x1) / 2 + u * (low + high) / 2
        result.append((c[0], c[1], x1 - x0, high - low, math.degrees(r)))
    return area, result


def wall_uv(w, d, floors, step=7):
    return "0 0 0 2 %d %d" % (4 * max(1, round((w + d) / 2 / step)), 3 * floors)


def block(rows, r, y, base, floors, key, kind):
    """一個矩形量體;y 是地面高,base 是基座往下的深度"""
    x, z, w, d, ry = r
    put = lambda y0, w_, d_, h, texture, uv: rows.append("building %.1f %.2f %.1f 0 %.1f 0 %.1f %.1f %.2f 沿線/%s.png %s" % (
        x, y0, z, ry % 360, w_, d_, h, texture, uv))
    if base > 0.4:
        rows.append("building %.1f %.2f %.1f 0 %.1f 0 %.1f %.1f %.2f %s 0 0 0 2 %.1f %.1f" % (
            x, y - base, z, ry % 360, w, d, base, WALL, max(w, d) / 6, base / 8))
    if kind == "factory":                                        # 鐵皮廠房、店面
        h = 4.2 * floors + 0.6
        texture = ("廠房牆", "鐵皮", "鐵皮")[key % 3]
        put(y, w, d, h, texture, "0 0 0 2 %d 3" % (4 * max(1, round(max(w, d) / (28 if texture == "廠房牆" else 10)))))
        put(y + h, w + 0.6, d + 0.6, 0.35, ("廠房屋頂", "屋頂浪板", "廠房屋頂")[key // 3 % 3], "0 0 0 2 %d 3" % (4 * max(1, round(max(w, d) / 8))))
        return
    if kind == "school":
        put(y, w, d, 3.6 * floors, "辦公_灰", wall_uv(w, d, floors))
        put(y + 3.6 * floors, w + 0.4, d + 0.4, 0.9, "屋頂", "0 0 0 2 4 3")
        return
    shop = kind == "shop" and floors >= 3
    if shop:
        put(y, w, d, 3.9, "騎樓店面_%d" % (1 + key % 2), "0 0 0 2 %d 3" % (4 * max(1, round((w + d) / 2 / 17))))
    low, n = (3.9, floors - 1) if shop else (0, floors)
    texture = ("大樓_白", "大樓_褐", "大樓_褐")[key % 3] if floors >= 8 else ("公寓_米白", "公寓_粉褐", "公寓_灰", "公寓_紅磚")[key % 4]
    put(y + low, w, d, 3.3 * n, texture, wall_uv(w, d, n))
    top = y + low + 3.3 * n
    put(top, w + 0.3, d + 0.3, 0.8, "屋頂", "0 0 0 2 %d 3" % (4 * max(1, round(max(w, d) / 12))))
    if floors >= 8:
        put(top + 0.8, w * 0.4, d * 0.4, 3.2, "素面", "0 0 0 2 4 3")
    elif key % 5 < 3 and min(w, d) > 6:
        put(top + 0.8, w * 0.5, d * 0.45, 2.4, "鐵皮", "0 0 0 2 8 3")


def guess(area, s, left, distance, key):
    """沒有樓層資料的房屋:(樓層, 樣式)。航照上竿蓁林站以南是公寓與大樓,以北多是鐵皮廠房,西側山上是學校"""
    if s > 850:
        if left > 130 and 1540 < s < 1790 and area > 350:
            return 4 + key % 2, "school"
        if area > 130 or key % 3:
            return (2 if area > 500 and key % 2 else 1), "factory"
        return 2 + key % 2, "house"
    if area < 90:
        return 2 + key % 3, "house"
    if area < 220:
        return (3 + key % 3 if distance < 60 else 3 + key % 4), "shop" if distance < 60 else "house"
    if distance < 45:
        return 5 + key % 3, "shop"
    if left > 0:
        return (11 + key % 5 if area > 300 else 5 + key % 3), "house"
    return (7 + key % 6 if area > 450 else 5 + key % 2), "house"


def guess_north(area, s, left, kind, name, key):
    """里程 2200 以後沒有樓層資料的房屋;依航照的影長與屋頂"""
    if name == "家樂福":
        return 3, "factory"
    if kind in ("retail", "commercial"):
        return 2, "factory"
    if kind in ("temple", "kindergarten", "office"):
        return 3, "house"
    if kind in ("residential", "terrace", "bungalow") and area < 1000:
        return 4 if kind != "bungalow" else 1, "house"
    if kind == "apartments" or left > 25 and area > 380 and (3100 < s < 3780 or 3800 < s < 4320) or s > 4460 and area > 330:
        if 3440 < s < 3790 or s > 4850 and left < 0:
            return 18 + key % 3, "house"
        if s < 3440:
            return 14 + key % 3, "house"
        if 3800 < s < 4320 and left > 100:
            return 9 + key % 4, "house"
        return 14 + key % 2, "house"
    if left < 0 and (s < 2640 or s > 4430):
        return 2 + key % 2, "house"
    if area > 130 or key % 3:
        return (2 if area > 500 and key % 2 else 1), "factory"
    return 2 + key % 2, "house"


def guess_level(area, s, left, kind, name, key):
    """里程 5110 以後(淡海新市鎮)沒有樓層資料的房屋;依航照的影長"""
    if kind in ("commercial", "retail", "school", "kindergarten", "bungalow") or name in ("大廳", "A, B 大廳"):
        return 1 if kind in ("bungalow", "yes") else 3, "house"
    if kind == "terrace":
        return 4, "house"
    if name == "凱德聖道院":
        return 6, "house"
    if kind == "yes" and area < 260 and not 6350 < s < 6470 or 6040 < s < 6160 and 0 < left < 90:
        return 1, "factory"
    if left > 0 and 5560 < s < 6030 and area > 300:
        return 23 + key % 3, "house"                             # 天藝、宏盛蒙德里安
    if area < 220:
        return 12 + key % 2, "house"
    return 14 + key % 4, "house"


def seen_floors(center):
    """影像上判讀過的樓層與樣式;沒有就回傳 None。bc_town.py 換成自己的表"""
    return None


def houses(rows):
    rows.append("#房屋")
    count = dict(有樓層=0, 估計=0, 已有略過=0, 壓到道路略過=0)
    queue = [(h["ring"], h["levels"], h["kind"], h["name"], h["id"]) for h in OSM["houses"]]
    queue += [(ring, "", "yes", "", 0) for ring in MAP["houses"]]
    for ring, levels, kind, name, number in queue:
        center = np.mean(ring, axis=0)
        distance, s = nearest(center)
        if distance > SIDE or not SEAMED < s < LAST + 40 or in_depot(center, 1.0):
            continue
        area, parts = split(ring)
        left = float((center - dh.at(s)[0]) @ np.array((math.sin(dh.at(s)[1]), -math.cos(dh.at(s)[1]))))
        free = [r for r in parts if not SOLID.hit(corners(*r, 0.2)) and nearest(r[:2])[0] > 14]
        if not free:
            count["已有略過"] += 1
            continue
        free = [r for r in free if not PAVED.hit(corners(*r, -1.2))]
        if not free:
            count["壓到道路略過"] += 1
            continue
        key = zlib.crc32(("%.0f,%.0f" % tuple(center)).encode())
        floors, style = guess(area, s, left, distance, key) if SECTION == 1 else (guess_level if LEVEL else guess_north)(area, s, left, kind, name, key)
        floors, style = seen_floors(center) or (floors, style)
        if SECTION == 3 and not in_depot(center) and (center - dh.at(dh.LENGTH)[0]) @ (np.cos(dh.at(dh.LENGTH)[1]), np.sin(dh.at(dh.LENGTH)[1])) > 22:
            floors, style = (1, "factory") if area > 330 or key % 3 == 0 else (2 + key % 2, "house")   # 新市六路以北、機廠周圍都是矮房子
        try:
            floors = max(1, round(float(levels)))
            count["有樓層"] += 1
            if style == "factory" and floors > 2:
                style = "house"
        except ValueError:
            count["估計"] += 1
        if kind in ("school", "university", "public", "civic") or name == "淡水行政中心":
            style = "school"
            floors = max(floors, 3) if NORTH else floors
        land = np.concatenate([np.atleast_1d(ground_at(c[:, 0], c[:, 1])) for c in (corners(*r) for r in free)])
        y = float((land.mean() + land.max()) / 2)
        base = y - float(land.min()) + 0.8
        if name:
            rows.append("#" + name.replace("\n", " "))
        for r in free:
            block(rows, r, y, base, floors, key, style)
            SOLID.add(corners(*r, 0.3))
    return count


# --- 溪流水面 ---
def water(rows):
    rows.append("#溪流")
    for line, reach, _depth in dh.streams():
        line = line[::2] if len(line) > 3 else line[[0, -1]]
        ahead = np.gradient(line, axis=0)
        side = np.c_[ahead[:, 1], -ahead[:, 0]] / np.maximum(np.hypot(*ahead.T), 1e-6)[:, None]
        level = np.max([ground_at(*(line + side * k).T) for k in (-3, 0, 3)], axis=0) + 0.12
        size = min(3, len(level) // 2)                           # 取前後的平均,去掉格點造成的起伏
        level = np.maximum(np.convolve(np.pad(level, size, "edge"), np.ones(2 * size + 1) / (2 * size + 1), "valid"), level - 0.4)
        for p, q, a, b in zip(line, line[1:], level, level[1:]):
            distance, s = nearest((p + q) / 2)
            if distance > SIDE or not SEAMED < s < LAST + 60 or in_depot((p + q) / 2) or not 0.5 < math.hypot(*(q - p)) < 14:   # 暗渠處中斷
                continue
            beam(rows, p, q, a - 0.2, b - 0.2, reach * 0.85, 0.2, "沿線/河水.png", "%.2f %.2f 0 2 2 2" % tuple(rng.random(2)))


# --- 樹、路燈、車輛 ---
def trees(rows):
    rows.append("#樹")
    wood = np.array([[c == "1" for c in row] for row in MAP["wood"]["rows"]])
    names = ("樹_平原深", "樹_闊葉", "樹_平原淺")
    groups = {n: [] for n in names}
    for s in np.arange(SEAMED, LAST, 7.0):
        for left in np.arange(-150, 157, 7.0):
            if abs(left - 3) < 19 or rng.random() < min(0.8, abs(left) / 130):
                continue
            p = off(s, left) + rng.uniform(-3, 3, 2)
            distance, _ = nearest(p)
            i, j = int((p[0] - MAP["wood"]["x"]) / 10 + 0.5), int((p[1] - MAP["wood"]["z"]) / 10 + 0.5)
            if not (0 <= j < wood.shape[0] and 0 <= i < wood.shape[1]) or not wood[j, i] or distance < 17 or in_depot(p, 4.0):
                continue
            c = corners(*p, 3.4, 3.4, 0)
            if SOLID.hit(c) or PAVED.hit(c):
                continue
            if ANY_WATER is not None and ANY_WATER.query(p)[0] < 8:
                continue
            groups[names[rng.choice(3, p=(0.45, 0.35, 0.2))]].append((p, float(ground_at(*p)), rng.uniform(6.5, 11)))
    for s in np.arange(FIRST + 30, LAST, 14.0):                  # 人行道外側的行道樹
        if NORTH and (dh.valley(s) > 0 or FORK[0] - 10 < s < FORK[1] + 10):
            continue
        for name, sign in (("east", -1), ("west", 1)):
            p = off(s, LANES[name](s) + sign * (LANE / 2 + 2.6))
            c = corners(*p, 2.4, 2.4, 0)
            if rng.random() < 0.45 or SOLID.hit(c) or PAVED.hit(c):
                continue
            groups["樹_闊葉"].append((p, float(ground_at(*p)), rng.uniform(4.5, 6.5)))
    if LEVEL:                                                    # 兩軌之間的樹,避開電桿
        posts = [line.split() for line in open("高架橋_淡海輕軌.txt", encoding="utf-8") if line.startswith("cylinder")]
        posts = cKDTree([(float(q[1]), float(q[3])) for q in posts])
        for first, last, step, low, high in ISLAND_TREES:
            for s in np.arange(first, last, step):
                s = s + rng.uniform(-1, 1)
                p = off(s, gap(s) / 2 + rng.uniform(-0.4, 0.4))
                if posts.query(p)[0] > 3.2:
                    groups["樹_闊葉"].append((p, dh.yt(s) + 0.4, rng.uniform(low, high)))
    for name, items in groups.items():
        rows += ["tree %.1f %.2f %.1f %.1f 沿線/%s.png" % (p[0], y - 0.3, p[1], h, name) for p, y, h in items]
    return sum(map(len, groups.values()))


def under_deck(s, left):
    """側移 left 處的上方是不是輕軌橋面(含站台加寬)"""
    station = any(a - 10 < s < b + 5 for a, b in dh.DETAILED.values())
    return dh.lift(s) > 1.8 and abs(left - gap(s) / 2) < (abs(gap(s)) + (11.0 if station else 6.2 if dh.walled(s) else 4.4)) / 2 + 0.4


def lamps_and_cars(rows):
    rows.append("#路燈")
    for k, s in enumerate(np.arange(FIRST + 15, LAST, 38.0)):
        for name, sign in (("east", -1), ("west", 1)):
            if any(abs(s - q) < 9 for q in (dh.GUOTAI, dh.DETAILED["V02"][0] - 6, dh.DETAILED["V03"][0] - 2, *dh.PASSAGES)) or NORTH and FORK[0] - 5 < s < FORK[1] + 5:
                continue
            left = LANES[name](s) + sign * (LANE / 2 + 0.5)
            if any(under_deck(s, left - sign * k) for k in (0, 1.2, 2.4)):   # 車道從橋下斜穿處,燈桿會穿出橋面
                continue
            if LEVEL and any(reach(a, -1) - 4 < s < reach(b, 1) + 4 for a, b in JUNCTIONS):
                continue
            p, y = off(s, left), float(road(s))
            rows.append("cylinder %.2f %.2f %.2f 0 0 0 .08 8.6 沿線/素面.png 0 0 0 2 1 4" % (p[0], y, p[1]))
            dh.bar(rows, s - 0.07, s + 0.07, left - sign * 1.1, left - sign * 1.1, 2.4, 0, 0.12, "沿線/素面.png", "0 0 0 2 1 1", ground_y=y + 8.5)
    rows.append("#車輛")
    body, roof = {}, {}
    for name, forward in (("east", 1), ("west", -1)):
        for lane in (-1.9, 1.9):
            s = FIRST + rng.uniform(5, 40)
            while s < LAST - 5:
                if NORTH and FORK[0] - 6 < s < FORK[1] + 6:
                    s = FORK[1] + 8
                if LEVEL and s > FORK[1] and lane * forward > 0:   # 內側是黃色槽化線,不放車
                    break
                p, q = off(s - 2, LANES[name](s - 2) + lane), off(s + 2, LANES[name](s + 2) + lane)
                ry = math.degrees(math.atan2(*((q - p) * forward)))
                m, y = (p + q) / 2, float(road(s))
                tilt = math.degrees(math.atan2(float(road(s + 2) - road(s - 2)) * forward, 4))
                color = ("白", "黑", "灰", "銀", "紅", "黃")[rng.choice(6, p=(0.28, 0.2, 0.2, 0.2, 0.06, 0.06))]
                body.setdefault(color, []).append("flexroof %.2f %.2f %.2f %.2f %.1f 0 1.78 4.4 1.66 4.24 .86 0 0 沿線/汽車_%s.png" % (m[0], y + 0.12, m[1], tilt, ry, color))
                roof.setdefault(color, []).append("flexroof %.2f %.2f %.2f %.2f %.1f 0 1.6 2.8 1.24 1.6 .56 0 0 沿線/汽車_%s_車頂.png" % (m[0], y + 0.98, m[1], tilt, ry, color))
                s += rng.uniform(22, 120)
    for group in (body, roof):
        for color in group:
            rows += group[color]
    return sum(map(len, body.values()))


def main():
    rows = ["#淡海輕軌" + ("竿蓁林站到淡金鄧公站", "淡金鄧公站到淡水行政中心站", "淡水行政中心站到崁頂站")[SECTION - 1] + "兩旁的街景(世界座標子場景),由 tools/scene_gen/dh_town.py 產生;樓層多為估計",
            "#資料來源: © OpenStreetMap contributors (ODbL)、內政部國土測繪中心"]
    load_existing()
    if NORTH:                                                    # 路口柏油,顏色取自車道貼圖
        noise = np.random.default_rng(3).normal(0, 4, (64, 64, 1))
        dh.Image.fromarray(np.clip((74, 74, 76) + noise, 0, 255).astype("uint8")).save("textures/沿線/素面黑.png")
    main_road(rows)
    if SECTION == 1:
        guotai_bridge(rows)
    else:
        water(rows)
    if LEVEL:
        level_textures()
        crossroads(rows)
        level_median(rows)
        branch(rows)
        sites(rows)
    print("巷道", side_roads(rows), "段")
    print("房屋", houses(rows))
    print("樹", trees(rows), "車", lamps_and_cars(rows))
    dh.write(OUT_FILE, rows)


if __name__ == "__main__":
    main()
