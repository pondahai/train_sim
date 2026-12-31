"""1904 年淡水的四處歷史建築:產生獨立子場景 淡水福佑宮.txt、得忌利士洋行.txt、淡水海關碼頭.txt、小白宮.txt 與貼圖 textures/沿線/淡水古蹟_*.png。

自身座標 +z 是正面(海關碼頭的 +z 朝陸地),原點在地面;匯入位置與角度在 ts.py 的 MODELS。
平面輪廓取自 OSM(© OpenStreetMap contributors,ODbL)。洋行前棟的五開間磚拱、石砌山牆與後棟的九個磚拱依維基百科的文字說明;
小白宮的拱數(正面 11、東西各 4)、三面迴廊、煙囪與抬高的地基依淡水古蹟博物館摺頁;
高度、門窗、彩繪、廟的進深分配、碼頭倉庫與洋樓的外觀都是示意。
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
P = "沿線/淡水古蹟_"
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


def local(p, origin, turn):
    c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    a, b = p[0] - origin[0], p[1] - origin[1]
    return a * c + b * n, -a * n + b * c


WHARF = (8655., 12005.), 11.5
WAREHOUSES = [(local((8643.05, 12017.5), *WHARF), 32., 10.8), (local((8596.7, 12001.7), *WHARF), 47.6, 10.2)]
HOUSE = local((8663.6, 12034.5), *WHARF)
if __name__ == "__main__":
    textures()
    temple()
    lapraik()
    wharf()
    white_house()
    print("倉庫與洋樓的自身座標", WAREHOUSES, HOUSE)
