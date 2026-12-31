"""1904 年淡水的十處歷史建築:產生獨立子場景 鄞山寺.txt、淡水龍山寺.txt、滬尾礮臺.txt、淡水福佑宮.txt、得忌利士洋行.txt、淡水海關碼頭.txt、小白宮.txt、馬偕故居.txt、滬尾偕醫館.txt、牛津學堂.txt 與貼圖 textures/沿線/淡水古蹟_*.png。

自身座標 +z 是正面(海關碼頭的 +z 朝陸地),原點在地面;匯入位置與角度在 ts.py 的 MODELS。
平面輪廓取自 OSM(© OpenStreetMap contributors,ODbL)。洋行前棟的五開間磚拱、石砌山牆與後棟的九個磚拱依維基百科的文字說明;
小白宮的拱數(正面 11、東西各 4)、三面迴廊、煙囪與抬高的地基依淡水古蹟博物館摺頁;
馬偕故居的輪廓量自國土測繪中心正射影像,正面 9 拱、9 階石階、老虎窗與兩支煙囪依近年照片,側面拱數與後方讀書樓是推估;
偕醫館的輪廓依 OSM,門面依近年照片,朝向與後棟是推估;
牛津學堂的輪廓依 OSM,二進二護龍、凹壽門廊、護龍山牆一門二窗依數位典藏的文字,女兒牆與小尖塔依近年照片,各進深分配與高度是推估;
鄞山寺、龍山寺、滬尾礮臺的輪廓依 OSM 與國土測繪中心正射影像,礮臺的回字形配置與四個礮座依淡水古蹟博物館摺頁;各部分的高度與門面是推估;
高度、門窗、彩繪、廟的進深分配、碼頭倉庫與洋樓的外觀都是示意。
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
P = "沿線/淡水古蹟_"
ROAD = "沿線/泥路_1904.png"
ONE = " 0 0 0 2 4 3"                              # 每面剛好一張
rng = np.random.default_rng(1796)
BRICK, STONE, WOOD, DARK, RED = (166, 86, 64), (158, 152, 138), (92, 66, 46), (44, 38, 36), (150, 38, 30)
out = []


# --- 貼圖 ---
def base(w, h, kind):
    image = Image.new("RGB", (w, h), dict(brick=(136, 70, 54), stone=(116, 110, 100), plaster=(214, 206, 188))[kind])
    draw = ImageDraw.Draw(image)
    if kind != "plaster":
        bw, bh, tone = (22, 8, BRICK) if kind == "brick" else (52, 24, STONE)
        for j in range(h // bh + 1):
            for i in range(-1, w // bw + 1):
                k = int(rng.integers(-12, 13))
                x = i * bw + (j % 2) * bw // 2
                draw.rectangle((x, j * bh, x + bw - 2, j * bh + bh - 2), fill=tuple(c + k for c in tone))
    return image, draw


def arch(draw, x0, x1, y0, y1, fill, frame, m=8):
    """半圓拱:y0 是拱頂,y1 是底"""
    r = (x1 - x0) / 2
    for g, c in ((m, frame), (0, fill)):
        draw.pieslice((x0 - g, y0 - g, x1 + g, y0 + 2 * r + g), 180, 360, fill=c)
        draw.rectangle((x0 - g, y0 + r, x1 + g, y1), fill=c)


def save(image, name, colors=64):
    if image.mode == "RGB":
        image = image.quantize(colors)
    image.save("textures/" + P + name)


def arcade(name, w, h, bays, top, half, leaf, kind="brick"):
    """一排磚拱;leaf 是拱內的木門(True)或深色通廊"""
    image, draw = base(w, h, kind)
    frame = (190, 112, 84) if kind == "brick" else (184, 176, 158)
    for k in range(bays):
        x = w * (k + .5) / bays
        arch(draw, x - half, x + half, top, h, WOOD if leaf else DARK, frame)
        if leaf:
            draw.line((x, top, x, h), fill=DARK, width=4)
            draw.rectangle((x - half, top + half, x + half, top + half + 5), fill=DARK)
    draw.rectangle((0, 0, w, 14), fill=frame)
    draw.rectangle((0, h - 16, w, h), fill=STONE)
    save(image, name)


def textures():
    for tone, groove, ridge, wall, name in (((146, 72, 52), (106, 50, 40), (98, 56, 48), STONE, "紅瓦石牆"),
                                            ((146, 72, 52), (106, 50, 40), (98, 56, 48), BRICK, "紅瓦磚牆"),
                                            ((172, 84, 52), (124, 56, 38), (84, 96, 88), (196, 172, 146), "廟瓦")):
        image = Image.new("RGB", (512, 512), tone)           # 左四分之三是兩個斜面,右四分之一是山牆
        draw = ImageDraw.Draw(image)
        for y in range(0, 512, 8):
            draw.rectangle((0, y, 384, y + 2), fill=groove)
        for x in (0, 184, 376):
            draw.rectangle((x, 0, x + 8, 511), fill=ridge)
        draw.rectangle((384, 0, 511, 511), fill=wall)
        save(image, name + ".png", 16)
    save(base(256, 192, "brick")[0], "磚.png")
    save(base(256, 192, "stone")[0], "石.png")
    save(base(64, 64, "plaster")[0], "灰泥.png", 8)
    arcade("洋行正面.png", 1024, 256, 5, 70, 66, True)
    arcade("洋行後棟.png", 1152, 192, 9, 48, 40, True)
    image, draw = base(1024, 160, "brick")                    # 倉庫長牆:扶壁間開高窗,每三間一個大門
    for k in range(9):
        x = 1024 * (k + .5) / 9
        if k % 3 == 1:
            draw.rectangle((x - 34, 40, x + 34, 160), fill=WOOD, outline=(188, 180, 160), width=5)
            draw.line((x, 44, x, 160), fill=DARK, width=4)
        else:
            draw.rectangle((x - 22, 44, x + 22, 84), fill=DARK, outline=(188, 180, 160), width=5)
            draw.line((x, 48, x, 82), fill=(150, 142, 126), width=3)
        draw.rectangle((1024 * k / 9 - 7, 0, 1024 * k / 9 + 7, 160), fill=(150, 76, 58))
    draw.rectangle((0, 146, 1024, 160), fill=STONE)
    save(image, "倉庫長牆.png")
    image, draw = base(384, 384, "brick")                     # 洋樓:上下兩層拱廊
    for floor in (0, 1):
        for k in range(3):
            x = 384 * (k + .5) / 3
            arch(draw, x - 42, x + 42, 34 + 192 * floor, 176 + 192 * floor, DARK, (196, 186, 164))
            if not floor:
                draw.rectangle((x - 42, 140, x + 42, 146), fill=(196, 186, 164))
                for q in range(-36, 40, 12):
                    draw.line((x + q, 146, x + q, 176), fill=(196, 186, 164), width=3)
        draw.rectangle((0, 180 + 192 * floor, 384, 192 + 192 * floor), fill=(196, 186, 164))
    save(image, "洋樓.png")
    # 廟的正面(三開間):石雕牆堵、中門與兩側門、圓窗
    image, draw = base(1024, 320, "stone")
    gold, blue = (214, 168, 74), (52, 84, 104)
    draw.rectangle((0, 0, 1024, 64), fill=(112, 34, 28))      # 樑枋彩繪
    for x in range(0, 1024, 64):
        draw.rectangle((x + 6, 8, x + 58, 30), fill=blue, outline=gold, width=2)
        draw.ellipse((x + 20, 36, x + 44, 58), fill=gold)
    for x, half in ((512, 74), (190, 48), (834, 48)):
        draw.rectangle((x - half - 12, 78, x + half + 12, 320), fill=(120, 114, 104))
        draw.rectangle((x - half, 90, x + half, 320), fill=RED)
        draw.line((x, 90, x, 320), fill=DARK, width=4)
        for side in (-1, 1):                                  # 門神用色塊示意
            c = x + side * half / 2
            r = half * .3
            draw.ellipse((c - r * .5, 122, c + r * .5, 122 + r), fill=(226, 190, 156))
            draw.polygon(((c - r, 290), (c - r * .8, 156), (c + r * .8, 156), (c + r, 290)), fill=blue if side > 0 else (60, 104, 72), outline=gold)
    for x in (352, 672):
        draw.ellipse((x - 44, 130, x + 44, 218), fill=(86, 80, 72), outline=(184, 176, 158), width=7)
        for q in range(-28, 30, 14):
            draw.line((x + q, 142, x + q, 206), fill=(170, 162, 146), width=4)
    save(image, "廟正面.png", 96)
    image = Image.new("RGB", (384, 128), (92, 28, 24))        # 匾
    draw = ImageDraw.Draw(image)
    draw.rectangle((5, 5, 378, 122), outline=gold, width=7)
    font = next((f for f in ("C:/Windows/Fonts/kaiu.ttf", "C:/Windows/Fonts/msjh.ttc") if os.path.exists(f)), None)
    if font:
        from PIL import ImageFont
        draw.text((192, 64), "宮佑福", font=ImageFont.truetype(font, 92), fill=gold, anchor="mm")     # 由右往左讀
    save(image, "匾.png")
    image = Image.new("RGBA", (1024, 160), (0, 0, 0, 0))      # 燕尾脊:兩端翹起、末端分叉,用透明貼圖
    draw = ImageDraw.Draw(image)
    curve = lambda x: 112 - 92 * abs(x / 512 - 1) ** 3.2
    for x in range(8, 1016):
        y = curve(x)
        draw.line((x, y, x, y + 34), fill=(196, 172, 146, 255))
        draw.line((x, y, x, y + 7), fill=(150, 66, 46, 255))
        if 14 < x % 48 < 40 and 90 < x < 934:
            draw.line((x, y + 12, x, y + 27), fill=((60, 116, 92, 255), (190, 74, 52, 255), (214, 168, 74, 255))[x // 48 % 3])
    for s in (0, 1):
        q = lambda x: 1023 - x if s else x
        draw.polygon(((q(90), curve(90) + 14), (q(0), 0), (q(12), 0), (q(110), curve(110) + 4)), fill=(150, 66, 46, 255))
    save(image, "燕尾脊.png")

    # 牛津學堂:護龍山牆(一門二窗)、開拱窗的側牆、凹壽裡的前廳、綠釉花磚女兒牆
    keep = rng.bit_generator.state                                                           # 畫完還原亂數,後面的貼圖才不會跟著變
    louver = (112, 36, 46)

    def leaf(x, half, top, low):
        arch(draw, x - half, x + half, top, low, louver, (186, 104, 78), 8)
        for y in range(int(top + half), low - 6, 10):
            draw.line((x - half + 6, y, x - 4, y), fill=(78, 24, 32), width=3)
            draw.line((x + 4, y, x + half - 6, y), fill=(78, 24, 32), width=3)
    image, draw = base(620, 380, "brick")
    for x in (115, 505):
        leaf(x, 44, 130, 290)
        draw.rectangle((x - 56, 290, x + 56, 302), fill=STONE)
    leaf(310, 58, 84, 380)
    save(image, "學堂山牆.png")
    image, draw = base(1900, 380, "brick")
    for k in range(6):
        x = 1900 * (k + .5) / 6
        leaf(x, 46, 120, 290)
        draw.rectangle((x - 60, 290, x + 60, 302), fill=STONE)
    draw.rectangle((0, 350, 1900, 380), fill=STONE)
    save(image, "學堂側牆.png")
    image, draw = base(1100, 380, "brick")
    arch(draw, 484, 616, 60, 380, (30, 26, 26), (186, 104, 78), 10)
    draw.rectangle((494, 150, 540, 380), fill=(58, 62, 84))
    draw.rectangle((560, 150, 606, 380), fill=(58, 62, 84))
    for x in (330, 770):
        leaf(x, 42, 130, 290)
    for x in (150, 950):
        draw.rectangle((x - 48, 170, x + 48, 240), fill=(44, 42, 42), outline=STONE, width=5)
    save(image, "學堂前廳.png")
    image, draw = base(1100, 110, "brick")                                                   # 上半是綠釉花磚,下半是石門楣
    for k in range(4):
        x0, x1 = 16 + k * 271, 271 + k * 271
        draw.rectangle((x0, 6, x1 - 14, 48), fill=(36, 74, 62))
        for x in range(int(x0), int(x1) - 30, 20):
            draw.ellipse((x, 8, x + 18, 26), outline=(92, 158, 128), width=3)
            draw.ellipse((x, 28, x + 18, 46), outline=(92, 158, 128), width=3)
    draw.rectangle((60, 62, 1040, 104), fill=(74, 72, 68))
    if font:
        draw.text((550, 83), "理學堂大書院   OXFORD COLLEGE   1882", font=ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 32) if os.path.exists("C:/Windows/Fonts/msjh.ttc") else ImageFont.truetype(font, 32), fill=(222, 216, 200), anchor="mm")
    save(image, "學堂女兒牆.png")
    rng.bit_generator.state = keep

    # 小白宮:拱圈透空的白牆、迴廊內牆、台基、四坡瓦頂
    white, line = (232, 229, 219), (198, 194, 182)
    for name, w, bays in (("白宮正面.png", 2048, 11), ("白宮側面.png", 832, 4)):
        image = Image.new("RGBA", (w, 296), white + (255,))
        draw = ImageDraw.Draw(image)
        for k in range(bays):
            x, half = w * (k + .5) / bays, 65
            arch(draw, x - half, x + half, 52, 296, (0, 0, 0, 0), line + (255,), 7)
            draw.rectangle((x - half - 26, 112, x - half, 122), fill=line + (255,))          # 拱腳線
            draw.rectangle((x + half, 112, x + half + 26, 122), fill=line + (255,))
        for x in range(0, w, 3):                                                             # 簷下陰影與雨痕
            draw.line((x, 0, x, 10 + int(rng.integers(0, 14))), fill=(196, 193, 183, 255), width=3)
        draw.rectangle((0, 24, w, 31), fill=line + (255,))
        save(image, name)
    for name, w, bays in (("白宮內牆.png", 1600, 7), ("白宮後牆.png", 1024, 5)):
        image = Image.new("RGB", (w, 296), (214, 210, 198))
        draw = ImageDraw.Draw(image)
        for k in range(bays):
            x = w * (k + .5) / bays
            low = 290 if name == "白宮內牆.png" else 210
            draw.rectangle((x - 46, 66, x + 46, low), fill=(240, 237, 228))
            draw.rectangle((x - 38, 74, x + 38, low), fill=(134, 44, 36))                    # 落地門窗與百葉
            for y in range(82, low - 6, 9):
                draw.line((x - 32, y, x - 4, y), fill=(92, 28, 24), width=3)
                draw.line((x + 4, y, x + 32, y), fill=(92, 28, 24), width=3)
        save(image, name)
    # 馬偕故居:拱圈透空、拱間有白欄杆;內牆是白百葉,正中是玻璃門
    for name, w, bays in (("故居正面.png", 1800, 9), ("故居側面.png", 1600, 8)):
        image = Image.new("RGBA", (w, 400), white + (255,))
        draw = ImageDraw.Draw(image)
        for k in range(bays):
            x, half = w * (k + .5) / bays, 74
            arch(draw, x - half, x + half, 76, 400, (0, 0, 0, 0), line + (255,), 5)
            for s in (-1, 1):
                draw.rectangle((x + s * 87 - 15, 146, x + s * 87 + 15, 162), fill=line + (255,))      # 柱頭
                draw.rectangle((x + s * 87 - 15, 378, x + s * 87 + 15, 400), fill=line + (255,))
            if bays == 9 and k == 4:                                                         # 正中對著石階,沒有欄杆
                continue
            for y0, y1 in ((318, 328), (386, 394)):
                draw.rectangle((x - half, y0, x + half, y1), fill=white + (255,))
            for q in range(-66, 74, 12):
                draw.rectangle((x + q, 328, x + q + 5, 386), fill=white + (255,))
        for y, h in ((8, 5), (22, 9), (44, 4)):                                              # 簷口線腳
            draw.rectangle((0, y, w, y + h), fill=line + (255,))
        save(image, name)
    for name, front in (("故居內牆正面.png", True), ("故居內牆側面.png", False)):
        image = Image.new("RGB", (1400, 400), (216, 213, 203))
        draw = ImageDraw.Draw(image)
        for x in (170, 440, 960, 1230) if front else (170, 440, 700, 960, 1230):
            draw.rectangle((x - 52, 96, x + 52, 396), fill=(190, 187, 176))
            draw.rectangle((x - 44, 104, x + 44, 396), fill=(238, 236, 228))
            for y in range(112, 388, 9):
                for a in (-38, 4):
                    draw.line((x + a, y, x + a + 34, y), fill=(186, 184, 174), width=3)
        if front:
            draw.rectangle((590, 70, 810, 400), fill=(240, 238, 230))
            for a in range(604, 790, 32):                                                    # 門上氣窗
                draw.rectangle((a, 84, a + 24, 118), fill=DARK)
            for a in (604, 772):
                for y in (136, 196, 256):
                    draw.rectangle((a, y, a + 24, y + 50), fill=DARK)
            for a in (652, 712):
                draw.rectangle((a, 170, a + 40, 280), fill=DARK)
            draw.line((700, 130, 700, 400), fill=(170, 168, 158), width=4)
        save(image, name)
    image = Image.new("RGB", (640, 330), (222, 219, 209))
    draw = ImageDraw.Draw(image)
    for x in (110, 320, 530):
        draw.rectangle((x - 50, 90, x + 50, 250), fill=(190, 187, 176))
        draw.rectangle((x - 42, 98, x + 42, 242), fill=(238, 236, 228))
        for y in range(106, 238, 9):
            for a in (-36, 4):
                draw.line((x + a, y, x + a + 32, y), fill=(186, 184, 174), width=3)
    save(image, "讀書樓牆.png")
    # 偕醫館:白漆磚牆,正中扁拱大開口裡是對開門、兩側各兩扇拱窗與放射狀氣窗,左右各一扇大拱窗
    own = np.random.default_rng(1879)                                                        # 自己的亂數,才不會改到後面的貼圖

    def washed(w, h):
        image = Image.new("RGB", (w, h), (222, 220, 212))
        draw = ImageDraw.Draw(image)
        for j in range(h // 14 + 1):
            for i in range(-1, w // 40 + 1):
                k, x = int(own.integers(-7, 8)), i * 40 + (j % 2) * 20
                draw.rectangle((x, j * 14, x + 38, j * 14 + 12), fill=(230 + k, 228 + k, 221 + k))
        return image, draw
    image, draw = washed(1370, 380)
    save(image, "偕醫館牆.png")
    blue, trim = (186, 198, 204), (206, 198, 178)

    def lattice(x0, x1, y0, y1):
        """扁拱裡的放射狀氣窗"""
        draw.pieslice((x0 - 10, y0 - 10, x1 + 10, 2 * y1 - y0 + 10), 180, 360, fill=trim)
        draw.pieslice((x0, y0, x1, 2 * y1 - y0), 180, 360, fill=DARK)
        c = (x0 + x1) / 2
        for a in np.linspace(.06, math.pi - .06, 27):
            draw.line((c, y1, c - math.cos(a) * (x1 - x0) / 2, y1 - math.sin(a) * (y1 - y0)), fill=blue, width=5)
    draw.rectangle((455, 118, 915, 380), fill=trim)
    lattice(465, 905, 34, 122)
    draw.rectangle((465, 118, 905, 380), fill=blue)
    draw.rectangle((625, 132, 745, 380), fill=(24, 20, 20))
    for c in (505, 583, 787, 865):
        arch(draw, c - 29, c + 29, 142, 262, (46, 54, 60), (214, 222, 226), 5)
        draw.line((c, 142, c, 262), fill=(214, 222, 226), width=4)
        for y in (182, 222):
            draw.line((c - 29, y, c + 29, y), fill=(214, 222, 226), width=4)
        draw.rectangle((c - 29, 282, c + 29, 366), outline=(150, 164, 172), width=4)
    draw.rectangle((590, 62, 780, 112), fill=(34, 30, 30), outline=trim, width=3)
    if font:
        draw.text((685, 87), "館醫偕尾滬", font=ImageFont.truetype(font, 34), fill=(222, 214, 190), anchor="mm")      # 由右往左讀
    for c in (215, 1155):
        lattice(c - 95, c + 95, 70, 140)
        draw.rectangle((c - 105, 138, c + 105, 312), fill=trim)
        draw.rectangle((c - 95, 138, c + 95, 302), fill=blue)
        for y in range(146, 298, 9):
            for a in (-88, 4):
                draw.line((c + a, y, c + a + 84, y), fill=(140, 152, 160), width=3)
    draw.rectangle((0, 352, 455, 380), fill=STONE)
    draw.rectangle((915, 352, 1370, 380), fill=STONE)
    save(image, "偕醫館正面.png", 96)
    image, draw = base(1024, 64, "stone")
    for x in range(40, 1024, 128):                                                           # 台基的通氣孔
        draw.rectangle((x, 20, x + 22, 40), fill=DARK)
    save(image, "白宮台基.png")
    image = Image.new("RGB", (1024, 1024), (168, 86, 58))
    draw = ImageDraw.Draw(image)
    for x in range(0, 1024, 8):
        k = int(rng.integers(-12, 13))
        draw.rectangle((x, 0, x + 4, 1023), fill=(176 + k, 92 + k, 64 + k))
        draw.rectangle((x + 5, 0, x + 7, 1023), fill=(110, 54, 40))
    for y in range(0, 1024, 14):
        draw.line((0, y, 1023, y), fill=(128, 64, 46))
    save(image, "白宮瓦.png")


def fort_textures():
    own = np.random.default_rng(1886)
    tan = lambda w, h: Image.fromarray(np.clip(np.full((h, w, 3), (176, 158, 128.)) + own.normal(0, 7, (h, w, 1)) + np.linspace(8, -16, h)[:, None, None]
                                               + np.repeat(own.normal(0, 7, (1, w // 8, 1)), 8, 1)[:, :w], 0, 255).astype("uint8"))
    image = tan(512, 256)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 511, 8), fill=(150, 136, 112))
    for y in (84, 168):                                                                      # 逐層夯築的水平縫
        draw.line((0, y, 511, y), fill=(146, 128, 100), width=2)
    save(image, "礮臺牆.png")
    image = tan(256, 192)                                                                    # 兵房:一間一個拱門,磚砌拱圈
    draw = ImageDraw.Draw(image)
    arch(draw, 92, 164, 62, 192, DARK, (150, 84, 62), 9)
    save(image, "礮臺兵房.png")
    image = tan(496, 432).convert("RGBA")                                                    # 臺門:扁額由右往左讀「北門鎖鑰」
    draw = ImageDraw.Draw(image)
    arch(draw, 88, 408, 118, 432, (0, 0, 0, 0), (142, 124, 98, 255), 12)
    draw.rectangle((150, 24, 346, 92), fill=(120, 158, 160), outline=(84, 96, 96), width=5)
    path = "C:/Windows/Fonts/kaiu.ttf"
    if os.path.exists(path):
        from PIL import ImageFont
        draw.text((248, 58), "鑰鎖門北", font=ImageFont.truetype(path, 44), fill=(166, 44, 36), anchor="mm")
    image.save("textures/" + P + "礮臺臺門.png")


# --- 物件 ---
def box(x, y, z, w, d, h, texture, ry=0., uv=ONE):
    out.append("building %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f %s%s" % (x, y, z, ry, w, d, h, texture if "/" in texture else P + texture, uv))


def tiled(w, h, size=3.0):
    return " 0 0 0 2 %.2f %.2f" % (4 * w / size, 3 * h / (size * .75))


def gable(x, y, z, wide, deep, rise, texture, ry=0., eave=.5, side=.25):
    """屋脊沿自身 x(ry 是自身 x 轴的 building 角度)"""
    out.append("gableroof %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f 0 %.2f %.2f %s" % (x, y, z, ry + 90, deep, wide, rise, eave, side, P + texture))


def turned(x, z, ry, a, b):
    r = math.radians(ry)
    return x + a * math.cos(r) + b * math.sin(r), z - a * math.sin(r) + b * math.cos(r)


def write(name, notes):
    order = lambda l: (l.split()[0], next(w for w in l.split() if w.endswith((".png", ".jpg"))))
    with open(name + ".txt", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(["#%s(獨立子場景),由 tools/scene_gen/ts_old.py 產生" % name] + ["#" + n for n in notes] + sorted(out, key=order)) + "\n")
    print(name, len(out))
    out.clear()


def temple():
    """原點在廟的中心;正殿軸線 13.3 公尺寬,左右是護龍"""
    box(0, -3, 0, 32, 42, 3.12, "石.png", uv=tiled(32, 3.1, 5))
    box(0, -3, 27, 30, 12.5, 3.04, "石.png", uv=tiled(30, 3, 5))                   # 廟埕
    ridge = lambda y, z, wide, high: [box(0, y, z + q, wide, .02, high, "燕尾脊.png") for q in (-.14, .14)]
    # 三川殿:前簷下是步口廊,四根石柱
    box(0, 0, 15.4, 13.3, 5.6, 4.5, "磚.png", uv=tiled(13.3, 4.5))
    box(0, .1, 18.24, 12.9, .08, 4.4, "廟正面.png")
    for s in (-1, 1):
        box(s * 6.5, 0, 19.4, .35, 2.6, 4.5, "石.png", uv=tiled(2.6, 4.5))
        for x in (2.6, 6.1):
            out.append("cylinder %.2f 0.1 20.3 0 0 0 0.24 4.2 %s石.png 0 0 0 0 1 2" % (s * x, P))
        gable(s * 4.75, 4.5, 16.8, 3.9, 8.6, 1.9, "廟瓦.png", eave=.5, side=.3)
        box(s * 1.75, .1, 20.9, .7, .9, .7, "石.png")                             # 石獅,用石塊與圓球示意
        for y, r in ((1.05, .34), (1.5, .26)):
            out.append("sphere %.2f %.2f 20.95 0 0 0 %.2f %s石.png" % (s * 1.75, y, r, P))
    box(0, 4.3, 20.3, 12.9, .3, .5, "沿線/福正宮_中樑.png")
    gable(0, 5.1, 16.8, 5.6, 8.6, 2.1, "廟瓦.png", eave=.5, side=.3)               # 中段屋頂抬高
    box(0, 4.4, 16.8, 5.5, 8.2, .8, "沿線/福正宮_側樑.png")
    ridge(6.95, 16.8, 7.4, 1.35)
    for s in (-1, 1):
        for q in (-.14, .14):
            box(s * 4.9, 6.15, 16.8 + q, 5.2, .02, .95, "燕尾脊.png")
    box(0, 3.3, 20.52, 2.5, .1, .85, "匾.png")
    # 正殿與後殿
    for z, deep, high, rise in ((-2, 11, 5.6, 2.7), (-17, 7, 4.4, 1.9)):
        box(0, 0, z, 13.3, deep, high, "磚.png", uv=tiled(13.3, high))
        gable(0, high, z, 13.3, deep, rise, "廟瓦.png", eave=.8, side=.3)
        ridge(high + rise - .2, z, 15., 1.5)
    # 兩廊與護龍
    for s in (-1, 1):
        box(s * 5.3, 0, 8.1, 2.6, 9, 3.2, "磚.png", uv=tiled(9, 3.2))
        gable(s * 5.3, 3.2, 8.1, 9, 2.6, .7, "廟瓦.png", 90, .2, 0)
        box(s * 11.6, 0, -1.2, 7.2, 38, 3.1, "磚.png", uv=tiled(38, 3.1))
        gable(s * 11.6, 3.1, -1.2, 38, 7.2, 1.7, "廟瓦.png", 90, .4, .2)
        box(s * 11.6, 0, 17.84, 1.3, .06, 2.3, "沿線/暗紅鋼.png")
    out.append("cylinder 0 0.04 25.5 0 0 0 0.55 0.90 %s石.png 0 0 0 0 1 1" % P)
    write("淡水福佑宮", ["廟寬、進深與方位依 OSM;前後殿的分配、高度、彩繪與護龍外觀是示意"])


def lapraik():
    """原點在兩棟之間;前棟第一檢查場臨街,後棟是輸入品倉庫"""
    box(0, -4, 0, 37, 39, 3.95, "石.png", uv=tiled(37, 4, 5))
    x, z = 1.6, 9.2
    box(x, 0, z, 18.1, 13.3, 4.8, "石.png", uv=tiled(16, 4.8))
    box(x, 0, z + 6.7, 18.1, .08, 4.8, "洋行正面.png")
    gable(x, 4.8, z, 18.1, 13.3, 3.4, "紅瓦石牆.png", eave=.5, side=.1)
    for s in (-1, 1):                                                             # 石砌山牆的壓頂
        box(x + s * 8.95, 4.7, z + 6.7, .5, .7, .5, "石.png")
    box(x, 8.1, z, 18.2, .5, .22, "磚.png")
    x, z = -.4, -7.4
    box(x, 0, z, 32., 16., 5., "磚.png", uv=tiled(24, 5))
    box(x, 0, z + 8.04, 32., .08, 5., "洋行後棟.png")
    gable(x, 5., z, 32., 16., 3.8, "紅瓦磚牆.png", eave=.5, side=.3)
    write("得忌利士洋行", ["輪廓依 OSM;前棟面寬五開間、磚拱與石砌山牆,後棟南牆九個磚拱;高度與門窗是示意"])


def wharf():
    """原點在碼頭中段的陸地上,自身 x 沿岸線、+z 朝陸地;岸壁前緣在 z = -14.5"""
    box(0, -4.6, -.8, 176, 27.4, 4.6, "石.png", uv=" 0 0 0 2 %.1f 3" % (4 * 24))      # 觀音石岸壁與鋪面
    box(0, -.02, -14.2, 176.2, .9, .24, "沿線/混凝土長面.jpg", uv=" 0 0 0 2 80 1")
    for k in range(15):                                                           # 十五根繫船石
        box(-77 + 11 * k, 0, -12.6, .34, .34, 1.0, "石.png")
    for (x, z), length, deep in WAREHOUSES:
        ry = -7.8
        box(x, 0, z, length, deep, 4.4, "磚.png", ry, tiled(deep, 4.4))
        for s in (-1, 1):
            p = turned(x, z, ry, 0, s * (deep / 2 + .04))
            box(p[0], 0, p[1], length, .08, 4.4, "倉庫長牆.png", ry, " 0 0 0 2 %g 3" % (4 if length > 40 else 8 / 3))
        gable(x, 4.4, z, length, deep, 2.6, "紅瓦磚牆.png", ry, .6, .3)
    x, z = HOUSE
    box(x, 0, z, 7.5, 12.4, 7., "洋樓.png", 8)
    out.append("flexroof %.2f 7.00 %.2f 0 8 0 8.7 13.6 0.6 5.4 2.2 0 0 沿線/紅瓦屋頂.png" % (x, z))
    write("淡水海關碼頭", ["岸線依 1904 年臺灣堡圖,倉庫與洋樓輪廓依 OSM;倉庫確切建造年代與各棟外觀沒有查到,是示意", "洋樓原址會擋到輕軌,往河邊挪了約 5 公尺"])


def white_house():
    """原點在建物中央,+z 朝淡水河;正面 29.1 公尺,三面迴廊,背面西側有附屬房間"""
    x, z, wide, deep, floor, high = 2.75, 1.7, 29.1, 11.8, 1.0, 4.2
    box(x, -1.5, z, wide, deep, floor + 1.5, "白宮台基.png")
    for gap in (0, .38):                                                                       # 內外兩層,看得出牆厚
        box(x, floor, z + deep / 2 - .02 - gap, wide - 2 * gap, .02, high, "白宮正面.png")
        for s in (-1, 1):
            box(x + s * (wide / 2 - .02 - gap), floor, z, .02, deep - 2 * gap, high, "白宮側面.png")
    box(x, floor, z - 1.3, wide - 5.2, deep - 2.6, high, "白宮內牆.png")
    box(x, floor + high, z, wide + .5, deep + .5, .16, "灰泥.png")
    out.append("flexroof %.2f %.2f %.2f 0 0 0 %.2f %.2f %.2f 0 3.3 0 0 %s白宮瓦.png" % (x, floor + high + .16, z, wide + 1.5, deep + 1.5, wide - deep, P))
    box(x, floor + high + 3.36, z, wide - deep + .3, .34, .24, "灰泥.png")
    box(-4.45, -1.5, -7.4, 14.6, 7, 1.5 + floor, "白宮台基.png")
    box(-4.45, floor, -7.4, 14.6, 7, high - .4, "白宮後牆.png")
    out.append("flexroof -4.45 %.2f -6.4 0 0 0 15.8 10 9 0 2.6 0 0 %s白宮瓦.png" % (floor + high - .4, P))
    for a in (-4., 9.5):                                                                       # 煙囪
        box(a, floor + high + .8, z - 1.6, 1.1, .8, 3.6, "灰泥.png")
        box(a, floor + high + 4.4, z - 1.6, 1.3, 1., .2, "石.png")
    for k in range(4):                                                                         # 正面台階
        box(x, -.6, z + deep / 2 + 1.35 - .35 * k, 3., .7, .8 + .2 * k, "石.png")
    for a, b, h in ((-10.5, 12.5, 4.2), (21.5, 3., 6.5), (-17, -4, 8.), (12, -11, 7.5)):        # 樹的位置是示意;左前是雞蛋花
        out.append("tree %.2f -0.40 %.2f %.1f 沿線/樹_闊葉.png" % (a, b, h))
    write("小白宮", ["輪廓依 OSM;拱數、三面迴廊、煙囪、抬高的地基依淡水古蹟博物館摺頁;高度、煙囪位置、門窗顏色與樹是示意"])


def mackay_house():
    """原點在建物中央,+z 朝淡水河;20 公尺見方,三面迴廊,後方是廚房與讀書樓"""
    wide, floor, high = 20., 1.25, 4.4
    box(0, -1.5, 0, wide + .3, wide + .3, floor + 1.5, "白宮台基.png")
    for gap in (0, .4):                                                                        # 內外兩層,看得出牆厚
        box(0, floor, wide / 2 - .02 - gap, wide - 2 * gap, .02, high, "故居正面.png")
        for s in (-1, 1):
            box(s * (wide / 2 - .02 - gap), floor, 0, .02, wide - 2 * gap, high, "故居側面.png")
    box(0, floor, -1.4, wide - 5.6, wide - 2.8, high, "故居內牆側面.png")
    box(0, floor, 7.02, wide - 5.6, .04, high, "故居內牆正面.png")
    box(0, floor + high, 0, wide + .5, wide + .5, .22, "灰泥.png")
    y = floor + high + .22                                                                     # 迴廊屋頂低一階,室內屋頂高一階
    out.append("flexroof 0 %.2f 0 0 0 0 21.4 21.4 15.4 15.4 0.95 0 0 %s白宮瓦.png" % (y, P))
    box(0, y + .8, 0, 14.6, 14.6, .5, "灰泥.png")
    out.append("flexroof 0 %.2f 0 0 0 0 15.6 15.6 2.4 0.2 2.5 0 0 %s白宮瓦.png" % (y + 1.3, P))
    for s in (-1, 1):                                                                          # 前後老虎窗、煙囪
        box(0, y + 1.6, s * 5.4, 1.5, 1.6, .7, "灰泥.png")
        gable(0, y + 2.3, s * 5.4, 1.8, 1.9, .55, "白宮瓦.png", 90, .1, .1)
        box(s * 5.2, y + 1.2, -1.5, 1., .8, 2.7, "灰泥.png")
        box(s * 5.2, y + 3.9, -1.5, 1.2, 1., .18, "石.png")
    for k in range(9):                                                                         # 九階石階,越下面越寬
        h = floor * (9 - k) / 9
        box(0, -.6, wide / 2 + .3 + .34 * k, 4.4 + .55 * k, .36, h + .6, "石.png")
    box(-9, -1.5, -14.6, 6.6, 6.2, 2.1, "白宮台基.png")                                         # 讀書樓(兩層)與一層的廚房
    for k in (0, 3.3):
        box(-9, .6 + k, -14.6, 6.4, 6., 3.3, "讀書樓牆.png")
    out.append("flexroof -9 7.2 -14.6 0 0 0 7.4 7 1.6 0.2 1.8 0 0 %s白宮瓦.png" % P)
    box(-1, -1.5, -15.4, 9.4, 4.6, 2.1, "白宮台基.png")
    box(-1, .6, -15.4, 9.2, 4.4, 3., "讀書樓牆.png")
    gable(-1, 3.6, -15.4, 9.2, 4.4, 1.3, "白宮瓦.png")
    for a, b, h in ((-15.5, 7, 6.5), (15.5, 3, 7.), (14.5, -12, 7.5), (-17, -9, 7.)):            # 樹是示意,避開面河的一側
        out.append("tree %.2f -0.40 %.2f %.1f 沿線/樹_闊葉.png" % (a, b, h))
    write("馬偕故居", ["輪廓量自正射影像;正面拱數、石階、老虎窗與煙囪依近年照片;側面拱數、高度、讀書樓與廚房的外觀、樹是推估或示意"])


def clinic():
    """滬尾偕醫館;原點在建物中央,+z 是門面。前棟是閩南式平房,屋脊平行門面,後棟是推估"""
    box(0, -1.5, 0, 14.1, 13.8, 1.9, "石.png", uv=tiled(14.1, 1.9))
    box(0, .4, 2.7, 13.7, 8., 3.8, "偕醫館牆.png")
    box(0, .4, 6.72, 13.7, .04, 3.8, "偕醫館正面.png")
    gable(0, 4.2, 2.7, 13.7, 8., 2.1, "廟瓦.png", eave=.6, side=.25)
    box(0, 6.2, 2.7, 13.9, .34, .26, "灰泥.png")
    box(0, .4, -4.1, 13.7, 5.2, 3., "偕醫館牆.png")
    gable(0, 3.4, -4.1, 13.7, 5.2, 1.3, "廟瓦.png", eave=.3, side=.2)
    for k in range(3):
        box(0, -.5, 7.05 + .32 * k, 3.2 + .5 * k, .34, .9 - .13 * k, "石.png")
    for a, b, h in ((-14, 17, 6.5), (14, 17, 6.), (-14.5, 31, 6.), (14.5, 31, 6.5)):          # 廣場兩側的樹是示意
        out.append("tree %.2f %.2f %.2f %.1f 沿線/樹_闊葉.png" % (a, -.6 - max(b - 18, 0) * .11, b, h))
    write("滬尾偕醫館", ["輪廓依 OSM;門面依近年照片;朝向、高度與後棟是推估"])


def oxford():
    """牛津學堂(理學堂大書院);原點同 OSM 輪廓的節點中心,+z 朝南是正面。東西 23、南北 37 公尺"""
    x, floor, high = .95, .5, 3.7
    roof = lambda a, z, wide, deep, y, rise, ry: out.append("gableroof %.2f %.2f %.2f 0 %.2f 0 %.2f %.2f %.2f 0 0.30 0.15 沿線/街屋1904_瓦頂_磚_1.png" % (a, y, z, ry + 90, deep, wide, rise))
    box(x, -1.5, 13, 23.8, 19.6, 1.5 + floor, "石.png", uv=tiled(23.8, 2))
    box(x, -1.5, -5.6, 25.2, 18.8, 1.5 + floor, "石.png", uv=tiled(25.2, 2))
    for s in (-1, 1):                                                                          # 左右護龍,山牆朝正面
        a = x + s * 8.5
        box(a, floor, 13, 6.3, 19, high, "學堂側牆.png")
        for z in (22.52, 3.48):
            box(a, floor, z, 6.3, .04, high, "學堂山牆.png")
        roof(a, 13, 19, 6.3, floor + high, 1.9, 90)
        box(a, floor, -.6, .4, 8., 2.6, "磚.png", uv=tiled(8, 2.6))                            # 連到後堂的圍牆
        for k in range(2):
            box(a, -.6, 22.75 + .34 * k, 2. + .4 * k, .36, 1.05 - .22 * k, "石.png")
    box(x, floor, 16.4, 10.8, 6.6, high, "磚.png", uv=tiled(10.8, high))                       # 前廳,退縮成凹壽門廊
    box(x, floor, 19.72, 10.8, .04, high, "學堂前廳.png")
    roof(x, 16.6, 10.8, 7., floor + high, 1.8, 0)
    for a in (-5.1, -1.75, 1.75, 5.1):
        box(x + a, floor, 22.1, .55, .55, high, "磚.png", uv=tiled(.55, high))
    box(x, floor + high - .1, 21.0, 10.8, 2.6, .12, "灰泥.png")
    box(x, floor + high, 22.2, 10.9, .3, 1.1, "學堂女兒牆.png")
    for k in range(2):
        box(x, -.6, 22.75 + .34 * k, 4. + .4 * k, .36, 1.05 - .22 * k, "石.png")
    box(x + .3, floor, -9.65, 24.7, 10.3, 4.1, "學堂側牆.png")                                 # 後堂
    for s in (-1, 1):
        box(x + .3 + s * 12.37, floor, -9.65, .04, 10.3, 4.1, "學堂山牆.png")
    roof(x + .3, -9.65, 24.7, 10.3, floor + 4.1, 2.9, 0)
    for a, z, y in ((x - 8.5, 22.3, 6.0), (x + 8.5, 22.3, 6.0), (x - 8.5, 3.7, 6.0), (x + 8.5, 3.7, 6.0), (x - 5.2, 16.6, 5.9), (x + 5.2, 16.6, 5.9),
                    (x + .3 - 12.2, -9.65, 7.4), (x + .3 + 12.2, -9.65, 7.4)):                 # 八座小尖塔
        box(a, y, z, .5, .5, .45, "磚.png", uv=tiled(.5, .45))
        box(a, y + .45, z, .3, .3, .4, "灰泥.png")
        out.append("flexroof %.2f %.2f %.2f 0 0 0 0.42 0.42 0.04 0.04 0.75 0 0 %s灰泥.png" % (a, y + .85, z, P))
    for a, b, h in ((-17, 16, 7.5), (18.5, 12, 7.), (-18, -8, 8.), (19.5, -14, 7.5)):            # 樹是示意
        out.append("tree %.2f -0.40 %.2f %.1f 沿線/樹_闊葉.png" % (a, b, h))
    write("牛津學堂", ["輪廓依 OSM(標記 1882 年);格局依數位典藏的文字,門面依近年照片;進深分配、高度、尖塔位置與樹是推估或示意"])


def shrine(z, wide, deep, high, rise):
    """分三段的廟門面(三川殿):z 是中心,+z 是正面"""
    front = z + deep / 2
    box(0, 0, z - .9, wide, deep - 1.8, high, "磚.png", uv=tiled(wide, high))
    box(0, .1, front - 1.76, wide - .4, .08, high - .1, "廟正面.png")
    side = wide * .29
    for s in (-1, 1):
        box(s * (wide / 2 - .15), 0, front - .9, .3, 1.8, high, "石.png", uv=tiled(1.8, high))
        for x in (wide * .19, wide * .44):
            out.append("cylinder %.2f 0.1 %.2f 0 0 0 0.2 %.2f %s石.png 0 0 0 0 1 2" % (s * x, front - .3, high - .3, P))
        gable(s * (wide + side * 1.45) / 4, high, z, side, deep, rise, "廟瓦.png", eave=.5, side=.25)
        ridge(high + rise - .7, z, side * 1.4, .8, s * (wide + side * 1.45) / 4)
    gable(0, high + .5, z, wide * .43, deep, rise + .1, "廟瓦.png", eave=.5, side=.3)
    box(0, high - .1, z, wide * .42, deep - .4, .7, "沿線/福正宮_側樑.png")
    ridge(high + rise + .35, z, wide * .56, 1.1)


def ridge(y, z, wide, high, x=0.):
    for q in (-.14, .14):
        box(x, y, z + q, wide, .02, high, "燕尾脊.png")


def yinshan():
    """鄞山寺;原點在 OSM 輪廓中央,+z 朝西是正面。兩殿兩廊,左右各兩列護室"""
    box(0, -2.5, 0, 27, 26, 2.6, "石.png", uv=tiled(27, 2.6, 5))
    box(0, -2.5, 17.5, 27, 10, 2.62, "石.png", uv=tiled(27, 2.5, 5))                           # 廟埕
    out.append("cylinder 0 -2.5 22.4 0 0 0 11.2 2.56 %s石.png 0 0 0 0 20 1" % P)                 # 半月池,靠廟的一半在廟埕下
    out.append("cylinder 0 -2.4 22.4 0 0 0 10.6 2.50 沿線/河口水面.png 0 0 0 0 4 1")
    shrine(8., 10.6, 7., 4., 1.8)
    box(0, 0, -5.4, 10.6, 8.4, 5., "磚.png", uv=tiled(10.6, 5))
    gable(0, 5., -5.4, 10.6, 8.4, 2.4, "廟瓦.png", eave=.7, side=.3)
    ridge(7.2, -5.4, 12.2, 1.4)
    box(0, 0, -11.2, 10.6, 3.2, 3., "磚.png", uv=tiled(10.6, 3))
    gable(0, 3., -11.2, 10.6, 3.2, .8, "廟瓦.png", eave=.2, side=.2)
    for s in (-1, 1):
        box(s * 4.2, 0, 1.7, 2.2, 6, 3., "磚.png", uv=tiled(6, 3))
        gable(s * 4.2, 3., 1.7, 6, 2.2, .6, "廟瓦.png", 90, .2, 0)
        for x, length, z in ((7.4, 22, 0), (11.3, 25, 0)):                                     # 內外兩列護室
            box(s * x, 0, z, 3.7, length, 2.8, "灰泥.png")
            gable(s * x, 2.8, z, length, 3.7, 1.1, "廟瓦.png", 90, .25, .2)
            box(s * x, 0, z + length / 2 + .04, 1.1, .06, 2.1, "沿線/暗紅鋼.png")
            for k in range(6):                                                                 # 側面的門
                box(s * (x + 1.86), 0, z - length / 2 + length * (k + .5) / 6, .06, 1., 2.05, "沿線/舊站房木牆.png")
    for a, b, h in ((-16, -8, 8.), (17, -4, 7.5), (15.5, -15, 7.), (-15, 17, 6.)):              # 樹是示意
        out.append("tree %.2f -0.30 %.2f %.1f 沿線/樹_闊葉.png" % (a, b, h))
    write("鄞山寺", ["輪廓依 OSM;兩殿兩廊與左右各兩列護室依國土測繪中心正射影像;高度、門面、半月池的大小與樹是推估或示意"])


def longshan():
    """淡水龍山寺;原點在建物中央,+z 朝東是正面。街屋之間的長條基地,三川殿、天井、正殿、後殿"""
    box(0, -2.5, 0, 13.4, 37, 2.6, "石.png", uv=tiled(37, 2.6, 5))
    shrine(13., 12.4, 9., 3.9, 1.8)
    for z, deep, high, rise in ((-7.2, 8.6, 5.2, 2.5), (-14.9, 6.8, 4.6, 1.7)):
        box(0, 0, z, 12.4, deep, high, "磚.png", uv=tiled(12.4, high))
        gable(0, high, z, 12.4, deep, rise, "廟瓦.png", eave=.4, side=.3)
        ridge(high + rise - .2, z, 14., 1.3)
    for s in (-1, 1):
        box(s * 5., 0, 2.8, 2.4, 11.6, 3., "磚.png", uv=tiled(11.6, 3))
        gable(s * 5., 3., 2.8, 11.6, 2.4, .6, "廟瓦.png", 90, .2, 0)
    write("淡水龍山寺", ["位置依 OSM,配置依國土測繪中心正射影像;朝向由屋頂分段判讀,高度與門面是推估"])


def fort():
    """滬尾礮臺;原點在 OSM 輪廓中央,+z 朝南是營門。胸牆、覆土的兵房、中央廣場,四個礮座在西、北側"""
    wide, deep, high, thick = 100., 82., 5., 6.
    box(0, -3, 0, wide, deep, 3.05, "沿線/草地.png", uv=" 0 0 0 2 26 20")
    wall = lambda x, z, w, d, h=high, low=-3.: box(x, low, z, w, d, h - low, "礮臺牆.png", uv=" 0 0 0 2 %.1f 3" % (max(w, d) / 6))
    for s in (-1, 1):
        wall(s * (wide / 4 + 2.25), deep / 2 - thick / 2, wide / 2 - 4.5, thick)               # 南面留 9 公尺給臺門
        wall(s * (wide / 2 - thick / 2), 0, thick, deep - 2 * thick)
        box(s * 25.75, 0, 24, 42.5, 22, 3.8, "礮臺兵房.png", uv=" 0 0 0 2 36 3")                 # 覆土的兵房圍著廣場
        box(s * 36, 0, -11.5, 22, 49, 3.8, "礮臺兵房.png", uv=" 0 0 0 2 40 3")
        box(s * 25.75, 3.8, 24, 42.5, 22, .5, "沿線/草地.png", uv=" 0 0 0 2 11 4")
        box(s * 36, 3.8, -11.5, 22, 49, .5, "沿線/草地.png", uv=" 0 0 0 2 6 9")
        box(s * 3.75, -3, deep / 2 - 2.6, 1.5, 8.4, 9.4, "礮臺牆.png")                          # 臺門的門柱與門楣,中間穿透
        for z in (deep / 2 + 1.62, deep / 2 - 6.82):
            box(0, 0, z, 6.2, .04, 5.4, "礮臺臺門.png")
    wall(0, -deep / 2 + thick / 2, wide, thick)
    box(0, 0, -27, 50, 18, 3.8, "礮臺兵房.png", uv=" 0 0 0 2 44 3")
    box(0, 3.8, -27, 50, 18, .5, "沿線/草地.png", uv=" 0 0 0 2 13 4")
    box(0, 5.4, deep / 2 - 2.6, 9.4, 8.8, 1., "礮臺牆.png", uv=" 0 0 0 2 1.5 .6")
    box(0, -3, deep / 2 + 4, 6, 14, 3.1, ROAD, uv=" 0 0 0 2 4 5")
    for x, z in ((-39, -30), (3, -31), (38, -30), (-39, -4)):                                  # 礮座:圓形胸牆圍著礮盤
        out.append("cylinder %.2f 3.00 %.2f 0 0 0 7.5 2.10 %s礮臺牆.png 0 0 0 0 6 1" % (x, z, P))
        out.append("cylinder %.2f 3.00 %.2f 0 0 0 5.8 2.14 %s灰泥.png 0 0 0 0 4 1" % (x, z, P))
        out.append("cylinder %.2f 3.00 %.2f 0 0 0 2.4 2.30 %s石.png 0 0 0 0 3 1" % (x, z, P))
    write("滬尾礮臺", ["輪廓依 OSM;回字形配置、臺門與四個礮座依淡水古蹟博物館摺頁;高度、各部分尺寸是推估,外圍的壕溝與土坡護牆沒有做",
                     "礮座上不放大礮:1904 年是否還在沒有查到"])


def local(p, origin, turn):
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    a, b = p[0] - origin[0], p[1] - origin[1]
    return a * c + b * n, -a * n + b * c


WHARF = (8655., 12005.), 11.5
WAREHOUSES = [(local((8643.05, 12017.5), *WHARF), 32., 10.8), (local((8596.7, 12001.7), *WHARF), 47.6, 10.2)]
HOUSE = local((8663.6, 12034.5), *WHARF)
if __name__ == "__main__":
    textures()
    fort_textures()
    temple()
    lapraik()
    wharf()
    white_house()
    mackay_house()
    clinic()
    oxford()
    yinshan()
    longshan()
    fort()
    print("倉庫與洋樓的自身座標", WAREHOUSES, HOUSE)
