"""
竹圍站與周邊,產生三個獨立場景檔(都用世界座標匯入)與 竹圍_*.png 貼圖:
  竹圍站.txt       側式月台、站房、玻璃斜頂的一號出口、二號出口、跨線連通道;月台沿 scene.txt 目前的軌道彎曲
  竹圍站天橋.txt   跨民權路的鋼桁架天橋與兩端樓梯
  竹圍站周邊.txt   民權路(車道、分隔島、標線)、站北與站東路口的斑馬線與號誌、人行道、房屋、行道樹、車輛

平面量自國土測繪中心 2024 年正射影像;影像上的屋頂往西偏約高度的 0.3 倍,已扣除。房屋外框、高度在 zw_bld.json
(國土測繪中心三維建物模型)。一號出口與天橋外形依 2009 年照片。高度、柱位、樓梯級數、車輛、樹與房屋立面是示意;
地面維持平地(實際東側比西側高約 1.5 公尺)。

會刪掉 道路_北投至淡水.txt、房屋_北投至淡水.txt、軌旁_北投至淡水.txt 同範圍的舊物件;rds.py、hs.py、gnd.py、ter.py 重跑後
要再跑一次。軌道改了也要重跑,之後跑 near.py。參數 --tex 只重畫貼圖。
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = ["tools", "."]
T = "textures/沿線/"
ANCHOR = " 25.0657556 121.5181223"
rng = np.random.default_rng(26)

# 民權路橫斷面:(z, 西側路緣 x, 分向線 x, 東側路緣 x);兩端接既有道路
ROAD = [(7736.5, 5886.1, 5875, 5863.9), (7760, 5886, 5872, 5860), (7780, 5883, 5867.5, 5856.5), (7800, 5880.3, 5863, 5852.5),
        (7812, 5878.8, 5861, 5850), (7830, 5875, 5858.3, 5846), (7850, 5872.7, 5856, 5840), (7865, 5869.5, 5854.8, 5837),
        (7880, 5867.5, 5854, 5835), (7895, 5868.5, 5855, 5836), (7906, 5869.5, 5857, 5840.5), (7920, 5871.5, 5859.3, 5842),
        (7935, 5874, 5860.5, 5845), (7945, 5876, 5862, 5846.5), (7960, 5879, 5865.3, 5849.5), (7975, 5882, 5869, 5854.5),
        (7990, 5886.6, 5873, 5859.7), (8000, 5890.2, 5876.2, 5864), (8020, 5894.3, 5880.5, 5868), (8035, 5898, 5884.5, 5871.8),
        (8053, 5901.9, 5890, 5877.5)]
ISLANDS = [(7738, 7812), (8001, 8053)]                     # 分隔島
GAPS = [(7868, 7912), (7942, 7981), (7997, 8001)]          # 路口內不畫車道線
TOP = -.15                                                 # 路面高度
# 斑馬線:(兩端 x z, 寬)
ZEBRAS = [((5868.8, 7905), (5842, 7907.4), 5), ((5881.6, 7970.6), (5855.8, 7977.2), 5),
          ((5849.6, 7966.4), (5844.3, 7955.2), 3), ((5829.8, 7869.8), (5829.4, 7885), 3)]
STOPS = [((5869.6, 7910.8), (5857.8, 7912)), ((5889.6, 7998), (5877, 8001)), ((5860.2, 7943.4), (5847, 7946)), ((5853.8, 7900), (5842, 7901))]
# 號誌:(桿 x z, 橫臂末端 x z, 面向的航向)
SIGNALS = [(5870.8, 7903, 5863.5, 7903.6), (5840, 7911, 5847.5, 7910.2), (5883.4, 7969, 5876, 7970.6), (5853.4, 7978.8, 5861, 7977),
           (5891.6, 7999.6, 5884, 8001), (5845.4, 7947, 5853, 7945)]
SIDE_ROADS = [((5850, 7958), (5821, 7964.4), 10), ((5838, 7881), (5828.5, 7875.4), 10), ((5870.6, 8024.6), (5865.5, 8025.8), 6)]
OUT_STATION, OUT_BRIDGE, OUT_TOWN = "竹圍站.txt", "竹圍站天橋.txt", "竹圍站周邊.txt"


def textures():
    font = lambda n: ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", n)
    g = Image.new("RGB", (512, 512), (70, 108, 128))        # 玻璃斜頂:4 格一張
    d = ImageDraw.Draw(g)
    for i in range(4):
        for j in range(4):
            k = int(rng.integers(-10, 12))
            d.rectangle((i * 128, j * 128, i * 128 + 127, j * 128 + 127), fill=(72 + k, 112 + k, 134 + k))
    for v in range(0, 513, 128):
        d.line((v, 0, v, 511), fill=(222, 226, 224), width=9)
        d.line((0, v, 511, v), fill=(206, 212, 210), width=6)
    g.save(T + "竹圍_玻璃頂.png")
    g = Image.new("RGBA", (256, 256), (150, 146, 134, 0))   # 天橋側面一格:直桿、X 形斜撐
    d = ImageDraw.Draw(g)
    for a, b in (((30, 20), (226, 236)), ((226, 20), (30, 236))):
        d.line((a, b), fill=(196, 194, 184, 255), width=17)
        d.line((a, b), fill=(168, 165, 154, 255), width=5)
    for x in (0, 236):
        d.rectangle((x, 0, x + 20, 255), fill=(176, 172, 160, 255))
    for x, y in ((26, 14), (204, 14), (26, 206), (204, 206)):
        d.rectangle((x, y, x + 26, y + 36), fill=(156, 152, 140, 255))
    g.save(T + "竹圍_天橋桁架.png")
    a = np.full((128, 256, 3), (178., 176, 166)) + rng.normal(0, 3, (128, 256, 1))
    a[:6] *= .8
    a[-6:] *= .72
    Image.fromarray(a.clip(0, 255).astype("uint8")).save(T + "竹圍_天橋鋼.png")
    a = np.full((128, 256, 3), (176., 180, 182)) + rng.normal(0, 3, (128, 256, 1))
    a[:, ::64] *= .7
    a[:, 1::64] *= .85
    Image.fromarray(a.clip(0, 255).astype("uint8")).save(T + "竹圍_銀頂.png")
    g = Image.new("RGBA", (256, 64), (228, 228, 222, 0))    # 斑馬線:一張四條
    d = ImageDraw.Draw(g)
    for x in range(0, 256, 64):
        d.rectangle((x + 14, 0, x + 48, 63), fill=(226, 226, 220, 255))
    g.save(T + "竹圍_斑馬線.png")
    g = Image.new("RGB", (512, 96), (138, 112, 92))         # 門楣站名
    d = ImageDraw.Draw(g)
    d.text((256, 40), "竹圍站", (226, 216, 198), font=font(56), anchor="mm")
    d.text((256, 80), "Zhuwei Station", (214, 204, 186), font=font(20), anchor="mm")
    g.save(T + "竹圍_門楣.png")
    g = Image.new("RGB", (256, 128), (26, 28, 30))          # 橫式號誌
    d = ImageDraw.Draw(g)
    for i, c in enumerate(((70, 20, 18), (80, 62, 20), (50, 236, 130))):
        d.ellipse((14 + i * 80, 30, 82 + i * 80, 98), fill=c)
    g.save(T + "竹圍_號誌.png")


def sheet(name, title):
    return ["#" + title, "#由 tools/scene_gen/zw.py 產生;平面量自國土測繪中心正射影像與三維建物模型,高度與細部為示意"]


def tidy(rows):
    """同一種指令、同一張貼圖排在一起,繪製批次才少"""
    head = [r for r in rows if r.startswith("#")][:2]
    body = [r for r in rows if not r.startswith("#")]
    pick = lambda r: next((w for w in r.split() if w.endswith((".png", ".jpg"))), "")
    return head + sorted(body, key=lambda r: (r.split()[0], pick(r)))


def save(name, rows):
    open(name, "w", encoding="utf-8", newline="").write("\n".join(tidy(rows)) + "\n")
    print(name, len(rows))


def beam(a, b, width, high, texture, uv, extra=0.0):
    """由 a 到 b(x y z,y 是底面)的長方塊"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d, m = b - a, (a + b) / 2
    flat = math.hypot(d[0], d[2])
    return "building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.3f %s %s" % (
        m[0], m[1], m[2], math.degrees(math.atan2(d[1], flat)), math.degrees(math.atan2(d[0], d[2])),
        width, math.hypot(flat, d[1]) + extra, high, texture if "/" in texture or texture == "月台地板.png" else "沿線/" + texture, uv)


