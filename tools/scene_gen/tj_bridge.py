"""淡江大橋.txt:淡水河口的單塔不對稱斜張橋(世界座標子場景)。

橋面輪廓、車道、匝道與橋塔位置: © OpenStreetMap contributors (ODbL);主跨 450、背跨 175、塔高 211 公尺依新聞報導;
橋塔分腳、鋼纜範圍與橋墩形狀依實景照片。橋面高度、鋼纜數量、橋墩間距與八里端往南的延伸段為估計。先跑 bc.py。
檔頭的 farview 讓橋在一般可視距離外也看得到,淡水線竹圍以北與淡海輕軌全線都在範圍內,天空圖因此不畫大橋。scene.txt 與 scene_淡海輕軌.txt 共用。
"""
import math

import numpy as np
from scipy.spatial import cKDTree

import bc
import dh as green
from bc_bridge import WHITE, ground, rod
from dh import PLAIN, STEEL, WALL

ZERO = green.ground.ZERO
FAR_VIEW = 6000
TOWER, PEAK = np.array((10106.0, 12135.0)), 211.0
MAIN, BACK = 450.0, 175.0
CONCRETE, ROAD, PATH = "沿線/淡江大橋_塔.png", "沿線/淡江大橋_車道.png", "沿線/淡江大橋_步道.png"
# 橋面兩緣,由淡水往八里
EAST = [(10008, 12423), (10060, 12177), (10076, 12107), (10093, 12035), (10211, 11614), (10219, 11587), (10231, 11551), (10250, 11507),
        (10270, 11466), (10293, 11427), (10314, 11397), (10342, 11361), (10382, 11320), (10433, 11275), (10485, 11231), (10586, 11145),
        (10690, 11054), (10771, 10989), (11160, 10675)]
WEST = [(10054, 12437), (10127, 12195), (10146, 12129), (10166, 12047), (10257, 11624), (10265, 11596), (10276, 11562), (10291, 11526),
        (10307, 11495), (10327, 11463), (10347, 11431), (10368, 11404), (10393, 11376), (10419, 11349), (10458, 11313), (10514, 11266),
        (10617, 11181), (10723, 11089), (10800, 11021), (11186, 10706)]
LEVEL = (-310, 22.5), (-175, 25.2), (0, 26), (300, 25.5), (700, 21), (1350, 13), (1900, 7)      # 離橋塔的里程與橋面標高
# 淡水端各自落地的車道:(名稱, 寬, 貼圖, 護欄在哪一側, 路線);里程 0 在主橋面北端
APPROACH = [
    ("往八里車道", 11.0, ROAD, (-1,), [(10020, 12432), (9998, 12491), (9986, 12517), (9969, 12547), (9948, 12578), (9927, 12607), (9909, 12630), (9878, 12662), (9856, 12685)]),
    ("往淡水車道", 11.0, ROAD, (1,), [(10038, 12432), (10015, 12494), (9998, 12528), (9982, 12556), (9965, 12582), (9946, 12608), (9925, 12635), (9905, 12658), (9884, 12678), (9862, 12696)]),
    ("公車專用道", 7.0, ROAD, (), [(10029, 12432), (10012, 12482), (10002, 12505), (9992, 12523), (9976, 12549), (9958, 12576), (9936, 12605), (9914, 12630), (9878, 12673)]),
    ("西側步道", 5.0, PATH, (1,), [(10053, 12435), (10042, 12465), (10031, 12491), (10022, 12519), (10016, 12545), (10010, 12564), (10005, 12586), (10014, 12617), (10035, 12651), (10064, 12700)]),
    ("東側步道", 5.0, PATH, (-1,), [(10008, 12423), (9990, 12466), (9971, 12498), (9949, 12526), (9935, 12544), (9919, 12570), (9903, 12600), (9886, 12632), (9863, 12658)]),
    ("西側匝道", 6.5, ROAD, (-1, 1), [(10047, 12428), (10038, 12461), (10027, 12491), (10011, 12530), (10001, 12559), (9998, 12577), (10000, 12593), (10009, 12617), (10032, 12653)]),
    ("東側匝道", 6.5, ROAD, (-1, 1), [(10013, 12430), (9996, 12472), (9971, 12518), (9955, 12541), (9934, 12573), (9917, 12595), (9901, 12605), (9882, 12609), (9869, 12607), (9856, 12602), (9845, 12594), (9834, 12576)]),
]


