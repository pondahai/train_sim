"""輕軌站_台北海洋大學.txt、輕軌站_沙崙.txt、輕軌站_淡水漁人碼頭.txt:藍海線三座平面車站(世界座標子場景)。

月台起訖與側式、島式依 OSM;屋頂範圍依 2024 年正射影像,方形混凝土柱、白色弧形圓管、藍色採光帶、玻璃側牆與馬賽克站房依實景照片。
尺寸與細部是示意。先跑 bc.py。
"""
import math

import numpy as np

import bc
import dh as green
from dh import PLAIN, STEEL, WALL, WHITE

line = bc.line
sta = bc.load("dh_sta", line)                    # 沿用綠山線平面車站的零件
GREY, TILE, YELLOW, GLASS = sta.GREY, sta.TILE, sta.YELLOW, sta.GLASS
LOW = sta.LOW                                    # 月台面高出軌道
EDGE = green.EDGE
BLUE, CONCRETE, MOSAIC = "沿線/輕軌屋頂藍玻璃.png", "沿線/輕軌站_混凝土柱.png", "沿線/輕軌站_馬賽克.png"
bar, gap, off, yt = line.bar, line.gap, line.off, line.yt


def textures():
    noise = np.random.default_rng(12)
    save = lambda image, name: green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/" + name)
    image = np.full((128, 128, 3), (28, 96, 196.0)) + np.kron(noise.normal(0, 16, (8, 8)), np.ones((16, 16)))[..., None]
    image[::64] = image[1::64] = image[:, ::64] = image[:, 1::64] = (206, 214, 222)
    save(image, BLUE)
    image = np.full((128, 128, 3), (178, 176, 168.0)) + noise.normal(0, 5, (128, 128, 1))
    image[:, 12:-12:13] -= 26                                    # 直向溝紋
    save(image, CONCRETE)
    i, j = np.mgrid[0:128, 0:256]                                # 海浪般的藍白馬賽克
    wave = np.sin(j / 256 * 2 * np.pi * 8 + 2.2 * np.sin(i / 128 * 2 * np.pi * 2)) + np.sin(i / 128 * 2 * np.pi * 10 + 1.5 * np.sin(j / 256 * 2 * np.pi * 3))
    cell = (wave > 0.1)[::4, ::4].repeat(4, 0).repeat(4, 1)
    image = np.where(cell[..., None], (222, 230, 238.0), (92, 128, 176.0)) + np.kron(noise.normal(0, 9, (32, 64)), np.ones((4, 4)))[..., None]
    image[::4] -= 14
    image[:, ::4] -= 14
    save(image, MOSAIC)


def tube(rows, s, points, middle, side):
    """弧形圓管:points 是(離 middle 的距離, 高度)的折線"""
    for low, high in zip(points, points[1:]):
        sta.plate(rows, s - 0.17, s + 0.17, side, lambda _s: middle, low, high, 0.34, WHITE)


def floor(rows, a, b, middle, half, edges):
    """月台面;middle(s) 是中線側移,edges 是有軌道的那幾側"""
    steps = np.linspace(a, b, 8)
    for s0, s1 in zip(steps, steps[1:]):
        h = min(half(s0), half(s1))
        put = lambda u, wide, y, high, tex, uv=PLAIN: bar(rows, s0, s1, middle(s0) + u, middle(s1) + u, wide, y, high, tex, uv)
        put(0, 2 * h, -0.4, LOW + 0.3, WALL)
        put(0, 2 * h, LOW - 0.1, 0.1, TILE, "0 0 0 2 6 5")
        for side in edges:
            put(side * (h - 0.4), 0.14, LOW, 0.015, YELLOW, "0 0 0 2 4 10")