FLAT = "0 0 0 2 4 3"


# ---------------------------------------------------------------- 車站
def load_station_kit():
    """借用 sta.py 的零件函式,軌道換成 scene.txt 目前的線形"""
    import scene_cli
    path = os.path.join(HERE, "sta.py")
    kit = {"__file__": path, "__name__": "kit"}
    exec(open(path, encoding="utf-8").read().split("SPEC=[")[0], kit)
    scene, _ = scene_cli.parse("scene.txt")
    lines = []
    for route in scene_cli.split_routes(scene)[:2]:
        rows, s = [], 0.0
        for _, g in route:
            for t in np.arange(0, g.length, 1.0):
                p, f = g.get_position_orientation(t)
                if 7600 < p[2] < 8200 and 5800 < p[0] < 6000:
                    rows.append((p[0], 0, p[2], math.atan2(f[1], f[0]), 0, 1, 0))
        rows = np.array(rows)
        rows[1:, 6] = np.cumsum(np.hypot(np.diff(rows[:, 0]), np.diff(rows[:, 2])))
        lines.append(rows)
    kit["fo"], kit["fi"] = lines
    return kit


def station():
    k = load_station_kit()
    fo = k["fo"]
    s = k["St"]("竹圍", fo[0, 6], True)
    s.p, s.h = np.zeros(2), math.pi / 2                    # 直接輸出世界座標
    at = lambda z: float(np.interp(z, fo[:, 2], fo[:, 6]))  # 世界 z → 沿軌里程
    tile, O, K, PL, WALL = k["tile"], k["O"], k["K"], k["PL"], k["WALL"]
    a, b, h0, h1, l0, l1 = (at(z) for z in (7810, 7951, 7857, 7885, 7893, 7900.5))
    g0, g1 = at(7863.4), at(7878.6)                        # 一號出口玻璃斜頂
    w0, w1, e2 = at(7838.5), at(7903), at(7866)            # 西側加寬的屋頂、二號出口
    for side in "RL":
        k["platform"](s, side, a, b)
        k["gable"](s, side, a, -1)
        k["gable"](s, side, b, 1)
        k["name_strip"](s, side, a + 3, b - 3, 2.6, 4.2)
        for z in (a + 8, b - 8):
            k["board"](s, side, z, 5.2)
    k["furn"](s, "R", [a + 14, a + 34, l1 + 12, b - 16], 4.6)
    k["furn"](s, "L", [a + 14, l1 + 12, b - 16, w0 + 8, h1 + 1], 4.6)
    # 月台屋頂:東側讓出大廳,西側中段較寬
    k["canopy"](s, "R", a, h0, 4, None, (), 5.4, 8.6)
    k["canopy"](s, "R", h1, b, 4, (l0, l1), (), 5.4, 8.6)
    k["canopy"](s, "L", a, w0, 4, None, (), 5.0, 8.6)
    k["canopy"](s, "L", w1, b, 4, None, (), 5.0, 8.6)
    box = s.bx                                             # 加寬處的柱子靠外側,那裡瓦面較低,柱高要跟著降
    s.bx = lambda side, p, q, d, y, w, h, *rest, **more: box(side, p, q, d, y, w, 6.5 if h == 7.3 else h, *rest, **more)
    k["canopy"](s, "L", w0, w1, 10.3, (l0, l1), (e2,), 9.4, 13.8)
    s.bx = box
    s.bx("L", w0, w1, 9.1, -.4, 6.4, 1.4, "月台地板.png", lambda n: "0 0 0 0 1 2")
    for z in (w0, w1):                                     # 加寬處的端牆
        s.bx("L", z - .15, z + .15, 9.2, -.4, 6.4, 6.0, k["GAB"], lambda n: FLAT, m=99)
    for i in range(6):                                     # 二號出口樓梯
        s.bx("L", e2 - 4, e2 + 4, 12.8 + i * .34, -.4, .34, 1.17 - i * .2, m=99)
    k["gates"](s, "L", e2, 10.5)
    k["link"](s, l0, l1, "橘瓦屋頂.png")
    # 一號出口大廳:高屋脊,往馬路的黃屋面接玻璃斜頂
    ridge, eave = (5.7, 9.2), (14.9, 6.2)
    for (d0, y0), (d1, y1) in (((1.5, 5.3), ridge), (ridge, eave)):
        t = math.degrees(math.atan2(y1 - y0, d1 - d0))
        s.bx("R", h0, h1, (d0 + d1) / 2, (y0 + y1) / 2, math.hypot(d1 - d0, y1 - y0), .22, O, tile, tilt=t, m=99)
    p, q = s.pt(h0 + .4, -ridge[0]), s.pt(h1 - .4, -ridge[0])
    heading = math.degrees(math.atan2(q[0] - p[0], q[1] - p[1]))
    s.o.append("cylinder %.2f 9.95 %.2f -90 %.2f 0 .5 %.2f 沿線/竹圍_銀頂.png 0 0 0 2 4 24" % (*p, heading, math.hypot(q[0] - p[0], q[1] - p[1])))
    s.bx("R", h0 + .5, h1 - .5, ridge[0], 9.2, .5, .5, PL, lambda n: FLAT, m=99)
    for z in (h0 + .15, h1 - .15):                         # 兩端山牆
        s.bx("R", z - .15, z + .15, 10.2, -.4, 8.6, 5.7, k["GAB"], lambda n: "0 0 0 2 8 3", m=99)
        c = s.pt(z, -8.2)
        s.o.append("flexroof %.2f 5.25 %.2f 0 %.2f 0 13 .3 .3 .3 3.7 -2.5 0 %s" % (*c, heading, k["GTOP"]))
    s.bx("R", h0 + .2, h1 - .2, 10.0, -.4, 8.2, 1.4, "月台地板.png", lambda n: "0 0 0 0 1 4", m=99)
    for z0, z1 in ((h0, g0 + .6), (g1 - .6, h1)):          # 門口兩側的牆
        s.bx("R", z0, z1, 14.4, -.4, .4, 6.4, WALL, lambda n: "0 0 0 2 %d 3" % (4 * max(1, round(n / 6))), m=99)
    s.bx("R", g0, g1, 14.5, 4.5, .5, 1.1, K, m=99)
    m = (g0 + g1) / 2
    s.bx("R", m - 2.6, m + 2.6, 14.85, 4.6, .12, .9, T[9:] + "竹圍_門楣.png", lambda n: FLAT, m=99)
    k["gates"](s, "R", m, 10.2)
    for z in (g0 + .5, m - 4.1, m + 4.1, g1 - .5):
        s.bx("R", z - .35, z + .35, 14.6, 1, .8, 4.6, K, m=99)
    for i in range(9):                                     # 正面大樓梯與花台
        s.bx("R", g0 + 1, g1 - 1, 15.0 + i * .36, -.4, .36, 1.27 - i * .145, K, m=99)
    for z in (g0 + .4, g1 - .4):
        for i in range(3):
            s.bx("R", z - .55, z + .55, 15.4 + i * 1.1, -.4, 1.1, 1.75 - i * .42, WALL, lambda n: "0 0 0 2 1 .8", m=99)
            s.bx("R", z - .4, z + .4, 15.4 + i * 1.1, 1.3 - i * .42, .8, .4, "沿線/樹冠.png", lambda n: "0 0 0 2 1 1", m=99)
    for z in (m, ):
        s.bx("R", z - .04, z + .04, 16.4, .35, 3.2, .9, "沿線/北美館_欄杆.png", lambda n: FLAT, m=99)
    # 玻璃斜頂:白色邊樑與前緣桁架
    d0, y0, d1, y1 = 14.6, 7.1, 23.6, 5.0
    t, w = math.degrees(math.atan2(y1 - y0, d1 - d0)), math.hypot(d1 - d0, y1 - y0)
    s.bx("R", g0, g1, (d0 + d1) / 2, (y0 + y1) / 2, w, .12, "沿線/竹圍_玻璃頂.png", lambda n: "0 0 0 2 5 9", tilt=t, m=99)
    for z in (g0 - .3, g1 + .3):
        s.bx("R", z - .3, z + .3, (d0 + d1) / 2, (y0 + y1) / 2 - .2, w + .6, .55, "沿線/輕軌白.png", lambda n: FLAT, tilt=t, m=99)
    s.bx("R", g0 - .5, g1 + .5, d1, y1 - .25, .45, .4, "沿線/輕軌白.png", lambda n: FLAT, m=99)
    s.bx("R", g0 - .5, g1 + .5, d0, y0 - .3, .4, .5, "沿線/輕軌白.png", lambda n: FLAT, m=99)
    for z in (g0 + .5, g1 - .5):
        s.bx("R", z - .3, z + .3, 19.2, -.4, .6, 6.3, K, m=99)
    # 南側平頂機房與臨路斜頂騎樓
    p0, p1 = at(7777), at(7856)
    s.bx("R", at(7809), p1, 11.7, -.4, 10.6, 4.9, WALL, k["wall"](1))
    s.bx("R", p0, at(7808.6), 13.4, -.4, 11.6, 4.7, WALL, k["wall"](1))
    s.bx("R", at(7809), p1, 11.7, 4.5, 10.8, .2, "沿線/屋頂.png", lambda n: "0 0 0 2 4 4")
    s.bx("R", p0, at(7808.6), 13.4, 4.3, 11.8, .2, "沿線/屋頂.png", lambda n: "0 0 0 2 4 4")
    s.bx("R", at(7809.5), at(7861.5), 19.6, 4.35, 5.6, .22, O, tile, tilt=-11)
    s.bx("R", at(7809.5), at(7861.5), 17.2, 5.0, .4, .35, O, tile)
    for z in np.linspace(at(7811), at(7860), 9):
        s.bx("R", z - .25, z + .25, 21.6, -.4, .5, 4.4, K, m=99)
    save(OUT_STATION, sheet(OUT_STATION, "竹圍站(世界座標子場景):側式月台,一號出口在民權路側") + [r for r in s.o if not r.startswith("#")])


