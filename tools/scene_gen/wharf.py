"""漁人碼頭.txt、情人橋.txt、情人塔與福容飯店.txt:藍海線終點西邊的漁港(淡水第二漁港)與三個地標(世界座標子場景)。

位置量自 2024 年正射影像與 OSM,外觀比例依實景照片推算;情人塔高約 100 公尺、情人橋最高處約 12 公尺依旅遊資料。
樓層高度、鋼纜位置、碼頭高度、船與車的數量為估計。岸壁與防波堤的線在 bc.py。先跑 bc.py,之後要重跑 bc_town.py。
地標的檔頭有 farview,一般可視距離外也看得到。
"""
import math

import numpy as np

import bc
import dh as green
from bc_bridge import WHITE, ground, rod
from dh import PLAIN, STEEL, WALL

SEA, QUAY = bc.SEA, bc.QUAY
FAR_VIEW = 2500
rng = np.random.default_rng(57)
ROOF, CREAM, ROOMS, SHOPS, CLOCK = ("沿線/福容_%s.png" % n for n in ("屋瓦", "牆", "客房", "商場", "鐘"))
LATTICE, DISC, WOOD, BOARDS = "沿線/情人塔_桁架.png", "沿線/情人塔_座艙.png", "沿線/漁人碼頭_木棧道.png", "沿線/漁人碼頭_店面.png"
RAIL, HULL, CABIN, PAVING = "沿線/漁人碼頭_欄杆.png", "沿線/漁船_船身.png", "沿線/漁船_船艙.png", "沿線/漁人碼頭_鋪面.png"


def textures():
    noise = np.random.default_rng(9)

    def save(image, name, spread=3):
        image = np.array(image, float)
        image[..., :3] += noise.normal(0, spread, image.shape[:2] + (1,))
        green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/" + name)
    fill = lambda h, w, color: np.tile(np.array(color, float), (h, w, 1))
    image = fill(128, 128, (92, 116, 142))
    image[::16] -= 22                                            # 瓦片的橫線
    save(image, ROOF)
    save(fill(64, 64, (228, 219, 199)), CREAM)
    image = fill(96, 128, (228, 219, 199))                       # 一間客房寬 4 公尺:落地窗、陽台欄杆
    image[16:80, 14:114] = (70, 84, 94)
    image[16:80, 62:66] = (206, 204, 196)
    image[62:80, 14:114:6] = (214, 210, 200)
    image[60:63, 14:114] = (214, 210, 200)
    save(image, ROOMS)
    image = fill(96, 128, (230, 222, 204))                       # 商場外牆:成對的方窗
    image[24:70, 20:52] = image[24:70, 76:108] = (62, 72, 82)
    image[88:92] -= 26
    save(image, SHOPS)
    image = fill(128, 128, (228, 219, 199))
    y, x = np.mgrid[:128, :128] - 63.5
    r, turn = np.hypot(x, y), np.degrees(np.arctan2(y, x)) % 30
    image[r < 60] = (44, 50, 56)
    image[r < 53] = (186, 206, 206)
    image[(r > 42) & (r < 51) & (np.minimum(turn, 30 - turn) < 3)] = (30, 34, 40)
    image[(np.abs(x) < 2.5) & (y > -40) & (y < 4) | (np.abs(y - x * 0.4) < 2.5) & (x > -4) & (x < 26)] = (30, 34, 40)
    save(image, CLOCK, 2)
    image = fill(128, 128, (232, 236, 238))                      # 塔身的斜格桁架
    v, u = np.mgrid[:128, :128]
    hole = (np.abs((u - v) % 128 - 64) > 9) & (np.abs((u + v) % 128 - 64) > 9) & (v % 64 > 8) & (u % 64 > 8)
    image[hole] = (96, 134, 170)
    save(image, LATTICE)
    image = fill(64, 128, (226, 232, 234))
    image[14:46] = (54, 80, 98)
    image[14:46, ::16] = image[14:46, 1::16] = (214, 220, 222)
    save(image, DISC)
    image = fill(128, 128, (112, 82, 66)) + noise.normal(0, 9, (128, 1, 1))
    image[::8] -= 34
    save(image, WOOD)
    image = fill(96, 128, (150, 140, 126))                       # 木棧道下的店面
    image[26:92, 8:120] = (66, 74, 78)
    image[8:24, 8:120] = (156, 84, 62)
    image[26:92, 62:66] = (180, 176, 168)
    save(image, BOARDS)
    image = np.zeros((64, 128, 4))
    image[..., :3] = (126, 96, 78)
    image[4:12, :, 3] = image[30:35, :, 3] = image[50:55, :, 3] = image[:, :8, 3] = 255
    save(image, RAIL)
    image = fill(64, 64, (232, 234, 232))
    save(image, HULL)
    image = fill(64, 64, (236, 238, 236))
    image[12:36, 6:58] = (48, 62, 74)
    save(image, CABIN)
    image = fill(128, 128, (176, 122, 98)) + noise.normal(0, 7, (16, 16, 1)).repeat(8, 0).repeat(8, 1)
    image[::32] -= 26
    image[:, ::32] -= 26
    save(image, PAVING)


