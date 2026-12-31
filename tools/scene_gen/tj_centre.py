"""橋梁管理中心.txt:淡江大橋淡水端匝環道中間的管理中心(獨立子場景,原點在建物中心的廣場地面)。

平面(圓形量體、C 形屋頂與內圈圓塔、螺旋步道、環道內的停車格與車道)量自國土測繪中心 2024 年正射影像;
3 層、高 11.4 公尺依新聞報導;立面(下兩層直條窗、三樓玻璃、屋頂與露台下緣的間接照明)依公路局示意圖,樓層高度與窗格是估計。
匯入時用 import 橋梁管理中心.txt 9881 -2.5 12567 0,三個主場景相同;連通道接在 tj_bridge.py 的東側步道上,位置和高度要一起改。先跑 tj_bridge.py。
"""
import math

import numpy as np

import dh as green
import tj_bridge as bridge
from bc_bridge import WHITE
from dh import PLAIN, WALL

rng = np.random.default_rng(11)
ORIGIN, BASE = np.array((9881.0, 12567.0)), -2.5
FLOOR3, TOP = 7.4, 11.4                                          # 三樓樓板、屋頂
BODY, GLASS, COURT, ROOF = 17.5, 16.2, 9.0, 18.6                 # 下兩層外牆、三樓外牆、中庭、屋頂外緣的半徑
OPEN = -50.0, 185.0                                              # C 形屋頂的範圍:方位由西(+x)往北(+z)量
CORE, CORE_R = np.array((-2.5, -3.5)), 7.6                       # 內圈圓塔
PLAZA = 34.0
SLIT, PANE, SOLAR = ("沿線/%s.png" % name for name in ("管理中心_直條窗", "室內_管理中心_玻璃", "管理中心_太陽能板"))
SLATE, PAVING, GRASS, CLEAR = "沿線/管理中心_屋面.png", "沿線/管理中心_鋪面.png", "沿線/草地.png", "沿線/輕軌玻璃_透明.png"
# 連通道:由東側步道繞過建物東側到三樓露台(世界座標)
WALK = [(9907, 12592), (9902, 12597), (9894, 12600.5), (9884, 12601), (9873, 12597.5), (9864.5, 12590), (9859, 12580), (9857.3, 12568), (9860, 12556), (9867.5, 12547.5), (9878, 12544), (9888, 12546), (9893, 12549.5)]
ROAD = [(9943, 12565), (9926.8, 12538.9), (9922.2, 12534), (9916.9, 12529.8), (9911, 12526.4), (9904.7, 12524), (9898.1, 12522.6), (9891.8, 12522.1), (9885.5, 12522.6), (9879.4, 12523.9), (9873.5, 12526.1),
        (9867.9, 12529.1), (9862.7, 12532.5), (9855.5, 12537.9), (9847, 12541), (9838, 12540.5), (9829, 12536)]


def ring(centre, radius, a, b, step=9.0):
    """圓弧上的點,方位 a 到 b 度"""
    t = np.radians(np.linspace(a, b, max(2, round(abs(b - a) / step) + 1)))
    return np.asarray(centre) + radius * np.c_[np.cos(t), np.sin(t)]


def wall(rows, points, y, high, texture, uv=PLAIN, thick=0.3):
    for p, q in zip(points, points[1:]):
        green.beam(rows, p, q, y, y, thick, high, texture, uv)


def disc(rows, centre, radius, y, high, texture, uv=PLAIN, step=2.0, cut=lambda x, z: False):
    """用一條條長方塊拼成的圓盤"""
    n = round(2 * radius / step)
    for i in range(n):
        z = -radius + (i + 0.5) * 2 * radius / n
        wide = 2 * math.sqrt(radius ** 2 - z ** 2)
        rows.append("building %.2f %.2f %.2f 0 0 0 %.2f %.2f %.2f %s %s" % (centre[0], y, centre[1] + z, wide, 2 * radius / n, high, texture, uv % (wide / 1.5) if "%" in uv else uv))