# ---------------------------------------------------------------- 天橋
def footbridge():
    rows, z0, half = [], 7863.0, 2.0
    west, east, floor = 5876.0, 5829.6, 5.2
    steel, truss, silver = "竹圍_天橋鋼.png", "竹圍_天橋桁架.png", "竹圍_銀頂.png"
    length = west - east
    bays = round(length / 2.9)
    long_uv = "0 0 0 2 %d 3" % bays

    def roof(a, b, y, width, uv):
        """圓弧頂:五片折面"""
        r = width / 2 / math.sin(math.radians(62))
        d = np.array(b, float) - np.array(a, float)
        side = np.array((d[1], -d[0])) / math.hypot(*d)
        ry = math.degrees(math.atan2(d[0], d[1]))
        flat, rise = math.hypot(*d), y[1] - y[0]
        for i in range(5):
            t = math.radians(-62 + 24.8 * (i + .5))
            c = (np.array(a) + np.array(b)) / 2 + side * r * math.sin(t)
            rows.append("building %.2f %.3f %.2f %.2f %.2f %.1f %.2f %.2f .07 沿線/%s %s" % (
                c[0], sum(y) / 2 + r * (math.cos(t) - math.cos(math.radians(62))), c[1], math.degrees(math.atan2(rise, flat)), ry,
                roof.sign * math.degrees(t), 2 * r * math.sin(math.radians(12.4)) + .06, math.hypot(flat, rise), silver, uv))
    roof.sign = -1

    rows.append(beam((west, floor - .35, z0), (east, floor - .35, z0), 2 * half, .35, "混凝土長面.jpg", "0 0 0 2 .7 6"))
    for s in (-1, 1):
        z = z0 + s * half
        rows.append(beam((west, floor - .75, z), (east, floor - .75, z), .4, .75, steel, long_uv))
        rows.append(beam((west, floor + 2.75, z), (east, floor + 2.75, z), .4, .45, steel, long_uv))
        rows.append(beam((west, floor, z), (east, floor, z), .02, 2.75, truss, "0 0 0 2 %d 3" % (4 * bays)))
        for x in np.linspace(west - .1, east + .1, bays + 1):
            rows.append("building %.2f %.2f %.2f 0 0 0 .28 .3 2.75 沿線/%s %s" % (x, floor, z, steel, FLAT))
    roof((west + .5, z0), (east - .5, z0), (floor + 3.2, floor + 3.2), 4.9, "0 0 0 2 4 %d" % (3 * bays))
    for x in (west - 1.2, 5855.6, east + 1.4):             # 橋墩:人行道、分向線、東側人行道
        for s in (-1, 1):
            rows.append("cylinder %.2f -.4 %.2f 0 0 0 .42 %.2f 沿線/混凝土長面.jpg 0 0 0 2 1 2" % (x, z0 + s * 1.3, floor - .9))
        rows.append("building %.2f %.2f %.2f 0 0 0 1 4.2 .6 沿線/混凝土長面.jpg .2 .3 0 2 1 1" % (x, floor - 1.3, z0))

    def stairs(top, bottom, width, y_top, y_bottom, covered=True):
        top, bottom = np.array(top, float), np.array(bottom, float)
        n = round((y_top - y_bottom) / .17)
        d = (bottom - top) / n
        side = np.array((d[1], -d[0])) / math.hypot(*d)
        for i in range(n):
            y = y_top - (i + 1) * (y_top - y_bottom) / n
            p, q = top + d * i, top + d * (i + 1)
            rows.append(beam((p[0], y - .22, p[1]), (q[0], y - .22, q[1]), width, .22, "混凝土長面.jpg", "%.1f .3 0 2 .7 .2" % (i * .3 % 1)))
        for s in (-1, 1):
            p, q = top + side * s * width / 2, bottom + side * s * width / 2
            rows.append(beam((p[0], y_top - .45, p[1]), (q[0], y_bottom - .45, q[1]), .2, 1.55, steel, "0 0 0 2 4 3"))
        if covered:
            roof(top, bottom, (y_top + 2.5, y_bottom + 2.5), width + .7, "0 0 0 2 4 12")
            for t in (.05, .5, .95):
                p, y = top + (bottom - top) * t, y_top + (y_bottom - y_top) * t
                for s in (-1, 1):
                    c = p + side * s * width / 2
                    rows.append("building %.2f %.2f %.2f 0 0 0 .14 .14 1.6 沿線/%s %s" % (c[0], y + 1, c[1], steel, FLAT))

    stairs((west, z0), (5884.2, z0), 2.6, floor, -.4)       # 西端:下到一號出口大樓梯旁
    stairs((5834.6, z0 - half), (5836.4, 7851.2), 2.4, floor, -.2)            # 東端往南
    rows.append("building 5830.60 %.2f %.2f 0 0 0 2.4 4.4 .3 沿線/混凝土長面.jpg 0 0 0 2 .5 .5" % (floor - .3, z0 + 3.4))
    stairs((5829.4, z0 + 4.5), (5824.8, z0 + 4.5), 2.2, floor, 2.4, False)    # 東端往北:折返梯
    rows.append("building 5823.60 2.10 %.2f 0 0 0 2.4 4.6 .3 沿線/混凝土長面.jpg 0 0 0 2 .5 .5" % (z0 + 3.4))
    stairs((5824.8, z0 + 2.2), (5829.4, z0 + 2.2), 2.2, 2.4, -.2, False)
    for x, z in ((5823, z0 + 1.6), (5823, z0 + 5.2)):
        rows.append("building %.2f -.4 %.2f 0 0 0 .35 .35 2.6 沿線/%s %s" % (x, z, steel, FLAT))
    save(OUT_BRIDGE, sheet(OUT_BRIDGE, "竹圍站天橋(世界座標子場景):跨民權路的鋼桁架天橋") + rows)