class Frame:
    """以一個角點、長軸方向與橫軸定出的建物座標:t 沿長軸,w 往旁邊"""

    def __init__(self, origin, ahead, side):
        self.o = np.array(origin, float)
        self.d = np.array(ahead, float) / math.hypot(*ahead)
        n = np.array((-self.d[1], self.d[0]))
        self.n = n * math.copysign(1, n @ np.array(side, float))
        self.ry = math.degrees(math.atan2(*self.d))

    def at(self, t, w):
        return self.o + self.d * t + self.n * w

    def box(self, rows, t, w, y, high, texture, uv=PLAIN):
        """t、w 各是 (起, 訖)"""
        p = self.at(sum(t) / 2, sum(w) / 2)
        rows.append("building %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f %s %s" % (p[0], y, p[1], self.ry, w[1] - w[0], t[1] - t[0], high, texture, uv))

    def roof(self, rows, t, w, y, high, top, texture=ROOF):
        """四坡屋頂;top 是頂面的 (寬, 長)"""
        p = self.at(sum(t) / 2, sum(w) / 2)
        rows.append("flexroof %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f %.2f %.2f 0 0 %s" % (p[0], y, p[1], self.ry, w[1] - w[0], t[1] - t[0], *top, high, texture))

    def spire(self, rows, t, w, y, size, body, slope, neck, peak):
        """方塔:塔身、四坡腰簷、小亭、尖頂"""
        half = size / 2
        self.box(rows, (t - half, t + half), (w - half, w + half), y, body, CREAM)
        self.roof(rows, (t - half - 0.6, t + half + 0.6), (w - half - 0.6, w + half + 0.6), y + body, slope, (size * 0.62, size * 0.62))
        q = size * 0.24
        y += body + slope
        for a in (-1, 1):                                        # 小亭四柱
            for b in (-1, 1):
                self.box(rows, (t + a * q - 0.5, t + a * q + 0.5), (w + b * q - 0.5, w + b * q + 0.5), y - 0.1, neck, CREAM)
        self.roof(rows, (t - size * 0.34, t + size * 0.34), (w - size * 0.34, w + size * 0.34), y + neck - 0.2, peak, (0.15, 0.15))
        p = self.at(t, w)
        rows.append("cylinder %.2f %.2f %.2f 0 0 0 0.08 4 %s %s" % (p[0], y + neck + peak - 0.6, p[1], STEEL, PLAIN))


def faced(frame, rows, t, w, y, high, texture, room=4.0):
    """窗戶大小一致的樓層:依長寬比切成接近正方的幾塊"""
    long, wide = t[1] - t[0], w[1] - w[0]
    n = max(1, round(long / wide))
    for i in range(n):
        frame.box(rows, (t[0] + long * i / n, t[0] + long * (i + 1) / n), w, y, high, texture, "0 0 0 2 %.2f 3" % (4 * round(wide / room)))


# --- 福容大飯店 ---
HOTEL = Frame((10429.5, 12953), (-134, -97), (10, -14))          # 泳池端的北角,長軸往東南


