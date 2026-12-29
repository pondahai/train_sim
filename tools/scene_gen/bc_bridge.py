"""藍海橋.txt:淡海輕軌跨過公司田溪出海口的拱橋(世界座標子場景)。

全長 120.7 公尺、最大拱高 25 公尺依新北市捷運局;拱腳位置、九道橫梁與東南側的自行車道依 2024 年正射影像,
兩片拱肋往內傾、斜向吊索與護欄高度依前方展望影片與空拍。拱肋斷面、吊索間距與橋面厚度為估計。先跑 bc.py。
"""
import math

import numpy as np

import bc
import dh as green
from dh import PLAIN, STEEL, WALL

line = bc.line
FIRST, LAST = bc.ARCH
RISE, FOOT, CROWN = 25.0, 7.1, 3.0               # 拱高、拱腳與拱頂離橋中線的距離
WHITE = "沿線/藍海橋_鋼.png"
PARAPET = 5.4                                    # 護欄離橋中線
PATH = 9.0, 12.4                                 # 自行車道的內外緣
MIDDLE = lambda s: line.gap(s) / 2


def spot(s, left, high):
    """離橋中線 left、比軌道高 high 的點(x, 高, z)"""
    p = line.off(s, MIDDLE(s) + left)
    return np.array((p[0], line.yt(s) + high, p[1]))


def rod(rows, p, q, wide, tall, texture, uv=PLAIN, roll=0.0):
    """空間中任兩點之間的方桿"""
    d = q - p
    flat = math.hypot(d[0], d[2])
    m = (p + q) / 2
    pitch, yaw = math.degrees(math.atan2(d[1], flat)), math.degrees(math.atan2(d[0], d[2]))
    r = math.radians(pitch)                                      # 方塊以底面定位,往下移半個厚度
    m = m - np.array((-math.sin(r) * d[0] / max(flat, 1e-6), math.cos(r), -math.sin(r) * d[2] / max(flat, 1e-6))) * tall / 2
    rows.append("building %.2f %.2f %.2f %.2f %.2f %.4g %.2f %.2f %.2f %s %s" % (*m, pitch, yaw, roll, wide, math.sqrt(d @ d) + 0.05, tall, texture, uv))


def rib(t, side):
    """拱肋中心;t 從 0 到 1"""
    high = RISE * (1 - (2 * t - 1) ** 2) - 0.6 * (abs(2 * t - 1) > 0.999)
    return spot(FIRST + (LAST - FIRST) * t, side * (FOOT + (CROWN - FOOT) * high / RISE), high)


def textures():
    noise = np.random.default_rng(2)
    save = lambda image, name: green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/%s.png" % name)
    image = np.full((128, 128, 3), (206, 212, 216.0)) + noise.normal(0, 2, (128, 128, 1))
    image[:, :2] -= 22                                           # 鋼箱的分段接縫
    save(image, "藍海橋_鋼")
    image = np.full((64, 128, 3), (120, 106, 96.0)) + noise.normal(0, 5, (64, 128, 1))
    image[:, 62:66] = (226, 206, 90)
    save(image, "藍海橋_自行車道")


def deck(rows):
    bar, gap = line.bar, line.gap
    steps = np.linspace(FIRST, LAST, 13)
    for a, b in zip(steps, steps[1:]):
        ga, gb = MIDDLE(a), MIDDLE(b)
        put = lambda u, wide, y, high, texture, uv=None: bar(rows, a, b, ga + u, gb + u, wide, y, high, texture, uv)
        put(0, 2 * PARAPET + 0.3, -0.75, 0.75, WALL)
        for side in (-1, 1):                                     # 兩側的鋼縱梁,拱肋與吊索接在上面
            put(side * FOOT, 1.5, -2.1, 1.9, WHITE, "0 0 0 2 2 4")
            put(side * (PARAPET + 0.65), 1.2, -0.75, 0.3, WHITE, "0 0 0 2 1 4")
            put(side * PARAPET, 0.28, -0.75, 1.8, "沿線/藍海橋_護欄.png", "0 0 0 2 %.2f 3" % (b - a))
            for y in (0.55, 0.95):
                put(side * (PARAPET - 0.6), 0.05, y, 0.05, STEEL, PLAIN)
        for s in np.arange(a, b, 3.0):
            for side in (-1, 1):
                bar(rows, s, s + 0.06, MIDDLE(s) + side * (PARAPET - 0.6), MIDDLE(s) + side * (PARAPET - 0.6), 0.06, 0, 1.0, STEEL, PLAIN)
        m = (a + b) / 2                                          # 橫梁
        bar(rows, m - 0.35, m + 0.35, MIDDLE(m), MIDDLE(m), 2 * FOOT, -1.7, 0.95, WHITE, PLAIN)
        bar(rows, m - 0.25, m + 0.25, MIDDLE(m) + 10.0, MIDDLE(m) + 10.0, 4.8, -1.1, 0.5, WHITE, PLAIN)