def sector(rows, inner, outer, a, b, y, high, texture):
    """扇形板:每 5 度一塊,相鄰兩塊的高度錯開 5 公釐,不共平面"""
    n = round((b - a) / 5)
    for i in range(n):
        t = math.radians(a + (b - a) * (i + 0.5) / n)
        way, m = np.array((math.cos(t), math.sin(t))), (inner + outer) / 2
        wide = 2 * outer * math.tan(math.radians((b - a) / n / 2))
        rows.append("building %.2f %.3f %.2f 0 %.2f 0 %.2f %.2f %.2f %s %s" % (*np.insert(way * m, 1, y + 0.005 * (i % 2)), math.degrees(math.atan2(*way)), wide, outer - inner, high, texture, PLAIN))


def textures():
    noise = np.random.default_rng(8)
    save = lambda image, path: green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/" + path)
    image = np.full((256, 128, 3), (206, 206, 202.0)) + noise.normal(0, 3, (256, 128, 1))
    image[126:130] -= 40                                         # 兩層之間的分縫
    for top, bottom in ((22, 112), (144, 236)):
        for x in (14, 54, 96):
            image[top:bottom, x:x + 14] = (66, 78, 88)
            image[top:bottom, x + 6:x + 8] = (120, 128, 134)
    save(image, SLIT)
    image = np.full((128, 128, 3), (104, 132, 148.0)) + np.linspace(26, -26, 128)[:, None, None]
    image[:, ::32] = image[:, 1::32] = image[:, 2::32] = (196, 200, 202)
    image[:5] = image[-8:] = (196, 200, 202)
    save(image, PANE)
    image = np.full((128, 128, 3), (26, 34, 54.0)) + noise.normal(0, 2, (128, 128, 1))
    image[::32] = image[:, ::21] = (150, 156, 164)
    save(image, SOLAR)
    image = np.full((128, 128, 3), (176, 172, 162.0)) + np.kron(noise.normal(0, 9, (16, 16, 1)), np.ones((8, 8, 1))) + noise.normal(0, 4, (128, 128, 1))
    image[::8] -= 16
    image[:, ::8] -= 16
    save(image, PAVING)
    save(np.full((64, 64, 3), (112, 122, 128.0)) + noise.normal(0, 2, (64, 64, 1)), SLATE)


def ground(rows):
    disc(rows, (0, 0), PLAZA, -4.5, 4.62, PAVING, "0 0 0 2 %.2f 1", step=1.0)
    disc(rows, (-11, -22.5), 7.5, 0, 0.2, GRASS, step=0.75)         # 建物南側的草地
    disc(rows, (24, 8), 3.2, 0, 0.2, GRASS, step=0.6)
    road = np.array(ROAD) - ORIGIN
    for i, (p, q) in enumerate(zip(road, road[1:])):
        more = (q - p) / math.hypot(*(q - p)) * 0.8              # 前後各加長,彎處才沒有縫
        p, q = p - more, q + more
        green.beam(rows, p, q, -4.4, -4.4, 6.5, 4.4 + 0.02 * (i % 2), "沿線/巷道.png", "0 0 0 2 4 %.2f" % (math.hypot(*(q - p)) / 3))
        for side in (-1, 1):
            shift = np.array((q - p)[::-1]) * (1, -1) / math.hypot(*(q - p)) * 3.9 * side
            green.beam(rows, p + shift, q + shift, -4.4, -4.4, 1.4, 4.5 + 0.02 * (i % 2), PAVING)