def hotel(rows):
    rows.append("#福容大飯店")
    base = QUAY - 1.0
    box, roof = HOTEL.box, HOTEL.roof
    for level in range(3):
        faced(HOTEL, rows, (0 if level < 2 else 14, 164), (0, 33), base + 1.0 + level * 4, 4, SHOPS)
    box(rows, (0, 164), (0, 33), base, 1.0, CREAM)
    box(rows, (2, 13), (3, 27), QUAY + 7.9, 0.5, "沿線/水池_水面.png")   # 屋頂泳池
    for t, w in (((0, 14), (0, 0.4)), ((0, 14), (32.6, 33)), ((0, 0.4), (0, 33))):
        box(rows, t, w, QUAY + 8, 1.1, CREAM)
    for i in range(8):                                           # 客房:兩端逐層內縮的露台,每層一道藍灰色披簷
        y = QUAY + 12 + 3.0 * i
        t, w = (18 + 4.2 * i, 146 - 3.6 * i), (1.0 + 0.35 * i, 32 - 0.35 * i)
        faced(HOTEL, rows, t, w, y, 3.0, ROOMS)
        roof(rows, (t[0] - 1.6, t[1] + 1.6), (w[0] - 1.0, w[1] + 1.0), y + 2.35, 0.75, (w[1] - w[0] - 0.4, t[1] - t[0] - 0.4))
    top = QUAY + 36
    box(rows, (66, 104), (8, 25), top, 2.2, CREAM)
    HOTEL.spire(rows, 57, 20, top, 13, 8.0, 5.0, 1.8, 8.0)
    HOTEL.spire(rows, 110, 20, top, 11.5, 5.0, 4.4, 1.4, 5.5)
    roof(rows, (140, 164.6), (1, 33.5), QUAY + 12, 2.6, (24, 16))        # 宴會廳的藍色屋面
    # 連接兩棟的空橋
    a, b = np.array((10437.0, 12901.5)), np.array((10470.0, 12899.0))
    green.beam(rows, a, b, QUAY + 5.5, QUAY + 5.5, 4.0, 3.6, SHOPS, "0 0 0 2 4 3")


# --- 商場與鐘樓 ---
MALL = Frame((10493, 12917), (28, -28), (-20, -20))


def mall(rows):
    rows.append("#漁人碼頭商場與鐘樓")
    t, w = (5, 47), (-1, 30)
    MALL.box(rows, t, w, QUAY - 1.0, 1.0, CREAM)
    for level in range(4):
        faced(MALL, rows, t, w, QUAY + 3.6 * level, 3.6, SHOPS)
    for i in range(3):                                           # 三層斜屋面,層間一道高窗
        y, a = QUAY + 14.4 + 3.4 * i, 2.6 * i
        MALL.roof(rows, (t[0] - 1.2 + a, t[1] + 1.2 - a), (w[0] - 1.2 + a, w[1] + 1.2 - a), y, 2.4, (w[1] - w[0] - 1.8 - 2 * a, t[1] - t[0] - 1.8 - 2 * a))
        if i < 2:
            MALL.box(rows, (t[0] + 1.8 + a, t[1] - 1.8 - a), (w[0] + 1.8 + a, w[1] - 1.8 - a), y + 2.3, 1.2, ROOMS, "0 0 0 2 40 3")
    MALL.spire(rows, 0, 4, QUAY, 12, 24, 5.2, 1.8, 9.5)
    for tt, ww in (((-6.12, -6.0), (2, 6)), ((-2, 2), (-2.12, -2.0))):
        MALL.box(rows, tt, ww, QUAY + 17.6, 4.0, CLOCK)
    MALL.box(rows, (8, 40), (30, 38), QUAY - 1, 6.0, SHOPS, "0 0 0 2 32 6")     # 南側矮一階的店面


# --- 情人塔 ---
def tower(rows):
    rows.append("#情人塔")
    x, z = 10281.6, 12821.8
    put = lambda y, radius, high, texture, uv=PLAIN: rows.append("cylinder %.2f %.2f %.2f 0 0 0 %.2f %.2f %s %s" % (x, y, z, radius, high, texture, uv))
    put(QUAY - 1, 12.5, 7.0, SHOPS, "0 0 0 2 72 6")
    put(QUAY + 6, 13.1, 0.6, CREAM)
    put(QUAY + 6.6, 5.2, 3.2, DISC, "0 0 0 2 16 3")
    put(QUAY, 1.75, 88, LATTICE, "0 0 0 2 8 48")
    put(QUAY + 60.0, 7.0, 2.6, DISC, "0 0 0 2 16 3")             # 環形座艙升到半空中的樣子
    put(QUAY + 62.6, 6.2, 0.7, WHITE)
    put(QUAY + 59.3, 5.6, 0.7, WHITE)
    put(QUAY + 87.5, 2.7, 6.0, DISC, "0 0 0 2 8 3")
    put(QUAY + 93.5, 2.9, 0.5, WHITE)
    put(QUAY + 94, 0.16, 11, WHITE)


# --- 情人橋 ---
NORTH, SOUTH = np.array((10803.1, 13044.0)), np.array((10827.6, 12898.9))
SPAN = math.hypot(*(SOUTH - NORTH))
AHEAD = (SOUTH - NORTH) / SPAN
RIGHT = np.array((-AHEAD[1], AHEAD[0]))