def ramp(rows, end, way, middle, half):
    """月台端的坡道、扶手與驗票柱"""
    for k in range(4):
        s0, s1 = sorted((end + way * k * 1.2, end + way * (k + 1) * 1.2))
        bar(rows, s0, s1, middle(s0), middle(s1), 2 * half(end), -0.4, 0.4 + LOW - 0.27 * (k + 1) / 4, TILE, "0 0 0 2 4 3")
        for side in (-1, 1):
            u = side * (half(end) - 0.15)
            bar(rows, s0, s1, middle(s0) + u, middle(s1) + u, 0.05, 1.2, 0.05, STEEL, PLAIN)
            bar(rows, s0, s0 + 0.05, middle(s0) + u, middle(s0) + u, 0.05, 0.1, 1.1, STEEL, PLAIN)
    s = end - way * 2.5
    for u in (-0.6, 0.6):
        bar(rows, s - 0.15, s + 0.15, middle(s) + u, middle(s) + u, 0.3, LOW, 0.55, "沿線/止衝擋紅.png", PLAIN)
        bar(rows, s - 0.15, s + 0.15, middle(s) + u, middle(s) + u, 0.3, LOW + 0.55, 0.55, WHITE, PLAIN)


def benches(rows, a, b, middle, texture, name_at):
    """站名牌與長椅"""
    for s in name_at:
        bar(rows, s - 5, s + 5, middle(s - 5), middle(s + 5), 0.14, 3.05, 0.65, texture, PLAIN)
        for q in (s - 4.4, s + 4.4):
            bar(rows, q - 0.05, q + 0.05, middle(q), middle(q), 0.1, 3.7, 2.6, STEEL, PLAIN)
    for s in np.arange(a + 7, b - 6, 9.0):
        bar(rows, s - 0.9, s + 0.9, middle(s), middle(s), 0.5, LOW + 0.4, 0.08, STEEL, PLAIN)
        bar(rows, s - 0.7, s + 0.7, middle(s), middle(s), 0.3, LOW, 0.4, STEEL, PLAIN)


def island(ref, name, way, columns=5):
    """沙崙、淡水漁人碼頭:島式月台,屋頂跨過兩軌,由軌道外側的方形混凝土柱與弧形圓管撐起"""
    a, b = line.DETAILED[ref]
    texture = line.sign(ref, name)
    rows = ["#%s站 %s(世界座標子場景),由 tools/scene_gen/bc_sta.py 產生;月台位置依 OSM,外觀依照片,細部為示意" % (name, ref)]
    middle, half = (lambda s: gap(s) / 2), (lambda s: gap(s) / 2 - EDGE)
    floor(rows, a, b, middle, half, (-1, 1))
    outer = lambda s: gap(s) / 2 + 2.6                           # 方柱離中線
    steps = np.linspace(a - 1, b + 1, 8)
    # 屋頂是緩和的拱形:中間高 7.0,兩側 6.1
    top = lambda u, wide: 7.0 - 1.0 * (u / wide) ** 2
    for s0, s1 in zip(steps, steps[1:]):
        wide = outer((s0 + s1) / 2) - 0.2
        cuts = np.linspace(-wide, wide, 9)
        for i, (u0, u1) in enumerate(zip(cuts, cuts[1:])):
            sky = i in (1, 6)                                    # 藍色採光帶
            sta.plate(rows, s0, s1, 1, middle, (u0, top(u0, wide)), (u1, top(u1, wide)), 0.12, BLUE if sky else GREY, "0 0 0 2 4 %d" % (9 if sky else 3))
    for s in np.linspace(a + 1.5, b - 1.5, columns):
        for side in (-1, 1):
            u = middle(s) + side * outer(s)
            bar(rows, s - 0.5, s + 0.5, u, u, 0.8, -0.3, 3.7, CONCRETE, PLAIN)
            wide = outer(s)
            arc = [(wide, 3.3), (wide - 0.05, 4.9), (wide - 0.45, 5.9), (wide - 1.3, 6.55), (wide * 0.45, 7.15), (0, 7.3)]
            tube(rows, s, arc, middle(s), side)
    for s0, s1 in zip(np.linspace(a + 1.5, b - 1.5, columns), np.linspace(a + 1.5, b - 1.5, columns)[1:]):   # 柱間的玻璃側牆與矮樹籬
        for side in ((-1, 1) if ref == "V27" else (1,)):
            u0, u1 = (middle(s) + side * outer(s) for s in (s0, s1))
            bar(rows, s0 + 0.8, s1 - 0.8, u0, u1, 0.05, 1.3, 2.0, GLASS, "0 0 0 2 8 3")
            for y in (1.25, 3.3):
                bar(rows, s0 + 0.5, s1 - 0.5, u0, u1, 0.1, y, 0.08, WHITE, PLAIN)
            bar(rows, s0 + 0.8, s1 - 0.8, u0, u1, 0.7, 0.0, 0.8, "沿線/灌木帶.png", "0 0 0 2 8 3")
    for s in np.linspace(a + 7, b - 7, 3):                       # 月台上的細柱
        bar(rows, s - 0.12, s + 0.12, middle(s), middle(s), 0.24, LOW, 6.6, WHITE, PLAIN)
    benches(rows, a, b, middle, texture, ((a + b) / 2,))
    ramp(rows, b if way > 0 else a, way, middle, half)
    end = b + 2.4 if way > 0 else a - 2.4                        # 站名柱
    left = gap(end) + 5.2
    bar(rows, end - 0.12, end + 0.12, left, left, 0.62, 0.0, 4.6, sta.totem_texture(ref, name), PLAIN)
    return rows