# ---------------------------------------------------------------- 路口與街景
SECTION = np.array(ROAD, float)


def edge(z, column):
    return np.interp(z, SECTION[:, 0], SECTION[:, column])


def in_road(x, z, margin=0.0):
    return SECTION[0, 0] < z < SECTION[-1, 0] and edge(z, 3) - margin < x < edge(z, 1) + margin


def ribbon(rows, za, zb, left, right, bottom, high, texture, uv, step=9.0):
    """沿路一條帶子;left、right 是 z 的函式,回傳 x"""
    n = max(1, round((zb - za) / step))
    cuts = np.linspace(za, zb, n + 1)
    for i, (p, q) in enumerate(zip(cuts, cuts[1:])):
        c0, c1 = (left(p) + right(p)) / 2, (left(q) + right(q)) / 2
        run = math.hypot(c1 - c0, q - p)
        width = (left(p) + left(q) - right(p) - right(q)) / 2 * (q - p) / run
        y = bottom
        rows.append(beam((c0, y, p), (c1, y, q), width, high, texture, uv(run, width, i), extra=min(.5, width * .06)))


def street():
    rows = []
    asphalt = lambda n, w, i: "%.2f %.2f 0 2 %.2f %.2f" % (i * .37 % 1, i * .61 % 1, 4 * w / 6, 3 * n / 9)
    plain = lambda n, w, i: FLAT
    zs, ze = SECTION[0, 0], SECTION[-1, 0]
    ribbon(rows, zs, ze, lambda z: edge(z, 1), lambda z: edge(z, 2) - .1, TOP - .4, .4, "巷道.png", asphalt)
    ribbon(rows, zs, ze, lambda z: edge(z, 2) + .1, lambda z: edge(z, 3), TOP - .408, .4, "巷道.png", asphalt)
    ribbon(rows, ze - .3, 8073.6, lambda z: np.interp(z, (ze, 8073), (5889.6, 5888.2)), lambda z: np.interp(z, (ze, 8073), (5877.5, 5880.2)),
           TOP - .404, .4, "巷道.png", asphalt)
    for (x0, z0), (x1, z1), w in SIDE_ROADS:
        rows.append(beam((x0, TOP - .416, z0), (x1, TOP - .416, z1), w, .4, "巷道.png", "0 0 0 2 %.1f %.1f" % (4 * w / 6, math.hypot(x1 - x0, z1 - z0) / 3)))
    mark = lambda f, a, b, w=.15, tex="輕軌白.png": ribbon(rows, a, b, lambda z: f(z) + w / 2, lambda z: f(z) - w / 2, TOP, .025, tex, plain, 12)
    spans, a = [], zs + 2
    for p, q in sorted(GAPS):
        spans.append((a, p))
        a = q
    spans.append((a, ze - 1))
    for a, b in spans:
        if b - a < 4:
            continue
        mark(lambda z: edge(z, 1) - .5, a, b)
        mark(lambda z: edge(z, 3) + .5, a, b)
        for near, far in ((1, 2), (2, 3)):                  # 車道虛線
            lanes = max(2, round(abs(edge((a + b) / 2, near) - edge((a + b) / 2, far)) / 3.7))
            for i in range(1, lanes):
                f = lambda z, i=i: edge(z, near) + (edge(z, far) - edge(z, near)) * i / lanes
                for z in np.arange(a + 2, b - 4, 10.0):
                    mark(f, z, z + 4)
        if not any(p <= a + 3 and b <= q + 3 for p, q in ISLANDS):
            free = [(max(a, 7812), b)] if a < 7812 else [(a, b)]
            for p, q in free:
                for s in (-.14, .14):
                    mark(lambda z: edge(z, 2) + s, p, q, .12, "止衝擋黃.png")
    for a, b in ISLANDS:
        ribbon(rows, a, b, lambda z: edge(z, 2) + .3, lambda z: edge(z, 2) - .3, TOP, .24, "黃黑緣石.png",
               lambda n, w, i: "0 0 0 2 4 %.1f" % (3 * n / 2))
    for (x0, z0), (x1, z1), w in ZEBRAS:                    # 條紋沿橫越方向重複,貼圖的 u 要沿長邊
        n = math.hypot(x1 - x0, z1 - z0)
        rows.append("building %.2f %.3f %.2f 0 %.2f 0 %.2f %g .03 沿線/竹圍_斑馬線.png 0 0 0 2 %.2f 3" % (
            (x0 + x1) / 2, TOP + .005, (z0 + z1) / 2, math.degrees(math.atan2(-(z1 - z0), x1 - x0)), n, w, n / 1.3))
    for (x0, z0), (x1, z1) in STOPS:
        rows.append(beam((x0, TOP, z0), (x1, TOP, z1), .4, .028, "輕軌白.png", FLAT))
    # 人行道
    brick = lambda n, w, i: "0 0 0 2 %.2f %.2f" % (4 * w / 4, 3 * n / 4)
    for a, b in ((7738, 7982), (7999, 8053)):
        ribbon(rows, a, b, lambda z: edge(z, 1) + 4.2, lambda z: edge(z, 1), -.42, .4, "廣場磚.png", brick)
    ribbon(rows, 7858, 7882, lambda z: 5890.0, lambda z: edge(z, 1) + 3.9, -.43, .4, "廣場磚.png", brick, 30)
    for a, b in ((7738, 7866), (7896, 7949), (7968, 8019), (8030, 8053)):
        ribbon(rows, a, b, lambda z: edge(z, 3), lambda z: edge(z, 3) - 2.8, -.42, .4, "廣場磚.png", brick)
    # 竹圍橋:兩側欄杆
    for x0, z0, x1, z1 in ((5892.2, 7997.5, 5888.2, 7983.5),):
        rows.append(beam((x0, -.1, z0), (x1, -.1, z1), .3, 1.1, "混凝土長面.jpg", ".2 .1 0 2 .2 2"))
    # 號誌
    for x, z, ax, az in SIGNALS:
        rows.append("cylinder %.2f -.2 %.2f 0 0 0 .11 6.3 沿線/素面.png 0 0 0 2 1 4" % (x, z))
        rows.append(beam((x, 5.9, z), (ax, 5.9, az), .12, .12, "素面.png", FLAT))
        rows.append("building %.2f 5.45 %.2f 0 0 0 1.25 .22 .42 沿線/竹圍_號誌.png 0 0 0 2 4 3" % (ax, az))
    # 路燈
    for z in (7752, 7784, 7822, 7893, 7930, 8012, 8042):
        for c, s in ((1, 1), (3, -1)):
            x = edge(z, c) + s * .7
            rows.append("cylinder %.2f -.2 %.2f 0 0 0 .08 8.4 沿線/素面.png 0 0 0 2 1 4" % (x, z))
            rows.append("building %.2f 8.10 %.2f 0 0 0 2.2 .16 .12 沿線/素面.png 0 0 0 2 1 1" % (x - s * 1.0, z))
    # 行道樹:一號出口兩側較密
    for z in (7816, 7823, 7830, 7837, 7844, 7851, 7857, 7882.5):
        rows.append("tree %.1f -.2 %.1f %.1f 沿線/樹_闊葉.png" % (edge(z, 1) + 3 + rng.uniform(-.4, .4), z, rng.uniform(5, 6.5)))
    # 車輛:靠右行駛,西側車道往南(-z)、東側往北;車頭在 -z
    colors = ["白", "銀", "灰", "黑", "黃", "黃", "紅", "白"]
    lane_cars = [(1, 2, 0, z) for z in (7750, 7788, 7848, 7886, 7922, 7938, 7958, 7986, 8018, 8038)]
    lane_cars += [(2, 3, 180, z) for z in (7758, 7796, 7826, 7892, 7938, 7964, 7990, 8026)]
    for i, (near, far, turn, z) in enumerate(lane_cars):
        lanes = max(2, round(abs(edge(z, near) - edge(z, far)) / 3.7))
        lane = i % lanes
        f = lambda q: edge(q, near) + (edge(q, far) - edge(q, near)) * (lane + .5) / lanes
        ry = math.degrees(math.atan2(f(z + 2) - f(z - 2), 4)) + turn
        r, name = math.radians(ry), colors[i % len(colors)]
        rows.append("flexroof %.2f %.2f %.2f 0 %.1f 0 1.78 4.5 1.66 4.34 .85 0 0 沿線/汽車_%s.png" % (f(z), TOP, z, ry, name))
        rows.append("flexroof %.2f %.2f %.2f 0 %.1f 0 1.6 2.5 1.35 1.6 .6 0 0 沿線/汽車_%s_車頂.png" % (
            f(z) + math.sin(r) * .3, TOP + .85, z + math.cos(r) * .3, ry, name))
    for a, b, off in ((7742, 7776, 3.2), (8004, 8050, 3.2)):    # 人行道上的機車格
        for z in np.arange(a, b, 1.0):
            if rng.random() < .85:
                rows.append("flexroof %.2f -.02 %.2f 0 90 0 .4 1.75 .4 1.75 1.1 0 0 沿線/機車.png" % (edge(z, 1) + off, z))
    return rows