def arch(u):
    """橋面的場景高度:北端 5、跨中 12、南端 7.8 公尺(離水面)"""
    a, b, c = np.linalg.solve([(0, 0, 1), (0.25, 0.5, 1), (1, 1, 1)], (5.0, 12.0, 7.8))
    t = u / SPAN
    return SEA + a * t * t + b * t + c


def spot(u, side, y):
    p = NORTH + AHEAD * u + RIGHT * side
    return np.array((p[0], y, p[1]))


def lovers_bridge(rows):
    rows.append("#情人橋:橋面與欄杆")
    marks = np.linspace(0, SPAN, 25)
    flat = lambda u, side: spot(u, side, 0)[[0, 2]]
    for a, b in zip(marks, marks[1:]):
        def put(side, wide, y, high, texture=WHITE, uv=PLAIN):
            green.beam(rows, flat(a, side), flat(b, side), arch(a) + y, arch(b) + y, wide, high, texture, uv)
        put(0, 5.4, -0.55, 0.55)
        put(0, 4.6, 0, 0.05, PAVING, "0 0 0 2 6 6")
        put(0, 3.4, -1.3, 0.8)
        put(0, 1.8, -1.9, 0.7)
        for side in (-2.6, 2.6):
            put(side, 0.12, 1.0, 0.12)
            put(side, 0.06, 0.55, 0.08)
            rod(rows, spot(a, side, arch(a)), spot(a, side, arch(a) + 1.05), 0.12, 0.12, WHITE)
            rod(rows, spot((a + b) / 2, side, arch((a + b) / 2)), spot((a + b) / 2, side, arch((a + b) / 2) + 1.05), 0.12, 0.12, WHITE)
    # 北端接到地面的坡道、南端的階梯與平台
    green.beam(rows, flat(-17, 0), flat(0.2, 0), QUAY + 0.05 - 1.5, arch(0) - 1.5, 5.4, 1.5, PAVING, "0 0 0 2 6 8")
    deck = QUAY + 4.6
    low = QUAY - 0.5
    rows.append("#南端平台與橋墩")
    p = np.array((10832.0, 12875.5))
    rows.append("building %.2f %.2f %.2f 0 %.2f 0 40 18 %.2f %s 0 0 0 2 30 3" % (p[0], low, p[1], math.degrees(math.atan2(*AHEAD)), deck + 0.12 - low, PAVING))
    steps = 6
    for i in range(steps):                                       # 由橋面降到平台的階梯
        y = arch(SPAN) + (deck - arch(SPAN)) * (i + 1) / steps
        green.beam(rows, flat(SPAN + i * 2.2, 0), flat(SPAN + (i + 1) * 2.2, 0), low, low, 5.4, y - low, PAVING, "0 0 0 2 6 3")
    rod(rows, spot(SPAN * 0.87, 0, QUAY - 1), spot(SPAN * 0.87, 0, arch(SPAN * 0.87) - 1.8), 2.2, 1.6, WHITE)
    rod(rows, spot(18, 0, QUAY - 2), spot(18, 0, arch(18) - 1.8), 2.2, 1.6, WHITE)
    # 橋塔:橋的兩側各一腳,往南傾斜,在頂端合攏
    rows.append("#橋塔")
    foot = 43.5
    levels = np.linspace(2.0, 45.0, 15)
    lean = lambda y: foot + float(np.interp(y, (2, 10, 28, 45), (0, 1.6, 7.6, 12.4)))
    apart = lambda y: float(np.interp(y, (2, 12, 24, 36, 45), (8.4, 7.0, 4.4, 1.6, 0.75)))
    deep = lambda y: float(np.interp(y, (2, 12, 28, 45), (6.0, 4.6, 3.6, 2.2)))
    for side in (-1, 1):
        for a, b in zip(levels, levels[1:]):
            rod(rows, spot(lean(a), side * apart(a), SEA + a), spot(lean(b), side * apart(b), SEA + b), 1.7, deep((a + b) / 2), WHITE, "0 0 0 2 2 3")
        p = spot(foot, side * 8.4, 0)
        rows.append("building %.2f %.2f %.2f 0 %.2f 0 5 16 5 %s %s" % (p[0], SEA - 3, p[2], math.degrees(math.atan2(*AHEAD)), WALL, PLAIN))
    rows.append("#鋼纜")
    for u, y in ((56.5, 32), (67, 35), (76, 38), (86, 41), (94, 43.5), (1, 43.5), (4, 41), (8, 38), (12, 35)):
        for side in (-1, 1):
            rod(rows, spot(u, side * 2.5, arch(u)), spot(lean(y), side * apart(y), SEA + y), 0.13, 0.13, WHITE)