def side_station(ref, name):
    """台北海洋大學:兩側月台,屋頂往軌道方向斜上,中央露空由圓管相連"""
    a, b = line.DETAILED[ref]
    texture = line.sign(ref, name)
    rows = ["#%s站 %s(世界座標子場景),由 tools/scene_gen/bc_sta.py 產生;月台位置依 OSM,外觀依照片,細部為示意" % (name, ref)]
    wide = 3.0
    columns = np.linspace(a + 2, b - 6, 6)
    for side in (-1, 1):
        rail = (lambda s: gap(s)) if side > 0 else (lambda s: 0.0)
        middle = lambda s, rail=rail, side=side: rail(s) + side * (EDGE + wide / 2)
        half = lambda s: wide / 2
        floor(rows, a, b, middle, half, (-side,))
        steps = np.linspace(a + 0.5, b - 4.5, 8)
        for s0, s1 in zip(steps, steps[1:]):
            for low, high, tex in (((EDGE + wide + 0.5, 4.1), (EDGE + 1.7, 5.0), GREY), ((EDGE + 1.7, 5.0), (0.9, 5.95 + 0.25), GREY)):
                sta.plate(rows, s0, s1, side, rail, low, high, 0.12, tex, "0 0 0 2 4 3")
        for s in columns:
            u = rail(s) + side * (EDGE + wide - 0.35)
            p = off(s, u)
            rows.append("cylinder %.2f %.2f %.2f 0 0 0 .16 4.3 %s 0 0 0 2 1 1" % (p[0], yt(s), p[1], WHITE))
            tube(rows, s, [(EDGE + wide - 0.35, 4.1), (EDGE + 1.4, 5.35), (0.9, 6.45)], rail(s), side)
        for s0, s1 in zip(columns, columns[1:]):                 # 靠車道側的玻璃牆,漆海洋色塊
            u0, u1 = (rail(s) + side * (EDGE + wide - 0.1) for s in (s0, s1))
            bar(rows, s0 + 0.4, s1 - 0.4, u0, u1, 0.05, LOW + 0.6, 1.9, GLASS, "0 0 0 2 8 3")
            for y in (LOW + 0.5, LOW + 2.5):
                bar(rows, s0, s1, u0, u1, 0.08, y, 0.08, WHITE, PLAIN)
        for s in (a - 0.6,):                                     # 紅樹林端的白色方柱
            u = rail(s) + side * (EDGE + wide / 2 + 0.6)
            bar(rows, s - 0.45, s + 0.45, u, u, 0.9, -0.3, 5.2, WHITE, PLAIN)
        benches(rows, a, b - 6, middle, texture, ((a + b) / 2 - 2,))
        ramp(rows, b, 1, middle, half)
    for s in columns:                                            # 橫跨中央露空處的圓管
        bar(rows, s - 0.13, s + 0.13, gap(s) / 2, gap(s) / 2, gap(s) + 2.0, 6.25, 0.26, WHITE, PLAIN)
    fence = np.linspace(a - 4, b + 3, 9)
    for s0, s1 in zip(fence, fence[1:]):                         # 兩軌之間的欄杆
        for y in (0.45, 0.8, 1.1):
            bar(rows, s0, s1, gap(s0) / 2, gap(s1) / 2, 0.05, y, 0.05, STEEL, PLAIN)
        for s in np.arange(s0, s1, 1.8):
            bar(rows, s, s + 0.05, gap(s) / 2, gap(s) / 2, 0.05, 0, 1.1, STEEL, PLAIN)
    s = b + 3.5
    left = gap(s) + EDGE + wide + 0.6
    bar(rows, s - 0.12, s + 0.12, left, left, 0.62, 0.0, 4.6, sta.totem_texture(ref, name), PLAIN)
    return rows