def walk(points, step):
    """折線每 step 公尺一點:里程與座標"""
    points = np.asarray(points, float)
    along = np.r_[0, np.hypot(*np.diff(points, axis=0).T).cumsum()]
    s = np.linspace(0, along[-1], max(2, round(along[-1] / step) + 1))
    return s, np.c_[np.interp(s, along, points[:, 0]), np.interp(s, along, points[:, 1])]


def smooth(values, reach):
    """頭尾不動的移動平均"""
    pad = np.concatenate([2 * values[:1] - values[reach:0:-1], values, 2 * values[-1:] - values[-2:-reach - 2:-1]])
    kernel = np.hanning(2 * reach + 3)[1:-1]
    return np.stack([np.convolve(column, kernel / kernel.sum(), "valid") for column in pad.T], 1)


def centre():
    """橋中線:[離橋塔的里程(往八里為正), x, z, 半寬]"""
    _, east = walk(EAST, 5)
    _, west = walk(WEST, 5)
    across = west[cKDTree(west).query(east)[1]]
    rows = smooth(np.c_[(east + across) / 2, np.hypot(*(across - east).T) / 2], 8)
    s = np.r_[0, np.hypot(*np.diff(rows[:, :2], axis=0).T).cumsum()]
    return np.c_[s - s[np.hypot(*(rows[:, :2] - TOWER).T).argmin()], rows]


LINE = centre()


def height(s):
    """橋面的場景高度"""
    knots, levels = np.array(LEVEL, float).T
    return float(np.interp(np.linspace(s - 60, s + 60, 9), knots, levels).mean()) - ZERO


def half(s):
    return float(np.interp(s, LINE[:, 0], LINE[:, 3]))


def spot(s, left, y):
    """里程 s、往八里方向左側 left、場景高度 y 的點"""
    at = lambda k: np.array([np.interp(k, LINE[:, 0], LINE[:, i]) for i in (1, 2)])
    way = at(min(s + 4, LINE[-1, 0])) - at(max(s - 4, LINE[0, 0]))
    way /= math.hypot(*way)
    p = at(s) + np.array((way[1], -way[0])) * left
    return np.array((p[0], y, p[1]))


def textures():
    noise = np.random.default_rng(6)
    save = lambda image, name: green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/%s" % name)
    image = np.full((256, 128, 3), (214, 208, 196.0)) + noise.normal(0, 3, (256, 128, 1)) + noise.normal(0, 4, (1, 128, 1))
    image[::64] -= 26                                            # 每 4 公尺一道施工縫
    save(image, CONCRETE)
    image = np.full((128, 256, 3), (92, 94, 97.0)) + noise.normal(0, 5, (128, 256, 1))
    image[:, (6, 7, 248, 249)] = (226, 226, 222)
    image[:56, 126:129] = (226, 226, 222)
    save(image, ROAD)
    image = np.full((64, 64, 3), (168, 172, 174.0)) + noise.normal(0, 4, (64, 64, 1))
    save(image, PATH)