# --- 港區 ---
def flat_beam(rows, p, q, y, wide, high, texture, uv=None):
    p, q = np.array(p, float), np.array(q, float)
    green.beam(rows, p, q, y, y, wide, high, texture, uv or "0 0 0 2 %.2f %.2f" % (4 * wide / 6, 3 * math.hypot(*(q - p)) / 6))


def quays(rows):
    rows.append("#碼頭岸壁")
    points = np.array(bc.QUAYS, float)
    for i, (p, q) in enumerate(zip(points, points[1:])):
        size = math.hypot(*(q - p))
        left = np.array(((q - p)[1], -(q - p)[0])) / size
        if bc.wet([(p + q) / 2 + left * 3])[0]:                  # 陸地在哪一側
            left = -left
        narrow = size < 28 or i >= len(points) - 7
        wide = 5.0 if narrow else 9.0
        shift = left * wide / 2
        flat_beam(rows, p + shift, q + shift, SEA - 2.4, wide, QUAY + 0.07 + 0.006 * (i % 4) - SEA + 2.4, WALL, "0 0 0 2 6 %.2f" % (3 * size / 12))
        edge = left * 0.25
        flat_beam(rows, p + edge, q + edge, QUAY + 0.08, 0.4, 0.22, "沿線/黃黑緣石.png")
    rows.append("#突堤")
    for p, q, wide in (((11072, 12918), (11072, 12988), 12), ((10687, 13003), (10687, 12944), 12), ((10772, 12894), (10771, 12921), 9), ((10953, 12904), (10948, 12950), 4),
                       ((11244, 13088), (11142, 13074), 9), ((11142, 13074), (11118, 13046), 8), ((11079, 13182), (11079, 13144), 5)):
        flat_beam(rows, p, q, SEA - 2.4, wide, QUAY - SEA + 2.5, WALL)


def moles(rows):
    rows.append("#防波堤")
    for line in ([(11060, 12914), (11120, 12922), (11200, 12936), (11275, 12944), (11343, 12935)], [(11262, 13078), (11302, 13046), (11388, 13018)], [(11262, 13078), (11236, 13130), (11198, 13190), (11172, 13244)]):
        for p, q in zip(line, line[1:]):
            flat_beam(rows, p, q, SEA - 1.5, 7.5, 5.2, WALL)
    rows.append("#消波塊與拋石")
    for line, count, big in ((bc.straight(bc.SOUTH_MOLE, 3.6), 2, 2.1), (bc.straight(bc.NORTH_MOLE, 3.6), 2, 2.1), (bc.straight([p for p in bc.RIVER_BANK if p[0] > 10450], 3.6), 2, 1.9)):
        for p in line:
            for _ in range(count):
                q, w = p + rng.uniform(-2.4, 2.4, 2), big * rng.uniform(0.7, 1.2)
                rows.append("building %.2f %.2f %.2f %.0f %.0f %.0f %.2f %.2f %.2f %s %.2f %.2f 0 2 1 1" % (
                    q[0], SEA - 0.3, q[1], rng.uniform(-25, 25), rng.uniform(0, 180), rng.uniform(-25, 25), w, w * rng.uniform(0.7, 1.2), w * 0.9, WALL, *rng.random(2)))


def boardwalk(rows):
    """南側的木棧道:底下是店面,屋頂是棧道"""
    rows.append("#木棧道")
    line = np.array([(10484, 12814.5), (10601, 12834.8), (10723, 12856), (10814, 12871.8), (10945, 12894.7), (11031, 12909.5)])
    for p, q in zip(line, line[1:]):
        size = math.hypot(*(q - p))
        flat_beam(rows, p, q, QUAY - 1, 9.5, 5.2, BOARDS, "0 0 0 2 %.1f 3.6" % size)
        flat_beam(rows, p, q, QUAY + 4.2, 13.5, 0.4, WOOD, "0 0 0 2 12 %.2f" % (3 * size / 4))
        way = (q - p) / size
        for side in (-6.6, 6.6):
            shift = np.array((way[1], -way[0])) * side
            flat_beam(rows, p + shift, q + shift, QUAY + 4.6, 0.12, 1.1, RAIL, "0 0 0 2 %.1f 3" % (4 * size / 2.4))
    rows.append("#木棧道上的涼亭")
    for p in ((10590, 12832.9), (10716, 12854.8), (10948, 12895.2)):
        for a in (-2.6, 2.6):
            for b in (-2.6, 2.6):
                rows.append("building %.2f %.2f %.2f 0 0 0 0.5 0.5 3.6 %s %s" % (p[0] + a, QUAY + 4.6, p[1] + b, WOOD, PLAIN))
        rows.append("flexroof %.2f %.2f %.2f 0 9.6 0 8.6 8.6 0.6 0.6 2.2 0 0 %s" % (p[0], QUAY + 8.1, p[1], ROOF))


