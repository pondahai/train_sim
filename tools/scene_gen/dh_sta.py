"""輕軌站_竿蓁林.txt 到 輕軌站_崁頂.txt:淡海輕軌六座高架側式車站與四座平面島式車站。

月台起訖與西側連通道的位置依 OSM;弧形柱、兩側斜頂、中央露空的橫樑、玻璃電梯塔與天橋依實景照片。
淡江大學到淡水行政中心四站的連通道、出入口位置依航照,樣式沿用前兩站。
濱海義山到崁頂四站的月台起訖依 OSM,低月台、成對圓管拱架與屋頂依實景照片。
尺寸、樓梯與穿堂的細部是示意。先跑 dh.py。
"""
import math

import numpy as np

import dh
from dh import PLAIN, STEEL, WHITE, bar, beam, gap, off, road, yt

FLOOR = 0.85                                     # 月台面高出軌道
OUTER = dh.EDGE + 3.6                            # 月台外緣離軌道中心
GLASS, YELLOW, TILE = "沿線/輕軌玻璃.png", "沿線/月台警戒線.png", "沿線/室內_地磚.png"
GREY = "沿線/輕軌灰板.png"
# 弧形柱的折線:(離軌道中心, 高度)
RIB = [(5.2, 2.9), (4.75, 4.3), (3.7, 5.5), (2.0, 6.35)]


def panel_texture():
    """灰色金屬板,直向接縫"""
    image = np.full((96, 256, 3), (186, 190, 194.0))
    image[:, ::64] = image[:, 1::64] = (140, 144, 150)
    image[:3] = image[-3:] = (160, 164, 170)
    dh.Image.fromarray(image.astype("uint8")).save("textures/沿線/輕軌灰板.png")


def plate(rows, a, b, side, center, low, high, thick, texture, uv=PLAIN):
    """橫向傾斜的板:low、high 是 (離軌道中心, 高度);side 為 1 時在左側"""
    (u0, y0), (u1, y1) = low, high
    wide = math.hypot(u1 - u0, y1 - y0) + 0.05
    # 往左(side 方向)每公尺升高多少,換算成左低為正的傾角
    tilt = -math.degrees(math.atan2((y1 - y0) * side, u1 - u0)) if u1 != u0 else 90
    if u1 < u0:
        tilt = -math.degrees(math.atan2((y0 - y1) * side, u0 - u1))
    middle = side * (u0 + u1) / 2
    bar(rows, a, b, center(a) + middle, center(b) + middle, wide, (y0 + y1) / 2 - thick / 2, thick, texture, uv, roll=tilt)


def platform(rows, side, center, a, b, texture, opening):
    """一側月台;opening 是玻璃牆留出口的里程範圍"""
    put = lambda s0, s1, u, wide, y, high, tex, uv=PLAIN: bar(
        rows, s0, s1, center(s0) + side * u, center(s1) + side * u, wide, y, high, tex, uv)
    middle, wide = (dh.EDGE + OUTER) / 2, OUTER - dh.EDGE
    steps = np.linspace(a, b, max(1, round((b - a) / 5)) + 1)
    for s0, s1 in zip(steps, steps[1:]):
        put(s0, s1, middle, wide, -0.5, FLOOR - 0.13 + 0.5, dh.WALL)
        put(s0, s1, middle, wide, FLOOR - 0.13, 0.13, TILE, "0 0 0 2 4 5")
        put(s0, s1, dh.EDGE + 0.45, 0.3, FLOOR, 0.02, YELLOW, "0 0 0 2 4 10")
        put(s0, s1, OUTER + 0.06, 0.12, -1.0, FLOOR + 1.0, GREY, "0 0 0 2 8 3")
        if not opening[0] < (s0 + s1) / 2 < opening[1]:
            put(s0, s1, OUTER - 0.05, 0.06, FLOOR, 1.9, GLASS, "0 0 0 2 12 3")
        # 斜頂分兩片,外側較陡
        plate(rows, s0, s1, side, center, (4.95, 4.05), (3.7, 5.6), 0.12, GREY, "0 0 0 2 4 3")
        plate(rows, s0, s1, side, center, (3.7, 5.6), (1.7, 6.55), 0.12, GREY, "0 0 0 2 4 3")
    for s in steps:
        put(s - 0.17, s + 0.17, RIB[0][0], 0.34, FLOOR, RIB[0][1] - FLOOR, WHITE)
        for low, high in zip(RIB, RIB[1:]):
            plate(rows, s - 0.17, s + 0.17, side, center, low, high, 0.3, WHITE)
    for s in ((a + b) / 2 - 10, (a + b) / 2 + 10):              # 站名牌掛在玻璃牆上方
        put(s - 6, s + 6, OUTER - 0.25, 0.12, 2.75, 0.75, texture)
    for s in np.arange(a + 8, b - 4, 14):                       # 長椅
        put(s - 0.9, s + 0.9, OUTER - 0.75, 0.45, FLOOR + 0.4, 0.08, STEEL)
        put(s - 0.7, s + 0.7, OUTER - 0.75, 0.3, FLOOR, 0.4, STEEL)