def rectangles(points):
    """外框 → [(中心 x z, 寬, 長, ry)];外接矩形填不滿 0.8 時切成幾條"""
    p = np.array(points, float)
    best = None
    for a, b in zip(p, np.roll(p, -1, 0)):
        u = b - a
        if np.hypot(*u) < .5:
            continue
        u = u / np.hypot(*u)
        v = np.array((-u[1], u[0]))
        q = np.c_[p @ u, p @ v]
        size = np.ptp(q, axis=0)
        if best is None or size[0] * size[1] < best[0]:
            best = (size[0] * size[1], u, v, q)
    area = abs(sum(p[i, 0] * p[i - 1, 1] - p[i - 1, 0] * p[i, 1] for i in range(len(p)))) / 2
    box, u, v, q = best
    if np.ptp(q[:, 0]) < np.ptp(q[:, 1]):
        u, v, q = v, -u, np.c_[q[:, 1], -q[:, 0]]
    lo, hi = q.min(0), q.max(0)
    n = 1 if area > .8 * box else max(2, min(4, round((hi[0] - lo[0]) / 6)))
    out = []
    for a, b in zip(np.linspace(lo[0], hi[0], n + 1), np.linspace(lo[0], hi[0], n + 1)[1:]):
        if n == 1:
            c0, c1 = lo[1], hi[1]
        else:                                               # 取這一條中線的上下界
            m, hits = (a + b) / 2, []
            for s, t in zip(q, np.roll(q, -1, 0)):
                if (s[0] - m) * (t[0] - m) < 0:
                    hits.append(s[1] + (t[1] - s[1]) * (m - s[0]) / (t[0] - s[0]))
            if len(hits) < 2:
                continue
            c0, c1 = min(hits), max(hits)
        c = u * (a + b) / 2 + v * (c0 + c1) / 2
        out.append((c[0], c[1], b - a, c1 - c0, math.degrees(math.atan2(-u[1], u[0]))))
    return out