def deck(rows):
    first, last = LINE[0, 0], LINE[-1, 0]
    steps = np.linspace(first, last, round((last - first) / 16) + 1)
    for a, b in zip(steps, steps[1:]):
        ya, yb = height(a), height(b)
        wide = half(a) + half(b)

        def put(edge, width, y, high, texture, uv, side=1):
            """edge 是離橋面外緣的距離;None 為橋中央"""
            la, lb = (0, 0) if edge is None else (side * (half(a) - edge), side * (half(b) - edge))
            p, q = spot(a, la, 0), spot(b, lb, 0)
            green.beam(rows, p[[0, 2]], q[[0, 2]], ya + y, yb + y, width, high, texture, uv)

        put(None, wide, -0.9, 0.9, WHITE, "0 0 0 2 %.1f 4" % (wide / 4))
        put(None, wide * 0.72, -2.2, 1.3, WHITE, "0 0 0 2 %.1f 4" % (wide / 4))
        put(None, wide * 0.42, -3.6, 1.4, WHITE, "0 0 0 2 %.1f 4" % (wide / 4))
        for side in (-1, 1):
            put(16, 11.0, 0, 0.06, ROAD, "0 0 0 2 4 3", side)
            put(3.4, 5.4, 0, 0.1, PATH, PLAIN, side)
            put(0.35, 0.5, 0, 1.35, WHITE, PLAIN, side)
            put(9.8, 0.3, 0, 0.95, WHITE, PLAIN, side)
            put(22.2, 0.3, 0, 0.95, WHITE, PLAIN, side)


def tower(rows):
    """前後兩腳在橋面上方合攏;橫向在底部外張"""
    levels = np.r_[np.linspace(-8, 85, 16), np.linspace(85, PEAK - ZERO, 18)[1:]]
    apart = lambda y: float(np.interp(y, (-8, 20, 50, 85, 205), (6.4, 5.4, 3.4, 2.0, 1.4)))       # 兩腳中心離塔中心
    thick = lambda y: float(np.interp(y, (-8, 20, 50, 85, 205), (5.0, 4.8, 4.4, 4.0, 2.8)))
    wide = lambda y: float(np.interp(y, (-8, 12, 30, 50, 85, 205), (19, 16.5, 12.5, 10.2, 8.6, 5.0)))
    for a, b in zip(levels, levels[1:]):
        for side in (-1, 1):
            m = (a + b) / 2
            rod(rows, spot(side * apart(a), 0, a), spot(side * apart(b), 0, b), wide(m), thick(m), CONCRETE, "0 0 0 2 %.2f 3" % (wide(m) / 2))
    top = spot(0, 0, PEAK - ZERO)
    rows.append("building %.2f %.2f %.2f 0 0 0 0.4 0.4 3 %s %s" % (*top, STEEL, PLAIN))


def cables(rows):
    """扇形鋼纜:塔上標高 120 到 192 公尺,下端接在車道與步道之間"""
    for reach, count in ((MAIN, 28), (-BACK, 22)):
        for i in range(count):
            t = (i + 1) / count
            s = math.copysign(12, reach) + (reach - math.copysign(12, reach)) * t
            y = 118 + 74 * t - ZERO
            for side in (-1, 1):
                foot, top = spot(s, side * (half(s) - 7.6), height(s)), spot(math.copysign(2, reach), side * 2.2, y)
                rod(rows, foot, top, 0.3, 0.3, WHITE)
                rod(rows, foot, foot + (top - foot) * 5 / np.linalg.norm(top - foot), 0.7, 0.7, WHITE)       # 下端的套管


def lamps(rows):
    for s in np.arange(LINE[0, 0] + 12, LINE[-1, 0] - 400, 28.0):
        for side in (-1, 1):
            low, high = (spot(s, side * (half(s) - edge), height(s) + y) for edge, y in ((9.0, 0), (10.6, 8.2)))
            rod(rows, low, high, 0.24, 0.24, WHITE)
            rod(rows, high, spot(s, side * (half(s) - 13.4), height(s) + 8.5), 0.24, 0.2, WHITE)


def seabed(p):
    """陸上取地面、河裡取海底;格網以南都是河面"""
    inside = bc.GRID_Z[0] < p[1] < bc.GRID_Z[-1]
    return min(ground(*p) - 1.0 if inside else -9.0, height(0))