def drum(rows):
    """下兩層的圓形量體與三樓樓板"""
    points = ring((0, 0), BODY, 0, 360, 10)
    wall(rows, points, 0, FLOOR3 - 0.3, SLIT, "0 0 0 2 4 3")
    disc(rows, (0, 0), BODY - 0.05, FLOOR3 - 0.4, 0.4, WHITE, step=0.7)
    disc(rows, CORE + (0.5, 0.5), 17.8, FLOOR3 - 0.35, 0.36, WHITE, step=0.7)      # 東南側往外挑的露台
    disc(rows, (0, 1.5), COURT - 1.2, FLOOR3, 0.12, GRASS, step=0.7)               # 中庭的植栽
    green.beam(rows, np.array((19.6, 3.0)), np.array((19.6, 8.0)), 3.2, 3.2, 4.6, 0.3, WHITE)      # 西側入口的雨遮
    for z in (3.4, 7.6):
        rows.append("building 21.4 0 %.2f 0 0 0 0.3 0.3 3.2 %s %s" % (z, WHITE, PLAIN))


def crown(rows):
    """三樓玻璃、C 形屋頂與內圈圓塔"""
    a, b = OPEN
    high = TOP - FLOOR3 - 0.5
    wall(rows, ring((0, 0), GLASS, a + 3, b - 3, 8), FLOOR3, high, PANE, "0 0 0 2 4 3", 0.2)
    wall(rows, ring((0, 0), COURT + 0.8, a + 5, b - 5, 10), FLOOR3, high, PANE, "0 0 0 2 2.5 3", 0.2)
    for t in (a + 4, b - 4):                                     # C 形兩端的牆
        way = np.array((math.cos(math.radians(t)), math.sin(math.radians(t))))
        green.beam(rows, way * (COURT + 0.8), way * GLASS, FLOOR3, FLOOR3, 0.2, high, PANE, "0 0 0 2 6 3")
    sector(rows, COURT, ROOF, a, b, TOP - 0.5, 0.42, WHITE)
    sector(rows, COURT + 0.5, ROOF - 0.6, a + 1, b - 1, TOP - 0.1, 0.1, SLATE)
    wall(rows, ring(CORE, CORE_R - 0.5, 0, 360, 15), FLOOR3, high + 0.2, PANE, "0 0 0 2 2 3", 0.2)
    disc(rows, CORE, CORE_R + 0.3, TOP - 0.3, 0.42, WHITE, step=0.5)
    disc(rows, CORE, CORE_R - 0.3, TOP + 0.1, 0.06, SLATE, step=0.5)
    for t in (-24, 8, 38, 68, 98, 128, 158):                     # 太陽能板
        way = np.array((math.cos(math.radians(t)), math.sin(math.radians(t))))
        rows.append("building %.2f %.2f %.2f 0 %.2f 0 5.2 4.6 0.16 %s 0 0 0 2 8 6" % (*np.insert(way * 13.9, 1, TOP + 0.12), 90 - t, SOLAR))
    for z in (-3.0, 2.2):
        rows.append("building %.2f %.2f %.2f 0 0 0 9.6 3.6 0.16 %s 0 0 0 2 16 6" % (CORE[0], TOP + 0.2, CORE[1] + z, SOLAR))


def glow(rows):
    """屋頂與露台下緣的間接照明"""
    wall(rows, ring((0, 0), ROOF - 0.9, *OPEN, 8), TOP - 0.58, 0.08, bridge.LIGHT, thick=0.35)
    wall(rows, ring((0, 0), BODY + 0.25, -20, 200, 8), FLOOR3 - 0.5, 0.1, bridge.LIGHT, thick=0.2)
    wall(rows, ring(CORE + (0.5, 0.5), 17.6, 180, 320, 8), FLOOR3 - 0.45, 0.1, bridge.LIGHT, thick=0.2)