def houses(keep):
    """keep(x, z): 這個點要讓開(車站、道路、軌道)"""
    rows, used = [], []
    bodies = ["公寓_粉褐.png", "公寓_灰.png", "公寓_米白.png", "公寓_紅磚.png"]
    for i, lot in enumerate(json.load(open(os.path.join(HERE, "zw_bld.json"), encoding="utf-8"))):
        h, n = lot["h"], lot["n"]
        for x, z, w, d, ry in rectangles(lot["p"]):
            r = math.radians(ry)
            grid = [(x + a * w * math.cos(r) + b * d * math.sin(r), z - a * w * math.sin(r) + b * d * math.cos(r))
                    for a in (-.46, 0, .46) for b in (-.46, 0, .46)]
            if w < 2 or d < 2 or any(keep(*p) for p in grid):
                continue
            used += grid
            long = 4 * max(1, round(max(w, d) / 9))
            put = lambda y, high, tex, u, v, grow=0: rows.append("building %.2f %.2f %.2f 0 %.1f 0 %.2f %.2f %.2f 沿線/%s 0 0 0 2 %d %d" % (
                x, y, z, ry, w + grow, d + grow, high, tex, u, v))
            if h < 5:
                put(-.4, h, "鐵皮.png" if i % 3 else "騎樓店面_1.png", long, 3)
            else:
                shop = "騎樓店面_%d.png" % (1 + i % 2)
                body = bodies[i * 7 % 4] if n < 8 else ("辦公_灰.png" if x > 5868 else "大樓_褐.png" if i % 2 else "大樓_白.png")
                put(-.4, 4.0, shop, long, 3)
                put(3.6, h - 4.0, body, long, 3 * max(1, round((h - 4) / 3.2)))
            put(h - .4, .4, "屋頂.png", 4, 3, .2)
    return rows, np.array(used)