def wharf_house():
    """淡水漁人碼頭站北側的站房:藍白馬賽克外牆,前面另有一道弧形頂棚;軌道盡頭有止衝擋"""
    rows = ["#站房"]
    a, b, y = 2409.0, 2444.0, line.yt(2430) + 0.1
    bar(rows, a, b, -13.6, -13.6, 7.4, 0.0, 4.7, MOSAIC, "0 0 0 2 12 3")
    bar(rows, a - 0.2, b + 0.2, -13.6, -13.6, 7.8, 4.7, 0.35, WHITE, PLAIN)
    for s in np.arange(a + 3, b - 2, 6.0):                       # 門窗
        bar(rows, s - 1.1, s + 1.1, -9.88, -9.88, 0.06, 0.9, 1.8, "沿線/室內_黑膠.png", PLAIN)
    for s0, s1 in zip(np.linspace(a, b, 6), np.linspace(a, b, 6)[1:]):
        for low, high, tex in (((-9.7, 5.0), (-8.6, 5.45), GREY), ((-8.6, 5.45), (-7.3, 5.6), BLUE), ((-7.3, 5.6), (-5.9, 5.35), GREY)):
            sta.plate(rows, s0, s1, 1, lambda s: 0.0, low, high, 0.12, tex, "0 0 0 2 4 6")
    for s in np.linspace(a + 1, b - 1, 5):
        tube(rows, s, [(5.6, 0.0), (5.55, 4.2), (5.9, 5.1), (6.8, 5.75), (8.2, 5.9), (9.7, 5.45)], 0.0, -1)
    rows.append("#止衝擋")
    s, out = line.LENGTH - 1.8, 3.2                              # 線形只到軌道終點,先在終點內搭好,再整組沿軌道往外移,列車開到底才不會穿過去;回程軌道比去程多伸出約 0.7 公尺
    stops = []
    for u in (0.0, gap(s)):
        bar(stops, s - 0.25, s + 0.25, u, u, 2.6, 0.75, 0.55, "沿線/黃黑緣石.png", "0 0 0 2 8 3")
        for k in (-0.85, 0.85):
            bar(stops, s - 0.2, s + 1.6, u + k, u + k, 0.25, 0.1, 0.7, "沿線/月台警戒線.png", PLAIN)
    along = np.subtract(off(line.LENGTH, 0.0), off(line.LENGTH - 2.0, 0.0)) / 2.0 * out
    for row in stops:
        kind, x, y, z, rest = row.split(" ", 4)
        rows.append("%s %.2f %s %.2f %s" % (kind, float(x) + along[0], y, float(z) + along[1], rest))
    return rows


def ordered(rows):
    """同貼圖排在一起,減少批次"""
    head = [r for r in rows if r.startswith("#")]
    body = [r for r in rows if not r.startswith("#")]
    body.sort(key=lambda r: (r.split()[0], next((t for t in r.split() if t.startswith("沿線/")), "")))
    return head + body


if __name__ == "__main__":
    textures()
    green.write("輕軌站_台北海洋大學.txt", ordered(side_station("V28", "台北海洋大學")))
    green.write("輕軌站_沙崙.txt", ordered(island("V27", "沙崙", 1)))
    green.write("輕軌站_淡水漁人碼頭.txt", ordered(island("V26", "淡水漁人碼頭", -1, 4) + wharf_house()))