def between(rows, a, b):
    """兩軌之間:護欄;上方:橫樑與斜撐"""
    steps = np.linspace(a, b, round((b - a) / 5) + 1)
    for i, (s0, s1) in enumerate(zip(steps, steps[1:])):
        for y in (0.6, 1.1):
            bar(rows, s0, s1, gap(s0) / 2, gap(s1) / 2, 0.05, y, 0.05, STEEL, PLAIN)
        bar(rows, s0 - 0.03, s0 + 0.03, gap(s0) / 2, gap(s0) / 2, 0.06, 0, 1.15, STEEL, PLAIN)
        ends = (-1.9, gap(s1) + 1.9) if i % 2 else (gap(s0) + 1.9, -1.9)
        bar(rows, s0, s1, *ends, 0.22, 6.4, 0.22, WHITE, PLAIN)
    for s in steps:
        bar(rows, s - 0.13, s + 0.13, gap(s) / 2, gap(s) / 2, abs(gap(s)) + 3.9, 6.35, 0.28, WHITE, PLAIN)


def box(rows, s, left, along, across, y, high, texture, uv=PLAIN):
    """與軌道平行的方塊,y 是底面的絕對高度"""
    bar(rows, s - along / 2, s + along / 2, left, left, across, 0, high, texture, uv, ground_y=y)


def tower(rows, s, left, base, top, size=4.4):
    """玻璃電梯塔:玻璃牆、四角白柱、每層橫條、灰板塔頂"""
    n = max(2, round((top - base) / 1.6))
    box(rows, s, left, size, size, base, top - base, GLASS, "0 0 0 2 16 %d" % (3 * n))
    for a in (-1, 1):
        for b in (-1, 1):
            box(rows, s + a * size / 2, left + b * size / 2, 0.24, 0.24, base, top - base, WHITE)
    box(rows, s, left, size + 0.4, size + 0.4, top, 1.6, GREY, "0 0 0 2 16 3")


def passage(rows, s, wide, l0, l1, floor):
    """橫向天橋:橋面、灰板側面、玻璃欄板、屋頂與柱"""
    size, left = l1 - l0, (l0 + l1) / 2
    box(rows, s, left, wide, size, floor - 0.9, 0.9, GREY, "0 0 0 2 32 3")
    box(rows, s, left, wide - 0.2, size, floor, 0.03, "沿線/廣場磚.png", "0 0 0 2 8 3")
    for side in (-1, 1):
        box(rows, s + side * (wide / 2 - 0.05), left, 0.06, size, floor, 1.15, GLASS, "0 0 0 2 24 3")
        for q in np.linspace(l0 + 0.3, l1 - 0.3, max(2, round(size / 5) + 1)):
            box(rows, s + side * (wide / 2 - 0.15), q, 0.25, 0.25, floor, 3.0, WHITE)
    box(rows, s, left, wide + 0.5, size + 0.3, floor + 3.0, 0.7, GREY, "0 0 0 2 32 3")


