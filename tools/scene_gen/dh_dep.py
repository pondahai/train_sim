"""淡海機廠.txt:淡海輕軌崁頂站後方的機廠(世界座標子場景),只供觀看,不能行駛。

軌道、房屋、廠內道路與範圍在 dh_dep.json(OSM);水池、圓形車場、路口鋪面的位置量自 2024 年航照。
房屋的樓層與外觀依新北市捷運局的介紹影片,高度為估計。平台由 dh.py 整平(DEPOT_MARGIN),街景由 dh_town.py 讓出範圍。
下面一律用機廠座標:a 沿廠房長邊往西、b 往北,原點 ORIGIN;高度以場地鋪面 GROUND 為 0。
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

SP = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [SP, "tools", "."]
import dh

DATA = json.load(open(SP + "/dh_dep.json", encoding="utf-8"))
ORIGIN, U = np.array((8399.0, 15043.0)), np.array((0.92355, 0.38347))
V = np.array((-U[1], U[0]))
RAIL_TOP = 0.17                                  # 軌頂高出場地鋪面
GROUND = dh.yt(dh.LENGTH) + 0.15 - RAIL_TOP      # 正線終點的軌頂是軌道基準 +0.15
STORAGE = 41.0, 264.0, 5.6, 24.4, 8.6            # 儲車廠:a 起訖、b 起訖、高
WORKSHOP = ((76, 212, 33.5, 90), (86, 212, 90, 97), (115, 212, 97, 105))   # 維修工廠、洗車廠
WORKSHOP_HIGH = 12.8
DOORS = 42.0, 51.0, 69.0, 78.0, 84.0, 91.0, 101.0                          # 維修工廠西側各股道的門
OFFICE = -5.0, 20.5, 39.5, 76.5, 25.0            # 管理中心大樓
PONDS = (((8433, 15160), (8417, 15148), (8427, 15133), (8404, 15114), (8408, 15105), (8446, 15121)),
         ((8425, 15081), (8393, 15067), (8399, 15051), (8432, 15064)))     # 世界座標
YELLOW = -36.4, -12.6, -56.0, -31.0              # 新市六路口的黃色鋪面
PLATE = -46.0, 370.0, -38.0, 140.0               # 場地圖的範圍
TRAM = 34.5
WALL, WHITE, STEEL, PLAIN = dh.WALL, dh.WHITE, dh.STEEL, dh.PLAIN
rng = np.random.default_rng(29)
rows = []


def local(points):
    points = np.atleast_2d(np.asarray(points, float)) - ORIGIN
    return np.c_[points @ U, points @ V]


def world(a, b):
    return ORIGIN + a * U + b * V


def bar(p, q, y, width, high, texture, uv=PLAIN, roll=0.0, y1=None):
    """機廠座標兩點間的長方塊,y 是底面高"""
    dh.beam(rows, world(*p), world(*q), GROUND + y, GROUND + (y if y1 is None else y1), width, high, texture, uv, roll)


def box(a0, a1, b0, b1, y, high, texture, uv=PLAIN):
    m = (b0 + b1) / 2
    bar((a0 + 0.06, m), (a1 - 0.06, m), y, b1 - b0, high, texture, uv)


def face(p, q, y, high, texture, repeat=1, thick=0.16):
    """貼在牆面上的薄板:沿 p 到 q 重複 repeat 次"""
    bar(p, q, y, thick, high, "沿線/機廠_%s.png" % texture, "0 0 0 2 %g 3" % (4 * repeat))


def rail_line(item):
    """OSM 折線在彎道處補成平滑曲線,點距約 3 公尺"""
    line = local(item["line"])
    keep = [line[0]]
    for p in line[1:]:
        if math.hypot(*(p - keep[-1])) > 0.8:
            keep.append(p)
    line = np.array(keep)
    if line[:, 1].min() < -50:                                   # 接正線終點:由終點的位置與方向平順接出
        line = line[np.argsort(line[:, 1])]
        point, heading = min((dh.at(dh.LENGTH), (dh.IN[0, 1:3], dh.IN[0, 3] + math.pi)), key=lambda k: math.hypot(*(local(k[0])[0] - line[0])))
        start, way = local(point)[0], np.array((math.cos(heading), math.sin(heading)))
        way = np.array((way @ U, way @ V))
        line = np.vstack([start - way * 6, start, start + way * 5, line[line[:, 1] > -32]])
    if len(line) < 3:
        return line
    padded = np.vstack([2 * line[0] - line[1], line, 2 * line[-1] - line[-2]])
    result = [line[0]]
    for p0, p1, p2, p3 in zip(padded, padded[1:], padded[2:], padded[3:]):
        size = math.hypot(*(p2 - p1))
        t1, t2 = p2 - p0, p3 - p1
        t1, t2 = t1 / math.hypot(*t1) * size, t2 / math.hypot(*t2) * size
        n = max(1, round(size / 3)) if size < 90 else 1
        for t in np.arange(1, n + 1) / n:
            result.append((2 * t ** 3 - 3 * t ** 2 + 1) * p1 + (t ** 3 - 2 * t ** 2 + t) * t1 + (3 * t ** 2 - 2 * t ** 3) * p2 + (t ** 3 - t ** 2) * t2)
    return np.array(result)


def indoor(p):
    return any(a0 < p[0] < a1 and b0 < p[1] < b1 for a0, a1, b0, b1 in WORKSHOP)


# --- 貼圖 ---
def save(image, name):
    image.save("textures/沿線/機廠_%s.png" % name)


def panel(w, h, color, joint=(206, 210, 210), step=(64, 48)):
    image = Image.new("RGB", (w, h), color)
    draw = ImageDraw.Draw(image)
    for x in range(0, w, step[0]):
        draw.line((x, 0, x, h), fill=joint)
    for y in range(0, h, step[1]):
        draw.line((0, y, w, y), fill=joint)
    return image, draw


MINT, MINT_JOINT, PALE, GLASS, FRAME = (150, 208, 180), (134, 190, 164), (232, 236, 236), (52, 64, 72), (150, 158, 160)


def window(draw, x0, y0, x1, y1, n=1):
    draw.rectangle((x0, y0, x1, y1), fill=GLASS)
    for i in range(1, n):
        x = x0 + (x1 - x0) * i / n
        draw.line((x, y0, x, y1), fill=FRAME, width=2)
    draw.line((x0, y0 + (y1 - y0) * 0.35, x1, y0 + (y1 - y0) * 0.35), fill=(86, 100, 108))
    draw.rectangle((x0, y0, x1, y1), outline=FRAME)


def textures():
    save(panel(256, 192, PALE)[0], "白牆")
    save(panel(256, 192, MINT, MINT_JOINT)[0], "綠牆")
    image, draw = panel(256, 256, PALE, step=(256, 300))         # 儲車廠一跨 8 公尺、高 8.6 公尺
    draw.rectangle((14, 62, 242, 206), fill=GLASS)
    for x in range(14, 243, 38):
        draw.line((x, 62, x, 206), fill=(196, 202, 202), width=3)
    for y in (62, 104, 160, 206):
        draw.line((14, y, 242, y), fill=(196, 202, 202), width=3)
    draw.rectangle((0, 18, 255, 48), fill=MINT)
    draw.rectangle((0, 206, 255, 255), fill=(222, 224, 222))
    draw.rectangle((0, 0, 9, 255), fill=(214, 218, 218))
    save(image, "儲車廠牆")
    image, draw = panel(384, 384, MINT, MINT_JOINT, (64, 64))    # 維修工廠一跨 11 公尺、高 12.8 公尺
    draw.rectangle((0, 0, 383, 46), fill=PALE)
    window(draw, 20, 74, 364, 122, 9)
    window(draw, 20, 196, 364, 268, 9)
    draw.rectangle((0, 340, 383, 383), fill=(206, 208, 204))
    draw.rectangle((0, 46, 12, 383), fill=PALE)
    save(image, "維修廠牆")
    image, draw = panel(192, 256, (196, 202, 204), step=(192, 9))   # 捲門,4.8 公尺寬
    draw.rectangle((0, 0, 191, 255), outline=(110, 118, 122), width=8)
    save(image, "捲門")
    dark = Image.new("RGB", (64, 64), (30, 34, 36))
    save(dark, "門洞")
    # 管理中心:南面淺綠斜帶與橫窗,東面白牆與直條窗
    image, draw = panel(384, 256, PALE)
    draw.polygon([(0, 30), (250, 30), (300, 120), (384, 170), (384, 256), (0, 256)], fill=MINT)
    draw.line([(250, 30), (300, 120), (384, 170)], fill=(250, 252, 250), width=6)
    for floor in range(6):
        y = 20 + floor * 40
        for x in (24, 92, 160, 228, 300):
            window(draw, x, y, x + 44, y + 18, 3)
    save(image, "管理中心_綠面")
    image, draw = panel(384, 256, PALE)
    for x in (44, 178, 306):
        for floor in range(6):
            window(draw, x, 14 + floor * 40, x + 26, 46 + floor * 40)
    for floor in range(1, 6):
        window(draw, 92, 20 + floor * 40, 152, 36 + floor * 40, 4)
        window(draw, 228, 20 + floor * 40, 288, 36 + floor * 40, 4)
    save(image, "管理中心_白面")
    image, draw = panel(384, 256, PALE)                          # 土木軌道廠長邊:五層橫條窗
    draw.rectangle((0, 40, 383, 230), fill=MINT)
    for y in (24, 70, 116, 162, 206):
        window(draw, 16, y, 368, y + 20, 14)
    save(image, "土木廠_長邊")
    image, draw = panel(256, 256, PALE, step=(52, 42))           # 正面:左下列車門、右側直條窗
    window(draw, 26, 20, 128, 52, 6)
    window(draw, 146, 24, 168, 50, 2)
    window(draw, 184, 20, 212, 70, 2)
    window(draw, 184, 90, 212, 224, 2)
    draw.rectangle((30, 176, 142, 255), fill=(28, 32, 34))
    save(image, "土木廠_正面")
    image, draw = panel(256, 256, (128, 134, 142), (150, 154, 158), (256, 300))   # 屋頂太陽能板,一張 12 公尺見方
    for y in range(6, 250, 42):
        for x in range(4, 250, 21):
            draw.rectangle((x, y, x + 18, y + 34), fill=(74 + (x * 7 + y) % 9, 82 + (x + y) % 7, 98), outline=(168, 172, 178))
    save(image, "太陽能板")
    image = Image.fromarray(np.clip(np.array((112, 104, 96)) + np.random.default_rng(4).normal(0, 15, (256, 128, 1)), 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(image)                                 # 道碴與枕木:寬 2.8、長 4.8 公尺,8 根
    for y in range(6, 256, 32):
        draw.rectangle((8, y, 119, y + 11), fill=(146, 142, 134), outline=(104, 98, 90))
    save(image, "枕木")
    tram_textures()
    ground_texture()


TEAL = (112, 196, 208)


def tram_textures():
    """五節輕軌列車:側面整列一張,車頭一張"""
    image = Image.new("RGB", (1024, 112), TEAL)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1023, 12), fill=(236, 240, 240))
    draw.rectangle((0, 16, 1023, 62), fill=(30, 36, 42))
    draw.rectangle((0, 84, 1023, 111), fill=(222, 230, 232))
    draw.rectangle((0, 102, 1023, 111), fill=(58, 62, 66))
    for x in (120, 372, 640, 892):                               # 車門
        draw.rectangle((x - 26, 14, x + 26, 100), fill=(48, 56, 62), outline=(224, 232, 232), width=2)
        draw.line((x, 14, x, 100), fill=(150, 160, 164), width=2)
    for x in (206, 410, 614, 818):                               # 車節之間的折棚
        draw.rectangle((x - 9, 8, x + 9, 104), fill=(52, 54, 58))
    for x in range(20, 1010, 44):
        draw.line((x, 16, x, 62), fill=(64, 74, 82))
    save(image, "列車側面")
    image = Image.new("RGB", (128, 160), TEAL)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((12, 10, 116, 98), 14, fill=(26, 32, 38))
    draw.rectangle((34, 14, 94, 26), fill=(60, 44, 20))
    for x in (12, 92):
        draw.rounded_rectangle((x, 112, x + 24, 122), 4, fill=(244, 246, 240))
    draw.rectangle((0, 142, 127, 159), fill=(58, 62, 66))
    save(image, "列車車頭")
    save(Image.new("RGB", (32, 32), (214, 220, 222)), "列車車頂")


def ground_texture():
    """整個場地畫成一張圖:草地、道碴、柏油、混凝土、水池"""
    w, h = 2048, 876
    a0, a1, b0, b1 = PLATE
    spot = lambda p: ((p[0] - a0) / (a1 - a0) * w, (b1 - p[1]) / (b1 - b0) * h)
    scale = w / (a1 - a0)
    image = Image.new("RGB", (w, h), (112, 128, 74))
    draw = ImageDraw.Draw(image)

    def stroke(line, width, color):
        points = [spot(p) for p in line]
        draw.line(points, fill=color, width=round(width * scale), joint="curve")
        r = width * scale / 2
        for x, y in points:
            draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
    stone, asphalt, concrete = (122, 112, 102), (84, 84, 86), (164, 162, 154)
    lines = [rail_line(item) for item in DATA["rails"]]
    for line in lines:
        stroke(line, 6.4, stone)
    area = lambda points, color: draw.polygon([spot(p) for p in points], fill=color)
    area([(212, 34), (226, 38), (248, 70), (256, 88), (262, 108), (212, 108)], stone)      # 維修工廠西側的咽喉
    for a, b in ((222, 47), (222, 62), (232, 87), (226, 97)):                              # 股道之間的草
        draw.ellipse((*spot((a - 6, b + 1.3)), *spot((a + 6, b - 1.3))), fill=(112, 128, 74))
    area([(-19, -36), (-2, -36), (-2, 2), (41, 3), (41, 34), (76, 34), (76, 29), (264, 29), (264, 37), (41, 37), (41, 39), (-19, 39)], asphalt)
    area([(20.5, 38), (76, 38), (76, 52), (60, 52), (20.5, 50)], concrete)
    for road in DATA["roads"]:
        stroke(local(road), 6.5, asphalt)
    area([(322, 62), (314, 72), (328, 78), (346, 78), (346, 40), (338, 30)], asphalt)
    stroke([(333.5, 96.5), (333.6, 96.5)], 25, asphalt)
    for a, b, c, d, _ in (STORAGE, OFFICE):
        area([(a - 1.5, c - 1.5), (b + 1.5, c - 1.5), (b + 1.5, d + 1.5), (a - 1.5, d + 1.5)], concrete)
    stroke([(-17, 33), (252, 33)], 0.25, (222, 184, 70))
    stroke([(-9, -34), (-9, 28)], 0.25, (222, 184, 70))
    for pond in PONDS:
        area(local(pond), (74, 92, 78))
    noise = np.random.default_rng(6)
    grain = noise.normal(0, 4, (h, w, 1)) + np.kron(noise.normal(0, 5, (h // 12 + 1, w // 12 + 1)), np.ones((12, 12)))[:h, :w, None]
    image = Image.fromarray(np.clip(np.asarray(image) + grain, 0, 255).astype("uint8"))
    image = image.quantize(96, dither=Image.Dither.NONE)
    save(image.transpose(Image.Transpose.TRANSVERSE), "場地")    # 對應方塊頂面的貼圖方向


# --- 物件 ---
def plate():
    """場地圖沿長邊切成 4 公尺寬的條狀鋪面,每條的南北端依機廠範圍;貼圖位移取自方塊頂面的展開位置"""
    a0, a1, b0, b1 = PLATE
    ring = local(DATA["ring"])
    for s in np.arange(a0, a1, 4.0):
        m, cuts = s + 2.0, []
        for p, q in zip(ring, np.roll(ring, -1, 0)):
            if (p[0] > m) != (q[0] > m):
                cuts.append(p[1] + (m - p[0]) / (q[0] - p[0]) * (q[1] - p[1]))
        cuts.sort()
        for low, high in zip(cuts[::2], cuts[1::2]):
            u, v = (high - low) / (b1 - b0), 4.0 / (a1 - a0)
            c = (low + high) / 2
            bar((s + 0.06, c), (s + 3.94, c), -0.5, high - low, 0.5, "沿線/機廠_場地.png",
                "%.5f %.5f 0 2 %.5f %.5f" % (((low - b0) / (b1 - b0) - u) % 1, (s - a0) / (a1 - a0), 4 * u, 3 / 0.99 * v))


def tracks():
    total = 0
    rows.append("#股道")
    for number, item in enumerate(DATA["rails"]):
        line = rail_line(item)
        beds, rails = [], []
        for p, q in zip(line, line[1:]):
            size = math.hypot(*(q - p))
            n = max(1, math.ceil(size / 40))
            for i in range(n):
                s, e = p + (q - p) * i / n, p + (q - p) * (i + 1) / n
                m = (s + e) / 2
                if indoor(m) or m[1] < -57.3:
                    continue
                side = np.array((-(e - s)[1], (e - s)[0])) / math.hypot(*(e - s)) * 0.75
                if m[1] > 1 and not (STORAGE[0] < m[0] < STORAGE[1] and m[1] < 26):
                    beds.append((s, e))
                rails += [(s + side, e + side), (s - side, e - side)]
                total += size / n
        for s, e in beds:
            bar(s, e, -0.2, 2.8, 0.25 + 0.0025 * (number % 14), "沿線/機廠_枕木.png", "0 0 0 2 4 %.2f" % (3 * math.hypot(*(e - s)) / 4.8))
        for s, e in rails:
            bar(s, e, 0.0, 0.1, RAIL_TOP, dh.BRIGHT)
    print("股道 %.0f 公尺" % total)


def catenary():
    """場內電車線與電桿"""
    rows.append("#電車線")
    poles = []
    for item in DATA["rails"]:
        line = rail_line(item)
        size = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
        if size[-1] < 45:
            continue
        steps = np.linspace(0, size[-1], max(2, round(size[-1] / 14)) + 1)
        points = np.c_[np.interp(steps, size, line[:, 0]), np.interp(steps, size, line[:, 1])]
        for i, (p, q) in enumerate(zip(points, points[1:])):
            m = (p + q) / 2
            if m[1] < -56 or indoor(p) or indoor(q) or STORAGE[0] < m[0] < STORAGE[1] + 2 and m[1] < 26:
                continue
            bar(p, q, 5.7, 0.05, 0.05, STEEL)
            if i % 2:
                continue
            across = np.array((-(q - p)[1], (q - p)[0])) / math.hypot(*(q - p))
            for sign in (1, -1):
                c = p + across * sign * 2.5
                if free_spot(c) and all(math.hypot(*(c - k)) > 9 for k in poles):
                    poles.append(c)
                    x, z = world(*c)
                    rows.append("cylinder %.2f %.2f %.2f 0 0 0 .15 7.2 %s 0 0 0 2 1 1" % (x, GROUND, z, WHITE))
                    bar(c, p, 6.1, 0.08, 0.08, WHITE)
                    break
    print("電桿", len(poles))


def free_spot(c):
    """不壓到任何股道、房屋與道路"""
    for item in DATA["rails"]:
        line = rail_line(item)
        a, d = line[:-1], np.diff(line, axis=0)
        t = np.clip(((c - a) * d).sum(1) / (d * d).sum(1), 0, 1)
        if np.hypot(*(a + t[:, None] * d - c).T).min() < 2.2:
            return False
    solid = [STORAGE[:4], OFFICE[:4], *WORKSHOP, (255, 296, 57, 80), (314, 341, 26, 74), (-19, 41, -60, 38)]
    return not any(a0 - 1 < c[0] < a1 + 1 and b0 - 1 < c[1] < b1 + 1 for a0, a1, b0, b1 in solid) and c[1] > -30


def storage():
    rows.append("#儲車廠")
    a0, a1, b0, b1, high = STORAGE
    office = a0 + 20                                             # 東端兩層樓的辦公室
    box(a0, office, b0, b1, -0.2, high + 1.2, "沿線/機廠_白牆.png", "0 0 0 2 16 6")
    for b, sign in ((b0, -1), (b1, 1)):
        face((a0, b + sign * 0.02), (office, b + sign * 0.02), 0, high, "儲車廠牆", 2.5)
    face((a0 - 0.02, b0), (a0 - 0.02, b1), 0.3, 6.6, "維修廠牆", 2)
    box(office + 1, office + 8, b0 + 3, b0 + 10, high + 1, 2.6, "沿線/機廠_白牆.png")
    for b in (b0, b1):                                           # 中空,看得到裡面的列車
        face((office, b), (a1, b), -0.2, high + 0.2, "儲車廠牆", round((a1 - office) / 8), 0.3)
    box(office, a1, b0 - 0.4, b1 + 0.4, high, 0.4, "沿線/機廠_白牆.png", "0 0 0 2 80 3")
    n = 4
    for i in range(n):                                           # 屋頂分四段,每段鋪太陽能板、中央一條採光天窗
        s, e = office + (a1 - office) * i / n + 1.2, office + (a1 - office) * (i + 1) / n - 1.2
        for c, d in ((b0 + 0.8, 14.2), (15.8, b1 - 0.8)):
            box(s, e, c, d, high + 0.4, 0.18, "沿線/機廠_太陽能板.png", "0 0 0 2 2.7 %.1f" % (3 * (e - s) / 12))
        box(s + 2, e - 2, 14.5, 15.5, high + 0.4, 0.7, "沿線/素面黑.png")
    bar((a1 + 0.1, b0 - 0.4), (a1 + 0.1, b1 + 0.4), 5.9, 0.5, high - 5.5, "沿線/機廠_白牆.png", "0 0 0 2 16 3")   # 西端門楣
    for a in np.arange(office + 8, a1 + 1, 8.0):
        box(a - 0.25, a + 0.25, 15.8, 16.4, 0, high, WHITE)


def workshop():
    rows.append("#維修工廠、洗車廠")
    high = WORKSHOP_HIGH
    for a0, a1, b0, b1 in WORKSHOP:
        box(a0, a1, b0, b1, -0.2, high + 0.2, "沿線/機廠_白牆.png", "0 0 0 2 %d 12" % (4 * round((a1 - a0) / 6)))
    edge = [((76, 33.5), (212, 33.5)), ((76, 33.5), (76, 90)), ((76, 90), (86, 90)), ((86, 90), (86, 97)), ((86, 97), (115, 97)),
            ((115, 97), (115, 105)), ((115, 105), (212, 105))]
    for p, q in edge:
        size = math.hypot(q[0] - p[0], q[1] - p[1])
        face(p, q, 0, high, "維修廠牆", max(1, round(size / 11)), 0.24)
    face((212, 33.5), (212, 105), 6.4, high - 6.4, "白牆", 12, 0.24)          # 西面:上半白牆,下半各股道的捲門
    face((212, 33.5), (212, 105), 0, 6.4, "綠牆", 12, 0.2)
    for i, b in enumerate(DOORS):
        face((212.06, b - 2.2), (212.06, b + 2.2), 0, 5.8, "門洞" if i % 3 == 1 else "捲門", 1, 0.3)
    cuts = (77.5, 143.5, 145.5, 210.5)                           # 屋頂兩大片,採光天窗沿長邊
    strips = np.linspace(35, 89, 6)
    for a0, a1 in (cuts[:2], cuts[2:]):
        for c, d in zip(strips, strips[1:]):
            box(a0, a1, c + 0.5, d - 0.5, high, 0.25, "沿線/機廠_太陽能板.png", "0 0 0 2 3.3 %.1f" % (3 * (a1 - a0) / 12))
            if d < 88:
                box(a0 + 5, a1 - 4, d - 0.45, d + 0.45, high, 0.9, "沿線/素面黑.png")
    box(145.5, 210.5, 91, 104, high, 0.25, "沿線/機廠_太陽能板.png", "0 0 0 2 4.3 16")
    for p, q in edge + [((212, 33.5), (212, 105))]:              # 女兒牆
        bar(p, q, high, 0.3, 0.9, WHITE)
    box(98, 106, 36, 42, high, 3.2, "沿線/機廠_白牆.png")                        # 屋頂機房
    box(84, 95, 35.5, 40, high, 1.6, "沿線/機廠_白牆.png")


def tilted(center, size, angle, y, high, texture, uv):
    """不與廠房平行的房屋:angle 是長邊與 a 軸的夾角"""
    d = np.array((math.cos(math.radians(angle)), math.sin(math.radians(angle)))) * size[0] / 2
    c = np.array(center, float)
    bar(c - d, c + d, y, size[1], high, texture, uv)
    n = np.array((-d[1], d[0])) / math.hypot(*d) * size[1] / 2
    return c - d - n, c + d - n, c + d + n, c - d + n


def others():
    rows.append("#管理中心大樓")
    a0, a1, b0, b1, high = OFFICE
    box(a0, a1, b0, b1, -0.2, high + 0.2, "沿線/機廠_白牆.png", "0 0 0 2 20 18")
    face((a0, b0), (a1, b0), 0, high, "管理中心_綠面")
    face((a1, b0), (a1, b1), 0, high, "管理中心_綠面")
    face((a0, b0), (a0, b1), 0, high, "管理中心_白面")
    face((a0, b1), (a1, b1), 0, high, "管理中心_白面")
    for p, q in (((a0, b0), (a1, b0)), ((a1, b0), (a1, b1)), ((a0, b0), (a0, b1)), ((a0, b1), (a1, b1))):
        bar(p, q, high, 0.35, 1.3, WHITE)
    box(a0 + 4, a1 - 5, b0 + 8, b0 + 22, high, 3.6, "沿線/機廠_白牆.png", "0 0 0 2 8 3")
    box(a0 + 2, a1 - 2, b0 - 3, b0, 3.6, 0.4, WHITE)                             # 門廊雨遮
    rows.append("#土木軌道廠")
    c = tilted((329, 50.5), (43, 17), 75.5, -0.2, 20.2, "沿線/機廠_白牆.png", "0 0 0 2 16 15")
    face(c[0], c[1], 0, 20, "土木廠_長邊")
    face(c[3], c[2], 0, 20, "土木廠_長邊")
    face(c[2], c[1], 0, 20, "土木廠_正面")
    face(c[0], c[3], 0, 20, "管理中心_白面", 0.5)
    for p, q in zip(c, np.roll(c, -1, 0)):
        bar(p, q, 20, 0.35, 1.0, WHITE)
    tilted((329, 50.5), (36, 13), 75.5, 20, 0.35, "沿線/機廠_太陽能板.png", "0 0 0 2 4 9")
    rows.append("#變電站與水處理設施")
    for a0, a1, b0, b1, high in ((255, 296, 57.5, 70, 8.0), (255, 279, 70, 80, 8.0), (288, 296, 70, 80, 8.0), (234, 259, 39.5, 49, 5.0)):
        box(a0, a1, b0, b1, -0.2, high + 0.2, "沿線/機廠_綠牆.png", "0 0 0 2 %d 6" % (4 * round((a1 - a0) / 6)))
        box(a0 + 0.8, a1 - 0.8, b0 + 0.8, b1 - 0.8, high, 0.2, "沿線/機廠_太陽能板.png", "0 0 0 2 %.1f %.1f" % ((b1 - b0) / 3, (a1 - a0) / 4))
    for p, q, repeat in (((255, 57.4), (296, 57.4), 4), ((234, 39.4), (259, 39.4), 2), ((254.9, 57.5), (254.9, 80), 2)):
        face(p, q, 0.6, 4.2, "維修廠牆", repeat)
    box(272, 285, 34, 38, 0, 2.6, "沿線/機廠_白牆.png", "0 0 0 2 8 3")
    box(286.5, 297.5, 34.5, 47, 0, 3.0, "沿線/機廠_白牆.png", "0 0 0 2 8 3")
    c = tilted((42.6, 78.7), (28, 17.5), 14.5, -0.2, 8.6, "沿線/機廠_綠牆.png", "0 0 0 2 16 6")
    face(c[0], c[1], 0.4, 7.6, "維修廠牆", 3)
    for p, q in zip(c, np.roll(c, -1, 0)):
        bar(p, q, 8.4, 0.3, 0.9, WHITE)
    tilted((42.6, 78.7), (24, 14), 14.5, 8.4, 0.3, "沿線/機廠_太陽能板.png", "0 0 0 2 4 6")
    rows.append("#水池護欄")
    for pond in PONDS:
        points = local(pond)
        for p, q in zip(points, np.roll(points, -1, 0)):
            bar(p, q, -0.1, 0.3, 0.45, WALL, None)
            bar(p, q, 1.05, 0.06, 0.06, "沿線/機廠_綠牆.png")
            for t in np.arange(0, 1, 2.5 / math.hypot(*(q - p))):
                x, z = world(*(p + (q - p) * t))
                rows.append("building %.2f %.2f %.2f 0 67.5 0 .06 .06 .8 沿線/機廠_綠牆.png %s" % (x, GROUND + 0.3, z, PLAIN))


def trams():
    rows.append("#停放的列車")

    def tram(p, d):
        """p 是列車中心,d 是方向"""
        d = np.array(d, float) / math.hypot(*d)
        p = np.array(p, float)
        half = TRAM / 2 - 1.5
        bar(p - d * half, p + d * half, 0.5, 2.62, 2.75, "沿線/機廠_列車側面.png")
        bar(p - d * (half - 0.4), p + d * (half - 0.4), 3.25, 2.3, 0.22, "沿線/機廠_列車車頂.png")
        for k in (-12.6, -6.4, 0, 6.4, 12.6):
            bar(p + d * (k - 1.8), p + d * (k + 1.8), 3.45, 1.5, 0.3, "沿線/機廠_列車車頂.png")
        for sign in (-1, 1):                                     # 車頭:下段直立、擋風玻璃往後斜
            q = p + d * sign * (half + 0.75)
            x, z = world(*q)
            way = U * d[0] * sign + V * d[1] * sign
            ry = math.degrees(math.atan2(*way))
            rows.append("building %.2f %.2f %.2f 0 %.2f 0 2.5 1.6 1.1 沿線/輕軌淺藍.png %s" % (x, GROUND + 0.5, z, ry, PLAIN))
            c = p + d * sign * (half + 0.62)
            x, z = world(*c)
            rows.append("building %.2f %.2f %.2f -26 %.2f 0 2.46 .5 1.95 沿線/機廠_列車車頭.png %s" % (x, GROUND + 1.35, z, ry, PLAIN))
    tram((-31.6, 25), (-0.05, 1))                                # 往機廠的入口
    tram((196, 113.9), (1, 0))                                   # 北側測試軌
    for a, k in ((246, 0), (246, 2), (208, 0), (208, 1), (170, 2), (246, 3), (170, 1), (120, 0), (120, 2)):
        p, q = (((62, 22), (264, 23)), ((62, 18), (264, 20)), ((61, 14), (264, 14)), ((61, 10), (264, 10)))[k]
        t = (a - 17 - p[0]) / (q[0] - p[0])
        tram((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t), (q[0] - p[0], q[1] - p[1]))


def border():
    rows.append("#圍籬、出入口與路口鋪面")
    ring = local(DATA["ring"])
    for p, q in zip(ring, np.roll(ring, -1, 0)):
        size = math.hypot(*(q - p))
        n = max(1, round(size / 12))
        for i in range(n if size > 0.5 else 0):
            s, e = p + (q - p) * i / n, p + (q - p) * (i + 1) / n
            m = (s + e) / 2
            if m[1] < 0 and m[0] < 0 and not m[0] < -34:         # 出入口
                continue
            bar(s, e, -0.6, 0.25, 1.1, WALL, "0 0 0 2 %.1f .5" % (size / n / 2))
            bar(s, e, 0.5, 0.05, 1.8, "沿線/鐵柵.png", "0 0 0 2 %.1f 3" % (4 * round(size / n / 6)))
    a0, a1, b0, b1 = YELLOW
    bar(((a0 + a1) / 2 + 1.2, b0), ((a0 + a1) / 2 - 1.6, b1), -0.35, a1 - a0, 0.35 + 0.11, "沿線/黃色鋪面.png", "0 0 0 2 16 15")
    box(-4.5, -1, 12, 17, 0, 3, "沿線/機廠_白牆.png")                            # 警衛室
    box(-5.2, -0.3, 11.4, 17.6, 3, 0.25, "沿線/機廠_綠牆.png")


def main():
    rows.extend(["#淡海機廠(世界座標子場景),由 tools/scene_gen/dh_dep.py 產生;只供觀看,房屋高度為估計",
                 "#資料來源: © OpenStreetMap contributors (ODbL)、內政部國土測繪中心"])
    textures()
    rows.append("#場地")
    plate()
    tracks()
    catenary()
    storage()
    workshop()
    others()
    trams()
    border()
    dh.write("淡海機廠.txt", rows)
    print("物件", len(rows))


if __name__ == "__main__":
    main()