def walkway(rows):
    """連通道:先沿東側步道取起點高度,再緩升到三樓"""
    _, path, y, _, _ = bridge.profile(next(i for i, item in enumerate(bridge.APPROACH) if item[0] == "東側步道"))
    start = float(y[np.hypot(*(path - WALK[0]).T).argmin()]) - BASE
    s, p = bridge.walk(np.array(WALK) - ORIGIN, 4)
    p = bridge.smooth(p, 1)
    high = np.interp(s, (0, s[-1] * 0.72), (start - 0.03, FLOOR3))
    print("連通道長 %.0f 公尺,由離地 %.1f 升到 %.1f 公尺,坡度 %.1f%%" % (s[-1], start, FLOOR3, (FLOOR3 - start) / s[-1] / 0.72 * 100))
    way = np.gradient(p, axis=0)
    left = np.c_[way[:, 1], -way[:, 0]] / np.hypot(*way.T)[:, None]
    for i in range(len(p) - 1):
        a, b = p[i], p[i + 1]
        green.beam(rows, a, b, high[i] - 0.6, high[i + 1] - 0.6, 3.6, 0.6, WHITE, PLAIN)
        green.beam(rows, a, b, high[i], high[i + 1], 3.2, 0.04, bridge.PATH, PLAIN)
        for side in (-1, 1):
            if i < 2 or side == outside(p[i], left[i]) * -1 and s[i] > s[-1] * 0.72:
                continue                                         # 起點接步道、終段接露台的一側不設欄杆
            u, v = a + left[i] * 1.65 * side, b + left[i + 1] * 1.65 * side
            green.beam(rows, u, v, high[i], high[i + 1], 0.08, 1.0, CLEAR, PLAIN)
            green.beam(rows, u, v, high[i] + 1.0, high[i + 1] + 1.0, 0.1, 0.08, WHITE, PLAIN)
        if i % 3 == 2 and np.hypot(*a) > BODY + 2:
            rows.append("cylinder %.2f 0 %.2f 0 0 0 0.45 %.2f %s %s" % (a[0], a[1], high[i] - 0.5, WHITE, PLAIN))


def outside(p, left):
    """離開建物中心的是左側(1)還是右側(-1)"""
    return 1 if (p - CORE) @ left > 0 else -1


def parking(rows):
    """環道內東側的停車格與車輛"""
    body, top = {}, {}
    for x, first, last in ((-28.8, -9, 11),):
        z = np.arange(first, last + 0.1, 2.5)
        for k in z:
            rows.append("building %.2f 0.1 %.2f 0 0 0 5 0.12 0.05 %s %s" % (x, k - 1.25, WHITE, PLAIN))
            if rng.random() < 0.7:
                color, turn = ("白", "黑", "灰", "銀")[rng.integers(4)], 90 + 180 * rng.integers(2)
                body.setdefault(color, []).append("flexroof %.2f 0.3 %.2f 0 %d 0 1.78 4.4 1.66 4.24 .86 0 0 沿線/汽車_%s.png" % (x, k, turn, color))
                top.setdefault(color, []).append("flexroof %.2f 1.16 %.2f 0 %d 0 1.6 2.8 1.24 1.6 .56 0 0 沿線/汽車_%s_車頂.png" % (x, k, turn, color))
    for group in (body, top):
        for part in group.values():
            rows += part


def planting(rows):
    """環道內緣與南側草地的小樹"""
    for t in (*range(-128, -84, 11), *range(108, 150, 14)):
        p = ring((0, 0), 31.5 if t > 0 else 30.5, t, t + 1)[0]
        rows.append("tree %.1f 0.1 %.1f %.1f 沿線/樹_闊葉.png" % (*p, rng.uniform(3.2, 4.6)))


def main():
    textures()
    rows = ["#橋梁管理中心:淡江大橋淡水端匝環道中間的管理中心(獨立子場景),由 tools/scene_gen/tj_centre.py 產生",
            "#平面量自國土測繪中心 2024 年正射影像,位置核對 © OpenStreetMap contributors (ODbL);3 層、高 11.4 公尺依新聞報導,立面依公路局示意圖,樓層高度與窗格為估計",
            "farview %d" % bridge.FAR_VIEW]
    for title, build in (("廣場與車道", ground), ("一二樓", drum), ("三樓與屋頂", crown), ("間接照明", glow), ("連通道", walkway), ("停車格", parking), ("樹", planting)):
        part = []
        build(part)
        part.sort(key=lambda row: (row.split()[0], [t for t in row.split() if t.startswith("沿線/")][0]))
        rows += ["#" + title] + part
    green.write("橋梁管理中心.txt", rows)


if __name__ == "__main__":
    main()