def ship(groups, p, ry, long, tall):
    """船身上寬下窄,船艙一塊"""
    wide = long * 0.3
    x, z = p
    r = math.radians(ry)
    groups[0].append("flexroof %.2f %.2f %.2f 0 %.1f 0 %.2f %.2f %.2f %.2f %.2f 0 0 %s" % (x, SEA - 0.3, z, ry, wide * 0.62, long * 0.72, wide, long, 0.3 + long * 0.13, HULL))
    y = SEA + long * 0.13
    back = -long * 0.08
    groups[1].append("building %.2f %.2f %.2f 0 %.1f 0 %.2f %.2f %.2f %s 0 0 0 2 4 3" % (x + math.sin(r) * back, y - 0.05, z + math.cos(r) * back, ry, wide * 0.7, long * 0.36, long * 0.15, CABIN))
    if tall:
        groups[2].append("cylinder %.2f %.2f %.2f 0 0 0 0.06 %.1f %s %s" % (x, y + long * 0.15, z, long * 0.45, STEEL, PLAIN))


def boats(rows):
    groups = [], [], []
    pontoon = []
    rows.append("#浮動碼頭與船")
    piers = (((10611, 13050), (10623, 12968), 9), ((10569, 13048), (10585, 12958), 9), ((10532, 13010), (10546, 12944), 7), ((10603, 12856), (10596, 12904), 8),
             ((11198, 13131), (11092, 13116), 9))
    for p, q, long in piers:
        p, q = np.array(p, float), np.array(q, float)
        size = math.hypot(*(q - p))
        way = (q - p) / size
        side = np.array((way[1], -way[0]))
        flat_beam(pontoon, p, q, SEA - 0.3, 2.4, 0.9, WALL)
        for s in np.arange(4, size - 1, long * 0.42):
            for k in (-1, 1):
                if rng.random() < 0.12:
                    continue
                m, scale = p + way * s, long * rng.uniform(0.75, 1.05)
                ship(groups, m + side * k * (1.6 + scale / 2), math.degrees(math.atan2(*(side * k))) + rng.uniform(-4, 4), scale, rng.random() < 0.3)
        for s in np.arange(6, size, 18):
            m = p + way * s + side * 1.4
            pontoon.append("cylinder %.2f %.2f %.2f 0 0 0 0.35 6.5 %s %s" % (m[0], SEA - 2, m[1], "沿線/素面黑.png", PLAIN))
    # 沿岸壁停靠
    for p, q, step, long in (((10578, 12851), (10506, 12933), 21, 17), ((10682, 12997), (10630, 13047), 12, 9), ((10752, 13004), (10797, 13013), 15, 13), ((10853, 13030), (10855, 13095), 15, 13),
                             ((10590, 12852), (10745, 12874), 26, 13), ((10848, 12915), (10896, 12923), 9, 9), ((10965, 12909), (11062, 12924), 20, 10), ((10870, 13100), (10975, 13123), 19, 12),
                             ((10984, 13066), (10981, 13120), 13, 12), ((11064, 12932), (11064, 12982), 16, 13), ((11140, 13172), (11088, 13173), 7, 10)):
        p, q = np.array(p, float), np.array(q, float)
        size = math.hypot(*(q - p))
        way = (q - p) / size
        for s in np.arange(step / 2, size, step):
            if rng.random() < 0.85:
                across = step < long
                ry = math.degrees(math.atan2(*way)) + (90 if across else 0) + rng.uniform(-3, 3)
                ship(groups, p + way * s, ry, long * rng.uniform(0.8, 1.0), rng.random() < 0.6)
    ship(groups, (10950 + 9, 12938), 100, 14, False)
    for part in (pontoon, *groups):
        rows += part
    return len(groups[0])