def cycleway(rows):
    """東南側外掛的自行車道,比軌道面略低;兩端各有一段引道"""
    bar = line.bar
    inner, outer = PATH
    steps = np.linspace(FIRST - 34, LAST + 36, 21)
    for a, b in zip(steps, steps[1:]):
        drop = [-0.55 - 0.035 * max(FIRST - s, s - LAST, 0) for s in (a, b)]
        ya, yb = (line.yt(s) + v for s, v in zip((a, b), drop))
        ga, gb = MIDDLE(a), MIDDLE(b)
        put = lambda u, wide, y, high, texture, uv=None: line.beam(rows, line.off(a, ga + u), line.off(b, gb + u), ya + y, yb + y, wide, high, texture, uv)
        put((inner + outer) / 2, outer - inner, 0, 0.1, "沿線/藍海橋_自行車道.png", "0 0 0 2 4 3")
        put((inner + outer) / 2, outer - inner + 0.3, -0.5, 0.5, WALL)
        for u in (inner, outer):
            for y in (0.45, 0.8, 1.15):
                put(u, 0.05, y, 0.05, STEEL, PLAIN)
        for s in np.arange(a, b, 2.5):
            y = float(np.interp(s, (a, b), (ya, yb)))
            for u in (inner, outer):
                p = line.off(s, MIDDLE(s) + u)
                rows.append("building %.2f %.2f %.2f 0 0 0 0.07 0.07 1.2 %s %s" % (p[0], y, p[1], STEEL, PLAIN))
        if a < FIRST - 1 or b > LAST + 1:                        # 引道橋墩
            s = (a + b) / 2
            p = line.off(s, MIDDLE(s) + (inner + outer) / 2)
            low = ground(*p) - 1.0
            top = min(ya, yb) - 0.5
            if top - low > 1.4 and round(s) % 2 == 0:
                bar(rows, s - 0.4, s + 0.4, MIDDLE(s) + 10.7, MIDDLE(s) + 10.7, 1.6, 0, top - low, ground_y=low)


def ground(x, z):
    height = bc.heights()[0]
    return float(green.bilinear(bc.GRID_X[0], bc.GRID_Z[0], 10.0, height, np.asarray(x), np.asarray(z)))


def arch(rows):
    n = 28
    ts = (1 - np.cos(np.linspace(0, math.pi, n + 1))) / 2 * 0.35 + np.linspace(0, 1, n + 1) * 0.65   # 拱腳附近切得較密
    tilt = math.degrees(math.atan2(FOOT - CROWN, RISE))
    for side in (-1, 1):
        for a, b in zip(ts, ts[1:]):
            size = 1.75 - 0.55 * math.sin(math.pi * (a + b) / 2)
            rod(rows, rib(a, side), rib(b, side), 1.25, size, WHITE, "0 0 0 2 2 3", roll=-side * tilt * 0.6)
    for t in np.linspace(0.19, 0.81, 9):                         # 九道橫梁
        rod(rows, rib(t, -1), rib(t, 1), 0.9, 0.8, WHITE, "0 0 0 2 2 3")


def hangers(rows):
    """吊索:下端等距接在縱梁,上端往橋中央偏,看起來略呈斜向"""
    for side in (-1, 1):
        for t in np.linspace(0.09, 0.91, 17):
            top = rib(0.5 + (t - 0.5) * 0.9, side)
            foot = spot(FIRST + (LAST - FIRST) * t, side * FOOT, -0.2)
            rod(rows, foot, top, 0.1, 0.1, WHITE)


def abutments(rows):
    for s, way in ((FIRST, -1), (LAST, 1)):
        a, b = sorted((s, s + way * 3.0))
        low = min(ground(*line.off(s, MIDDLE(s) + u)) for u in (-7, 0, 7)) - 3.0
        line.bar(rows, a, b, MIDDLE(a), MIDDLE(b), 2 * FOOT + 1.8, 0, line.yt(s) - 0.8 - low, ground_y=low)


def main():
    textures()
    rows = ["#藍海橋:淡海輕軌跨過公司田溪出海口的拱橋(世界座標子場景),由 tools/scene_gen/bc_bridge.py 產生",
            "#全長與拱高依新北市捷運局資料,拱腳、橫梁與自行車道位置依正射影像,其餘細部為估計"]
    for title, build in (("橋面", deck), ("自行車道", cycleway), ("橋台", abutments), ("拱肋與橫梁", arch), ("吊索", hangers)):
        part = []
        build(part)
        part.sort(key=lambda row: [t for t in row.split() if t.startswith("沿線/")][0])     # 同貼圖排在一起,減少批次
        rows += ["#" + title] + part
    green.write("藍海橋.txt", rows)


if __name__ == "__main__":
    main()