def piers(rows):
    def leg(s, lean, across, wide, thick):
        """上端往 lean 方向偏的牆式橋墩"""
        top = height(s) - 3.4
        p = spot(s, across, 0)
        rod(rows, spot(s, across, min(seabed(p[[0, 2]]), bc.SEA - 2)), spot(s + lean, across, top), wide, thick, CONCRETE, "0 0 0 2 4 3")

    for s in (-62, -118):                                        # 背跨下的兩組 V 形墩
        for lean in (-7, 7):
            leg(s + lean * 0.25, lean, 0, half(s) * 0.8, 2.6)
    leg(-BACK - 4, -4, 0, half(-BACK) * 0.8, 3.4)
    for s in (-BACK - 66, *np.arange(MAIN, LINE[-1, 0], 72.0)):
        leg(s, 0.05, 0, half(s) * 0.8, 3.0)


def approaches(rows):
    """各車道由主橋面北端降到地面;離地不到 3.5 公尺的部分改用擋土牆"""
    start = height(LINE[0, 0])
    for n, (name, width, texture, sides, points) in enumerate(APPROACH):
        s, p = walk(points, 12)
        p = smooth(p, min(2, len(p) - 2))
        land = [float(ground(*q)) for q in p]
        t = np.clip(s / s[-1], 0, 1)
        y = start + (land[-1] + 0.12 - start) * np.interp(t, (0, .12, .88, 1), (0, .07, .93, 1))
        y = np.maximum(y, np.array(land) + 0.12) + 0.012 * n     # 並排處錯開,不共平面
        way = np.gradient(p, axis=0)
        way /= np.hypot(*way.T)[:, None]
        left = np.c_[way[:, 1], -way[:, 0]]
        for i in range(len(p) - 1):
            free = min(y[i] - land[i], y[i + 1] - land[i + 1])
            green.beam(rows, p[i], p[i + 1], y[i], y[i + 1], width, 0.06, texture, "0 0 0 2 4 3")
            deep = 1.5 if free > 3.5 else max(y[i] - land[i], y[i + 1] - land[i + 1]) + 0.6
            green.beam(rows, p[i], p[i + 1], y[i] - deep, y[i + 1] - deep, width + 0.3, deep, WALL)
            for side in sides:                                   # 路線方向與橋的里程相反,這裡以路線左側為 -1
                if len(sides) == 2 and s[i] < 75:
                    continue                                     # 匝道剛分岔的地方不設護欄
                shift = left[i:i + 2] * -side * (width / 2)
                green.beam(rows, p[i] + shift[0], p[i + 1] + shift[1], y[i], y[i + 1], 0.35, 1.0, WALL)
            if free > 3.5 and i % 3 == 1:
                low = land[i] - 1.0
                rows.append("building %.2f %.2f %.2f 0 %.2f 0 %.2f 1.8 %.2f %s 0 0 0 2 4 3" % (
                    p[i][0], low, p[i][1], math.degrees(math.atan2(*way[i])), min(width * 0.5, 4), y[i] - 1.4 - low, CONCRETE))


def main():
    textures()
    print("橋長(含延伸) %.0f 塔里程 0 對應 %s" % (LINE[-1, 0] - LINE[0, 0], spot(0, 0, 0)[[0, 2]].round(1)), "塔處半寬 %.1f 主跨端半寬 %.1f" % (half(0), half(MAIN)))
    rows = ["#淡江大橋:淡水河口的單塔不對稱斜張橋(世界座標子場景),由 tools/scene_gen/tj_bridge.py 產生",
            "#橋面輪廓與橋塔位置: © OpenStreetMap contributors (ODbL);跨徑與塔高依新聞報導,橋面高度、鋼纜數量與橋墩為估計",
            "farview %d" % FAR_VIEW]
    for title, build in (("橋面", deck), ("橋墩", piers), ("淡水端引道與匝道", approaches), ("橋塔", tower), ("鋼纜", cables), ("路燈", lamps)):
        part = []
        build(part)
        part.sort(key=lambda row: [t for t in row.split() if t.startswith("沿線/")][0])
        rows += ["#" + title] + part
    green.write("淡江大橋.txt", rows)


if __name__ == "__main__":
    main()