def buildings(rows):
    rows.append("#漁會、魚市、安檢所")
    house = Frame((10740.9, 13043.9), (6, -29), (30, 6))         # 漁會:紅磚樓房與深色屋頂
    for level in range(2):
        house.box(rows, (0, 29.6), (0, 30.6), QUAY - 0.5 + level * 4, 4, "沿線/公寓_紅磚.png", "0 0 0 2 16 3")
    house.roof(rows, (-1, 30.6), (-1, 31.6), QUAY + 7.5, 1.6, (27, 26), "沿線/舊站房瓦.png")
    house.box(rows, (-4, 7), (6, 24), QUAY + 7.5, 4.5, "沿線/公寓_紅磚.png", "0 0 0 2 12 3")
    house.roof(rows, (-5, 8), (5, 25), QUAY + 12, 1.6, (15, 8), "沿線/舊站房瓦.png")
    market = Frame((10756.9, 13146.8), (55, 9), (4, -26))        # 魚市
    market.box(rows, (0, 58), (0, 26), QUAY - 0.5, 6, BOARDS, "0 0 0 2 40 3")
    market.roof(rows, (-1.5, 28), (-1.5, 27.5), QUAY + 5.5, 4.2, (3, 6), "沿線/舊站房瓦.png")
    market.roof(rows, (30, 59.5), (-1.5, 27.5), QUAY + 5.5, 5.4, (3, 6), "沿線/舊站房瓦.png")
    office = Frame((11035.2, 13141.1), (6.7, -50), (-35, -4.6))  # 安檢所
    for level in range(3):
        office.box(rows, (0, 50), (0, 35), QUAY - 0.5 + level * 3.6, 3.6, "沿線/公寓_灰.png", "0 0 0 2 24 3")
    office.box(rows, (0, 50), (0, 35), QUAY + 10.3, 0.5, WALL)
    for x, z, w, l, ry, high in ((10588, 13082, 11, 30, 80, 4), (10931, 13131, 14, 14, 10, 4), (10913, 13126, 12, 14, 10, 4), (10871, 13126, 18, 22, 10, 6), (11012, 13156, 12, 40, 80, 6), (11008, 13212, 14, 28, 0, 5)):
        rows.append("building %d %.2f %d 0 %d 0 %d %d %d 沿線/廠房牆.png 0 0 0 2 8 3" % (x, QUAY - 0.5, z, ry, w, l, high))
        rows.append("building %d %.2f %d 0 %d 0 %.1f %.1f 0.3 沿線/廠房屋頂.png 0 0 0 2 8 6" % (x, QUAY + high - 0.5, z, ry, w + 1, l + 1))


def paving(rows):
    """廣場、停車場、觀海路;高度依序錯開,不共平面"""
    rows.append("#廣場、停車場與道路")

    def slab(ring_center, ry, wide, long, up, texture, uv):
        x, z = ring_center
        rows.append("building %.1f %.3f %.1f 0 %.1f 0 %.1f %.1f 0.5 %s %s" % (x, QUAY - 0.5 + up, z, ry, wide, long, texture, uv))
    slab((10345, 12939), 54, 42, 118, 0.05, "沿線/柏油.png", "0 0 0 2 28 60")                    # 飯店北側停車場
    slab((10395, 12876), 54, 26, 150, 0.03, PAVING, "0 0 0 2 26 113")
    for i, turn in enumerate(np.linspace(-68, 58, 12)):                                      # 扇形廣場
        r = math.radians(turn)
        slab((10425 + 44 * math.sin(r), 12806 + 44 * math.cos(r)), turn, 24, 34, 0.09 + 0.007 * i, PAVING, "0 0 0 2 24 26")
    slab((10425, 12818), 80, 26, 92, 0.2, "沿線/廣場磚.png", "0 0 0 2 26 69")
    slab((10453, 12915), 10, 12, 74, 0.19, PAVING, "0 0 0 2 12 56")
    slab((10705, 13078), 80, 40, 104, 0.05, "沿線/柏油.png", "0 0 0 2 27 52")                    # 北岸停車場
    slab((10803, 13085), 10, 44, 50, 0.07, "沿線/廣場磚.png", "0 0 0 2 44 38")
    for k in range(24):                                                                      # 圓環廣場
        r = math.radians(k * 15)
        slab((10470 + 21 * math.sin(r), 12984 + 21 * math.cos(r)), k * 15, 8.0, 17, 0.1 + 0.004 * (k % 6), PAVING, "0 0 0 2 6 13")
    road = np.array([(10262, 12913), (10331.6, 12967.6), (10413.2, 13031), (10432.6, 13039.5), (10600.4, 13105.5), (10745, 13166)], float)
    for i, (p, q) in enumerate(zip(road, road[1:])):
        flat_beam(rows, p, q, QUAY - 0.4, 8, 0.52 + 0.004 * i, "沿線/道路.png", "0 0 0 2 4 %.2f" % (3 * math.hypot(*(q - p)) / 9))