def stairs(rows, s0, s1, left, y0, y1, wide=2.6, roof=True):
    """沿軌道方向的樓梯,由 (s0, y0) 到 (s1, y1);附欄板與屋頂"""
    p, q = off(s0, left), off(s1, left)
    steps = max(3, round(abs(y1 - y0) / 0.17))
    beam(rows, p, q, y0 - 0.35, y1 - 0.35, wide, 0.35, "樓梯.png", "0 0 0 2 4 %d" % (3 * max(1, steps // 8)))
    for side in (-1, 1):
        a, b = off(s0, left + side * wide / 2), off(s1, left + side * wide / 2)
        beam(rows, a, b, y0 - 0.45, y1 - 0.45, 0.1, 1.5, GREY, "0 0 0 2 4 9")
        if roof:
            for t in (0.05, 0.5, 0.95):
                m, y = a + (b - a) * t, y0 + (y1 - y0) * t
                rows.append("cylinder %.2f %.2f %.2f 0 0 0 .09 2.8 %s 0 0 0 2 1 1" % (m[0], y, m[1], WHITE))
    if roof:
        beam(rows, p, q, y0 + 2.75, y1 + 2.75, wide + 0.5, 0.25, GREY, "0 0 0 2 4 9")


def totem(rows, s, left, base):
    """入口立牌:深灰柱身、紅白牌頭"""
    box(rows, s, left, 0.25, 0.8, base, 3.0, "沿線/室內_黑膠.png")
    box(rows, s, left, 0.27, 0.84, base + 3.0, 0.9, "沿線/止衝擋紅.png")
    box(rows, s, left, 0.29, 0.66, base + 3.12, 0.66, WHITE)


def north_station(ref, name, s, side, reach):
    """
    淡江大學以北的車站:s 是橫向連通道的里程,side 是出入口在哪一側(1 左、-1 右),reach 是出入口的側移。
    樓梯沿軌道往月台中段的方向下到人行道。
    """
    a, b = dh.DETAILED[ref]
    texture = dh.sign(ref, name)
    rows = ["#%s站 %s(世界座標子場景),由 tools/scene_gen/dh_sta.py 產生;月台位置依 OSM,連通道位置依航照,外觀比照前兩站,細部為示意" % (name, ref)]
    low, high = min(a, s - 3), max(b, s + 3)                    # 月台延伸到連通道
    opening = (s - 3, s + 3)
    platform(rows, -1, lambda q: 0.0, low, high, texture, opening if side < 0 else (0, 0))
    platform(rows, 1, gap, low, high, texture, opening if side > 0 else (0, 0))
    between(rows, a, b)
    inner = gap(s) + OUTER if side > 0 else -OUTER
    floor, ground = yt(s) + FLOOR, float(road(s))
    end = reach - side * 2.2
    passage(rows, s, 4.6, min(inner, end), max(inner, end), floor)
    tower(rows, s, reach, ground - 1, floor + 4.0)
    way = 1 if (a + b) / 2 > s else -1
    box(rows, s + way * 3.9, reach, 3.4, 4.2, floor - 0.6, 0.6, GREY, "0 0 0 2 16 3")
    foot = s + way * (5.5 + 2.0 * (floor - ground))
    stairs(rows, s + way * 5.5, foot, reach, floor, float(road(foot)) + 0.1)
    totem(rows, foot + way * 3, reach - side * 2.5, float(road(foot)))
    return rows


def ganzhenlin():
    a, b = dh.DETAILED["V02"]
    texture = dh.sign("V02", "竿蓁林")
    rows = ["#竿蓁林站 V02(世界座標子場景),由 tools/scene_gen/dh_sta.py 產生;月台位置依 OSM,外觀依照片,細部為示意"]
    platform(rows, -1, lambda s: 0.0, a, b, texture, (0, 0))
    platform(rows, 1, gap, a - 9, b, texture, (a - 9, a - 4))
    between(rows, a, b)
    s, left = a - 6.5, 22.3                                     # 電梯塔在淡金路西側人行道
    floor, ground = yt(s) + FLOOR, float(road(s))
    passage(rows, s, 4.4, gap(s) + OUTER, left - 2.2, floor)
    tower(rows, s, left, ground - 0.3, floor + 4.0)
    box(rows, s + 3.9, left, 3.4, 4.2, floor - 0.6, 0.6, GREY, "0 0 0 2 16 3")
    stairs(rows, s + 5.5, s + 24, left, floor, ground + 0.1)
    totem(rows, s - 8, 19.6, ground)
    return rows


def danjin_denggong():
    a, b = dh.DETAILED["V03"]
    texture = dh.sign("V03", "淡金鄧公")
    rows = ["#淡金鄧公站 V03(世界座標子場景),由 tools/scene_gen/dh_sta.py 產生;月台與連通道位置依 OSM,外觀依照片,細部為示意"]
    platform(rows, -1, lambda s: 0.0, a, b, texture, (0, 0))
    platform(rows, 1, gap, a - 5, b, texture, (a - 5, a))
    between(rows, a, b)
    s, left = a - 2.5, 33.0
    floor, ground = yt(s) + FLOOR, float(road(s))
    passage(rows, s, 5.0, gap(s) + OUTER, left - 2.2, floor)
    tower(rows, s, left, ground - 1, floor + 9.5)
    stairs(rows, s + 3, s + 17, 29.0, floor, ground + 0.1)
    # 國泰橋旁的出入口:與橋面同高的平台、斜屋頂、紅色站名牌
    upper = dh.GUOTAI_DECK
    box(rows, s - 5.2, 22.0, 5.4, 18.0, upper - 0.6, 0.6, GREY, "0 0 0 2 32 3")
    for q in (14.0, 20.0, 26.0, 30.5):
        for t in (-7.4, -3.0):
            box(rows, s + t, q, 0.35, 0.35, upper, 3.2, WHITE)
        if q != 14.0:
            box(rows, s - 5.2, q, 0.6, 0.6, ground - 1, upper - ground + 0.4, dh.WALL)
    box(rows, s - 5.2, 22.0, 6.0, 18.6, upper + 3.2, 1.1, GREY, "0 0 0 2 32 3")
    p, q = off(s - 8.3, 24.5), off(s - 8.3, 18.5)
    beam(rows, p, q, upper + 3.35, upper + 3.35, 0.12, 0.8, texture, PLAIN)
    beam(rows, off(s - 2.4, 28.5), off(s - 2.4, 15.5), upper - 0.35, floor - 0.35, 2.4, 0.35, "樓梯.png", "0 0 0 2 4 15")
    beam(rows, off(s - 2.4, 28.5), off(s - 2.4, 15.5), upper + 3.0, floor + 3.7, 3.4, 0.4, GREY, "0 0 0 2 4 9")
    totem(rows, s + 6, 34.5, ground)
    return rows


LOW = 0.4                                        # 平面站的月台面高出軌道
TUBE = [(2.35, 4.7), (2.1, 5.75), (1.35, 6.5), (0.1, 6.85), (-1.7, 6.95)]   # 拱架圓管的折線:(離軌道中心, 高度)


def level_textures():
    glass = np.full((64, 64, 3), (96, 178, 170.0))
    glass[:, :3] = glass[:3] = (214, 220, 220)
    dh.Image.fromarray(glass.astype("uint8")).save("textures/沿線/輕軌屋頂玻璃.png")


def totem_texture(ref, name):
    """平面站的直式站名柱:白底標誌、站號圓圈、直書站名"""
    image = dh.Image.new("RGB", (128, 1024), (62, 65, 74))
    draw = dh.ImageDraw.Draw(image)
    font = lambda size: dh.ImageFont.truetype("C:/Windows/Fonts/msjhbd.ttc", size)
    draw.rectangle((0, 0, 127, 190), fill=(200, 36, 48))
    draw.rectangle((8, 8, 119, 182), fill="white")
    for x in (28, 54, 80):                                      # 三道斜線
        draw.polygon([(x, 130), (x + 14, 130), (x + 30, 62), (x + 16, 62)], fill=(0, 128, 128))
    draw.ellipse((24, 215, 104, 295), fill="white")
    draw.text((64, 255), ref, (206, 36, 52), font=font(34), anchor="mm")
    for i, char in enumerate(name + "站"):
        draw.text((64, 345 + i * 74), char, "white", font=font(64), anchor="mm")
    image.save("textures/沿線/%s站名柱.png" % name)
    return "沿線/%s站名柱.png" % name


def level_station(ref, name, way):
    """平面島式車站;way 是行人穿越道在月台的哪一端(1 往崁頂端、-1 往紅樹林端)"""
    a, b = dh.DETAILED[ref]
    texture = dh.sign(ref, name)
    rows = ["#%s站 %s(世界座標子場景),由 tools/scene_gen/dh_sta.py 產生;月台位置依 OSM,外觀依照片,細部為示意" % (name, ref)]
    steps = np.linspace(a, b, 8)
    half = lambda s: gap(s) / 2 - dh.EDGE
    put = lambda s0, s1, u, wide, y, high, tex, uv=PLAIN: bar(rows, s0, s1, gap(s0) / 2 + u, gap(s1) / 2 + u, wide, y, high, tex, uv)
    for s0, s1 in zip(steps, steps[1:]):
        h = min(half(s0), half(s1))
        put(s0, s1, 0, 2 * h, -0.4, LOW + 0.4 - 0.1, dh.WALL)
        put(s0, s1, 0, 2 * h, LOW - 0.1, 0.1, TILE, "0 0 0 2 6 5")
        for side in (-1, 1):
            put(s0, s1, side * (h - 0.4), 0.14, LOW, 0.015, YELLOW, "0 0 0 2 4 10")
        put(s0, s1, 0, gap((s0 + s1) / 2) - 0.6, 6.45, 0.14, GREY, "0 0 0 2 8 3")        # 屋頂中段
        for side, center in ((-1, lambda s: 0.0), (1, gap)):
            bar(rows, s0, s1, center(s0) - side * 1.5, center(s1) - side * 1.5, 0.75, 6.43, 0.18, "沿線/輕軌屋頂玻璃.png", "0 0 0 2 4 12")
            plate(rows, s0, s1, side, center, (1.35, 6.15), (-0.35, 6.52), 0.12, GREY, "0 0 0 2 4 3")
            plate(rows, s0, s1, side, center, (1.95, 5.2), (1.35, 6.15), 0.12, GREY, "0 0 0 2 4 3")
    for s in np.linspace(a + 1.5, b - 1.5, 5):                  # 每處兩支圓管並立
        for q in (s - 0.42, s + 0.42):
            for side, center in ((-1, lambda s: 0.0), (1, gap)):
                p = off(q, center(q) + side * TUBE[0][0])
                rows.append("cylinder %.2f %.2f %.2f 0 0 0 .17 %.2f %s 0 0 0 2 1 1" % (p[0], yt(q) - 0.2, p[1], TUBE[0][1] + 0.25, WHITE))
                for low, high in zip(TUBE, TUBE[1:]):
                    plate(rows, q - 0.16, q + 0.16, side, center, low, high, 0.32, WHITE)
    middle = (a + b) / 2
    for s in (middle - 11, middle + 11):                        # 月台中央的方柱
        put(s - 0.3, s + 0.3, 0, 0.6, LOW, 6.1, GREY, "0 0 0 2 4 3")
    put(middle - 6, middle + 6, 0, 0.14, 3.05, 0.75, texture)   # 站名牌與吊桿
    for s in (middle - 5, middle + 5):
        put(s - 0.05, s + 0.05, 0, 0.1, 3.8, 2.7, STEEL)
    for s in np.arange(a + 8, b - 6, 9.0):                      # 長椅
        if abs(s - middle) > 3:
            put(s - 0.9, s + 0.9, 0, 0.5, LOW + 0.4, 0.08, STEEL)
            put(s - 0.7, s + 0.7, 0, 0.3, LOW, 0.4, STEEL)
    end = b if way > 0 else a                                   # 坡道、扶手與驗票柱
    for k in range(4):
        s0, s1 = sorted((end + way * k * 1.2, end + way * (k + 1) * 1.2))
        put(s0, s1, 0, 2 * half(end), -0.4, 0.4 + LOW - 0.27 * (k + 1) / 4, TILE, "0 0 0 2 4 3")
        for side in (-1, 1):
            put(s0, s1, side * (half(end) - 0.15), 0.05, 1.2, 0.05, STEEL)
            put(s0, s0 + 0.05, side * (half(end) - 0.15), 0.05, 0.1, 1.1, STEEL)
    for u in (-0.8, 0.8):
        put(end - way * 2.5 - 0.15, end - way * 2.5 + 0.15, u, 0.3, LOW, 0.55, "沿線/止衝擋紅.png")
        put(end - way * 2.5 - 0.15, end - way * 2.5 + 0.15, u, 0.3, LOW + 0.55, 0.55, WHITE)
    s = end + way * 1.0                                         # 對街人行道上的站名柱
    left = dh.level_lanes(s)[1] + dh.LEVEL_WIDTH / 2 + 0.9
    bar(rows, s - 0.12, s + 0.12, left, left, 0.62, 0.2, 4.6, totem_texture(ref, name), PLAIN)
    return rows


if __name__ == "__main__":
    panel_texture()
    level_textures()
    dh.Image.new("RGB", (8, 8), (206, 36, 52)).save("textures/沿線/止衝擋紅.png")
    dh.write("輕軌站_竿蓁林.txt", ganzhenlin())
    dh.write("輕軌站_淡金鄧公.txt", danjin_denggong())
    for row in zip(("V04", "V05", "V06", "V07"), ("淡江大學", "淡金北新", "新市一路", "淡水行政中心"), dh.PASSAGES, (1, 1, 1, -1), (20.0, 20.5, 24.0, -22.5)):
        dh.write("輕軌站_%s.txt" % row[1], north_station(*row))
    for ref, name, way in (("V08", "濱海義山", -1), ("V09", "濱海沙崙", 1), ("V10", "淡海新市鎮", 1), ("V11", "崁頂", 1)):
        dh.write("輕軌站_%s.txt" % name, level_station(ref, name, way))