def clean(name, drop):
    raw = open(name, encoding="utf-8", newline="").read()
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(newline)
    kept = [l for l in lines if not (len(l.split()) > 3 and l.split()[0] in ("building", "tree", "cylinder", "flexroof") and drop(l.split()))]
    if len(kept) != len(lines):
        open(name, "w", encoding="utf-8", newline="").write(newline.join(kept))
    print(name, "刪掉", len(lines) - len(kept))


def main():
    textures()
    if "--tex" in sys.argv:
        return
    from scipy.spatial import cKDTree
    raw = open("scene.txt", encoding="utf-8", newline="").read()
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = [l for l in raw.split(newline) if not l.startswith("import 竹圍站")]
    i = next(k for k, l in enumerate(lines) if l.startswith("import 房屋_北投至淡水.txt"))
    lines[i + 1:i + 1] = ["import %s%s" % (n, ANCHOR) for n in (OUT_STATION, OUT_BRIDGE, OUT_TOWN)]
    for n in (OUT_STATION, OUT_BRIDGE, OUT_TOWN):           # 先有檔案,讀 scene.txt 才不會警告
        if not os.path.exists(n):
            open(n, "w").close()
    open("scene.txt", "w", encoding="utf-8", newline="").write(newline.join(lines))
    station()
    footbridge()
    kit = load_station_kit()
    track = cKDTree(np.vstack([kit["fo"][:, [0, 2]], kit["fi"][:, [0, 2]]]))

    def busy(x, z):
        if in_road(x, z, 1.0) or track.query((x, z))[0] < 7:
            return True
        return (7776 < z < 7886 and 5880 < x < 5925) or (7886 <= z < 7953 and 5899 < x < 5921) or (7862 < z < 7870 and x > 5821 and x < 5840)

    built, used = houses(busy)
    save(OUT_TOWN, sheet(OUT_TOWN, "竹圍站周邊(世界座標子場景):民權路、路口、人行道與房屋") + street() + built)
    homes = cKDTree(used)
    inside = lambda x, z: 5742 < x < 6008 and 7682 < z < 8108

    def road_piece(t):
        x, z = float(t[1]), float(t[3])
        if "巷道" in t[10]:
            return any(math.hypot(x - a, z - b) < 1 for a, b in ((5839.11, 7960.18), (5837.1, 7878.94), (5870.62, 8024.55), (5852.81, 7882.99), (5863.77, 7953.73)))
        if not 5834 < x < 5906:
            return False
        return 7738 < z < 8052 or (x < 5890 and 8052 <= z < 8074 and "單向2" in t[10])

    clean("道路_北投至淡水.txt", lambda t: t[0] == "building" and road_piece(t))
    clean("房屋_北投至淡水.txt", lambda t: inside(float(t[1]), float(t[3])))
    clean("軌旁_北投至淡水.txt", lambda t: t[0] == "tree" and inside(float(t[1]), float(t[3])) and (
        in_road(float(t[1]), float(t[3]), 4.5) or busy(float(t[1]), float(t[3])) or homes.query((float(t[1]), float(t[3])))[0] < 6))


if __name__ == "__main__":
    main()