def cars_and_trees(rows):
    rows.append("#停放的車輛")
    body, top = {}, {}
    for (x, z), ry, columns, count in (((10345, 12939), 54, (-14, -8, 8, 14), 34), ((10705, 13078), 80, (-14, -8, 8, 14), 30)):
        r = math.radians(ry)
        for column in columns:
            for s in np.arange(-count * 1.4, count * 1.4, 2.8):
                if rng.random() > 0.42:
                    continue
                p = (x + math.sin(r) * s + math.cos(r) * column, z + math.cos(r) * s - math.sin(r) * column)
                color, turn = ("白", "黑", "灰", "銀", "紅")[rng.choice(5, p=(0.32, 0.2, 0.22, 0.2, 0.06))], ry + 90 + 180 * (rng.random() < 0.5)
                body.setdefault(color, []).append("flexroof %.2f %.2f %.2f 0 %.1f 0 1.78 4.4 1.66 4.24 .86 0 0 沿線/汽車_%s.png" % (p[0], QUAY + 0.17, p[1], turn, color))
                top.setdefault(color, []).append("flexroof %.2f %.2f %.2f 0 %.1f 0 1.6 2.8 1.24 1.6 .56 0 0 沿線/汽車_%s_車頂.png" % (p[0], QUAY + 1.03, p[1], turn, color))
    for group in (body, top):
        for part in group.values():
            rows += part
    rows.append("#樹")
    groups = {n: [] for n in ("樹_平原深", "樹_闊葉", "樹_平原淺")}
    areas = (((10330, 12968), (10425, 13036), 5, 9), ((10312, 12874), (10425, 12960), 4, 10), ((10358, 12842), (10404, 12884), 3, 10), ((10476, 12868), (10484, 12930), 4, 9), ((10534, 12868), (10492, 12938), 3, 10),
             ((10520, 13066), (10740, 13156), 9, 10), ((10838, 13036), (10838, 13096), 9, 8), ((10788, 13030), (10778, 13066), 5, 8), ((10880, 13160), (10960, 13230), 60, 11), ((10560, 13125), (10700, 13180), 24, 8),
             ((10845, 13115), (10830, 13220), 5, 9), ((10640, 13035), (10740, 13025), 8, 8))
    for p, q, spread, step in areas:
        p, q = np.array(p, float), np.array(q, float)
        size = math.hypot(*(q - p))
        for s in np.arange(0, size, step):
            for _ in range(max(1, int(spread / 8))):
                m = p + (q - p) * s / size + rng.uniform(-spread / 2, spread / 2, 2)
                if bc.shore([m])[0][0] > 5:
                    groups[("樹_平原深", "樹_闊葉", "樹_平原淺")[rng.integers(3)]].append("tree %.1f %.2f %.1f %.1f" % (m[0], min(ground(*m), QUAY + 3) - 0.2, m[1], rng.uniform(4, 8)))
    for name, part in groups.items():
        rows += [row + " 沿線/%s.png" % name for row in part]


def write(name, title, builders, far=True):
    rows = ["#%s(世界座標子場景),由 tools/scene_gen/wharf.py 產生;部分尺寸為估計" % title, "#位置: © OpenStreetMap contributors (ODbL)、國土測繪中心 2024 年正射影像"] + ["farview %d" % FAR_VIEW] * far
    for build in builders:
        part = []
        build(part)
        order = lambda row: ([t for t in row.split() if t.startswith("沿線/")] or [""])[0]
        rows += [r for r in part if r.startswith("#")][:1] + sorted((r for r in part if not r.startswith("#")), key=lambda r: (r.split()[0], order(r)))
    green.write(name + ".txt", rows)


def main():
    textures()
    write("情人塔與福容飯店", "漁人碼頭的情人塔、福容大飯店與商場鐘樓", (hotel, mall, tower))
    write("情人橋", "漁人碼頭的情人橋:單塔斜張人行橋", (lovers_bridge,))
    write("漁人碼頭", "淡水第二漁港:岸壁、防波堤、木棧道、漁船與廣場", (paving, quays, moles, boardwalk, boats, buildings, cars_and_trees), False)


if __name__ == "__main__":
    main()
