# -*- coding: utf-8 -*-
"""產生淡水信義線沿線用的貼圖(樓層立面、地面、車站看板)。

    python tools/make_line_textures.py

立面貼圖的一張 = 一層樓 × 兩個開間,上下左右都可無縫重複,所以同一張貼圖可用在任何樓層數的建築:
    building x y z 0 ry 0 寬 深 樓高*N 沿線/公寓_米白.png 0 0 0 2 <4*每面重複數> <3*N>
vscale 填「樓層數 × 3」時,每層樓剛好一排窗。
"""
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTURES = os.path.join(ROOT, "textures")
LINE_DIR = os.path.join(TEXTURES, "沿線")
FONT_BOLD = "C:/Windows/Fonts/msjhbd.ttc"
FONT_LATIN = "C:/Windows/Fonts/arialbd.ttf"


def shade(color, amount):
    return tuple(max(0, min(255, c + amount)) for c in color)


def noise(image, strength, rng):
    """加上明暗雜訊,避免大面積看起來像色塊。"""
    grain = Image.effect_noise(image.size, strength).convert("L")
    dark = Image.eval(grain, lambda v: max(0, min(255, 128 + (v - 128))))
    return Image.blend(image, Image.merge("RGB", [dark] * 3), 0.10)


# --- 立面 ---
def tiled_wall(size, color, step, rng):
    image = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(image)
    if step:
        for y in range(0, size[1], step):
            for x in range(0, size[0], step * 2):
                draw.rectangle([x, y, x + step * 2 - 2, y + step - 2], fill=shade(color, rng.randint(-7, 7)))
    return image


def window(draw, box, frame, glass, panes, rng):
    x0, y0, x1, y1 = box
    draw.rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], fill=frame)
    draw.rectangle(box, fill=glass)
    # 上半反射天空、偶爾有窗簾
    draw.rectangle([x0, y0, x1, y0 + (y1 - y0) // 3], fill=shade(glass, 28))
    width = (x1 - x0) / panes
    for i in range(panes):
        if rng.random() < 0.4:
            draw.rectangle([x0 + i * width + 3, y0 + 2, x0 + (i + .8) * width, y1 - 2], fill=shade(glass, rng.choice((45, 60, -15))))
    for i in range(1, panes):
        draw.line([(x0 + i * width, y0), (x0 + i * width, y1)], fill=frame, width=4)


def apartment(name, wall, step, seed, grille=True):
    """老公寓:每開間一扇窗,鐵窗與冷氣。"""
    rng = random.Random(seed)
    image = noise(tiled_wall((512, 256), wall, step, rng), 40, rng)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, 512, 12], fill=shade(wall, -28))      # 樓板線
    for bay in range(2):
        x = bay * 256
        window(draw, (x + 34, 62, x + 190, 178), (205, 207, 205), (62, 78, 88), 3, rng)
        if grille and bay == 0:
            for gx in range(x + 28, x + 200, 13):
                draw.line([(gx, 54), (gx, 192)], fill=(188, 190, 188), width=2)
            for gy in (54, 100, 146, 192):
                draw.line([(x + 28, gy), (x + 196, gy)], fill=(188, 190, 188), width=3)
            draw.rectangle([x + 24, 188, x + 200, 200], fill=(120, 122, 120))
        draw.rectangle([x + 204, 120, x + 244, 156], fill=(214, 214, 208))   # 冷氣
        draw.ellipse([x + 212, 124, x + 238, 152], fill=(120, 124, 124))
        draw.line([(x + 224, 156), (x + 224, 256)], fill=shade(wall, -45), width=3)
    image.save(os.path.join(LINE_DIR, name))


def balcony(name, wall, rail, seed):
    """有陽台的集合住宅。"""
    rng = random.Random(seed)
    image = noise(tiled_wall((512, 256), wall, 16, rng), 40, rng)
    draw = ImageDraw.Draw(image)
    draw.rectangle([20, 24, 300, 256], fill=shade(wall, -85))
    window(draw, (44, 56, 276, 236), (190, 192, 192), (58, 74, 84), 4, rng)
    draw.rectangle([10, 160, 310, 250], fill=rail)
    draw.rectangle([10, 154, 310, 164], fill=shade(rail, 30))
    draw.rectangle([10, 244, 310, 256], fill=shade(rail, -40))
    window(draw, (352, 62, 470, 176), (205, 207, 205), (62, 78, 88), 2, rng)
    draw.rectangle([0, 0, 512, 8], fill=shade(wall, -20))
    image.save(os.path.join(LINE_DIR, name))


def curtain_wall(name, frame, glass, seed):
    """辦公大樓:橫向長窗。"""
    rng = random.Random(seed)
    image = noise(Image.new("RGB", (512, 256), frame), 30, rng)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 70, 512, 214], fill=glass)
    for x in range(0, 512, 64):
        draw.rectangle([x, 70, x + 62, 214], fill=shade(glass, rng.randint(-14, 22)))
        draw.line([(x, 70), (x, 214)], fill=shade(frame, -50), width=4)
    draw.rectangle([0, 66, 512, 72], fill=shade(frame, -40))
    draw.rectangle([0, 212, 512, 220], fill=shade(frame, 24))
    image.save(os.path.join(LINE_DIR, name))


def sheet_metal(name, color, seed):
    """鐵皮廠房、市場。"""
    rng = random.Random(seed)
    image = Image.new("RGB", (512, 256), color)
    draw = ImageDraw.Draw(image)
    for x in range(0, 512, 16):
        draw.rectangle([x, 0, x + 5, 256], fill=shade(color, -22))
        draw.rectangle([x + 6, 0, x + 8, 256], fill=shade(color, 18))
    for x in (60, 316):
        window(draw, (x, 60, x + 130, 120), (170, 172, 172), (70, 84, 92), 3, rng)
    noise(image, 40, rng).save(os.path.join(LINE_DIR, name))


def shopfront(name, seed):
    """騎樓店面(地面層):柱子、深色騎樓、招牌、鐵捲門。"""
    rng = random.Random(seed)
    image = Image.new("RGB", (1024, 256), (52, 50, 48))
    draw = ImageDraw.Draw(image)
    signs = [(196, 40, 36), (24, 108, 72), (240, 190, 40), (28, 80, 160), (236, 236, 230), (214, 104, 30)]
    rng.shuffle(signs)
    for bay in range(4):
        x = bay * 256
        if rng.random() < 0.45:      # 鐵捲門
            draw.rectangle([x + 40, 86, x + 216, 256], fill=(150, 154, 156))
            for y in range(90, 256, 8):
                draw.line([(x + 40, y), (x + 216, y)], fill=(122, 126, 128), width=2)
        else:                        # 營業中的店面
            draw.rectangle([x + 40, 86, x + 216, 256], fill=(206, 190, 150))
            for y in (130, 170, 210):
                for gx in range(x + 46, x + 210, 18):
                    draw.rectangle([gx, y, gx + 14, y + 26], fill=rng.choice(signs))
            draw.rectangle([x + 116, 90, x + 142, 256], fill=(96, 110, 116))
        draw.rectangle([x + 24, 20, x + 232, 76], fill=signs[bay % len(signs)])
        ink = (250, 250, 250) if sum(signs[bay % len(signs)]) < 480 else (60, 40, 40)
        for i in range(4):           # 招牌字以筆畫色塊示意
            draw.rectangle([x + 46 + i * 44, 34, x + 74 + i * 44, 62], outline=ink, width=5)
            draw.line([(x + 46 + i * 44, 48), (x + 74 + i * 44, 48)], fill=ink, width=4)
        draw.rectangle([x, 0, x + 24, 256], fill=(176, 170, 160))
        draw.rectangle([x + 20, 0, x + 24, 256], fill=(136, 130, 122))
    draw.rectangle([0, 0, 1024, 14], fill=(150, 146, 138))
    image.save(os.path.join(LINE_DIR, name))


# --- 地面與結構 ---
def seamless_noise(size, color, spread, blur, seed):
    rng = random.Random(seed)
    small = Image.new("RGB", (size, size))
    small.putdata([shade(color, rng.randint(-spread, spread)) for _ in range(size * size)])
    # 先擴成 3x3 再模糊,邊緣才接得起來
    big = Image.new("RGB", (size * 3, size * 3))
    for i in range(9):
        big.paste(small, (i % 3 * size, i // 3 * size))
    return big.filter(ImageFilter.GaussianBlur(blur)).crop((size, size, size * 2, size * 2))


def long_concrete(name="混凝土長面.jpg", size=1024, seed=21):
    """長牆、隧道、橋面用的混凝土,一張鋪 24 公尺見方。用頻域雜訊產生,四邊天然相接、看不出重複的圖案。"""
    rng = np.random.default_rng(seed)
    fx, fy = np.meshgrid(np.fft.fftfreq(size) * size, np.fft.fftfreq(size) * size)

    def layer(radius, power, cut):
        spectrum = np.fft.fft2(rng.standard_normal((size, size))) * np.maximum(radius, 1.0) ** -power
        spectrum[radius < cut] = 0
        field = np.fft.ifft2(spectrum).real
        return field / field.std()

    stains = layer(np.hypot(fx, fy), 1.5, 3)            # 深淺不均;去掉最低頻,遠看才不會有週期
    streaks = layer(np.hypot(fx, fy * 7), 1.4, 6)       # 由上往下的淡水痕
    grain = layer(np.hypot(fx, fy), 0.3, 60)            # 細顆粒
    shade_map = 1 + 0.045 * stains + 0.03 * streaks + 0.03 * grain
    pixels = np.array([178, 173, 164]) * shade_map[..., None]
    Image.fromarray(pixels.clip(0, 255).astype(np.uint8)).save(os.path.join(LINE_DIR, name), quality=88)


def ground_textures():
    long_concrete()
    # 桌面版的水平面只剩環境光、網頁版則有陽光直射,亮度取兩邊都看得清楚的中間值
    seamless_noise(256, (178, 173, 163), 60, 2.2, 1).save(os.path.join(LINE_DIR, "市區地面.png"))
    seamless_noise(256, (124, 160, 86), 90, 1.6, 2).save(os.path.join(LINE_DIR, "綠地.png"))
    seamless_noise(256, (182, 180, 174), 36, 1.4, 3).save(os.path.join(LINE_DIR, "素面.png"))
    seamless_noise(256, (196, 192, 184), 50, 1.2, 6).save(os.path.join(LINE_DIR, "屋頂.png"))
    water = seamless_noise(256, (108, 148, 154), 120, 5, 4)
    water.save(os.path.join(LINE_DIR, "河水.png"))
    road = seamless_noise(256, (108, 111, 116), 44, 1.2, 5)
    road.save(os.path.join(LINE_DIR, "柏油.png"))
    draw = ImageDraw.Draw(road)
    for x in (10, 244):
        draw.rectangle([x, 0, x + 3, 256], fill=(255, 255, 255))
    draw.rectangle([126, 0, 130, 128], fill=(255, 226, 90))
    road.save(os.path.join(LINE_DIR, "道路.png"))


def station_textures():
    # 車站外牆:淺色磁磚+水平飾帶+長窗
    rng = random.Random(11)
    wall = noise(tiled_wall((512, 256), (206, 198, 182), 16, rng), 30, rng)
    draw = ImageDraw.Draw(wall)
    draw.rectangle([0, 92, 512, 190], fill=(74, 92, 100))
    for x in range(0, 512, 128):
        draw.rectangle([x + 6, 98, x + 122, 184], fill=shade((92, 114, 124), rng.randint(-12, 16)))
    draw.rectangle([0, 82, 512, 92], fill=(176, 60, 48))
    draw.rectangle([0, 190, 512, 198], fill=(168, 160, 146))
    wall.save(os.path.join(LINE_DIR, "車站外牆.png"))
    # 拱頂:白色金屬浪板+肋條
    vault = Image.new("RGB", (256, 256), (222, 226, 226))
    draw = ImageDraw.Draw(vault)
    for y in range(0, 256, 16):
        draw.rectangle([0, y, 256, y + 4], fill=(198, 204, 206))
    draw.rectangle([0, 0, 10, 256], fill=(168, 176, 180))
    draw.rectangle([128, 0, 134, 256], fill=(184, 192, 196))
    vault.save(os.path.join(LINE_DIR, "拱頂.png"))
    skylight = Image.new("RGB", (256, 256), (176, 206, 218))
    draw = ImageDraw.Draw(skylight)
    for i in range(0, 256, 64):
        draw.rectangle([i, 0, i + 6, 256], fill=(232, 236, 236))
        draw.rectangle([0, i, 256, i + 6], fill=(232, 236, 236))
    skylight.save(os.path.join(LINE_DIR, "採光罩.png"))
    # 月台邊:警戒黃線
    edge = Image.new("RGB", (64, 64), (226, 184, 40))
    draw = ImageDraw.Draw(edge)
    for x in range(8, 64, 16):
        for y in range(8, 64, 16):
            draw.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(196, 152, 24))
    edge.save(os.path.join(LINE_DIR, "月台警戒線.png"))


def default_textures():
    """圓柱與山丘未指定貼圖時用的預設檔。"""
    metal = Image.new("RGB", (128, 128), (176, 180, 182))
    draw = ImageDraw.Draw(metal)
    rng = random.Random(41)
    for x in range(128):
        draw.line([(x, 0), (x, 128)], fill=shade((176, 180, 182), rng.randint(-6, 6)))
    metal.save(os.path.join(TEXTURES, "metal.png"))
    seamless_noise(256, (104, 142, 74), 110, 2, 42).save(os.path.join(TEXTURES, "grass.png"))


def station_strip(code, name, latin):
    """月台上方的長條站名帶,版面與既有各站的「看板單」相同。"""
    image = Image.new("RGB", (8460, 309), (140, 14, 26))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, 8460, 14], fill=(236, 236, 236))
    draw.rectangle([0, 284, 8460, 309], fill=(70, 21, 22))
    big, small = ImageFont.truetype(FONT_BOLD, 170), ImageFont.truetype(FONT_LATIN, 74)
    x = 420
    draw.rounded_rectangle([x, 44, x + 190, 254], 40, fill="white")
    code_font = ImageFont.truetype(FONT_LATIN, 88)
    draw.text((x + 95, 100), code[0], fill=(40, 40, 40), font=code_font, anchor="mm")
    draw.text((x + 95, 196), code[1:], fill=(40, 40, 40), font=code_font, anchor="mm")
    draw.text((x + 250, 130), name, fill="white", font=big, anchor="lm")
    draw.text((x + 280 + draw.textlength(name, big), 160), latin, fill="white", font=small, anchor="lm")
    image.save(os.path.join(TEXTURES, f"{name}站看板單.png"), optimize=True)


def station_board(code, name, latin, platforms):
    """車站資訊圖(示意):標頭與月台層平面。platforms: [(名稱, 上方軌道, 下方軌道), ...]"""
    image = Image.new("RGB", (800, 850), "white")
    draw = ImageDraw.Draw(image)
    font = lambda size: ImageFont.truetype(FONT_BOLD, size)
    draw.rectangle([0, 0, 800, 122], fill=(0, 92, 171))
    draw.rounded_rectangle([32, 25, 90, 97], 16, fill="white", outline=(200, 30, 45), width=4)
    draw.text((61, 48), code[0], fill="black", font=font(24), anchor="mm")
    draw.text((61, 76), code[1:], fill="black", font=font(24), anchor="mm")
    draw.text((108, 44), f"{name}站資訊圖", fill="white", font=font(46), anchor="lm")
    draw.text((108, 90), f"{latin} Station Information Map", fill="white", font=font(24), anchor="lm")
    pitch = 430 // len(platforms)
    for i, (label, above, below) in enumerate(platforms):
        y = 190 + i * pitch
        draw.line([(20, y), (780, y)], fill="black", width=2)
        draw.line([(20, y + 100), (780, y + 100)], fill="black", width=2)
        draw.rectangle([60, y + 24, 740, y + 76], fill=(255, 215, 0))
        for x in (250, 500):
            draw.rectangle([x, y + 38, x + 84, y + 62], fill="white", outline=(200, 60, 40), width=3)
        draw.rectangle([400, y + 40, 420, y + 60], fill="white", outline="black", width=2)
        draw.text((400, y + 12), above, fill="black", font=font(16), anchor="mm")
        draw.text((400, y + 88), below, fill="black", font=font(16), anchor="mm")
        draw.text((150, y + 50), label, fill="black", font=font(18), anchor="mm")
    draw.text((400, 660), "月台層平面圖", fill="black", font=font(34), anchor="mm")
    draw.text((400, 700), "Platform Level", fill="black", font=font(22), anchor="mm")
    image.save(os.path.join(TEXTURES, f"{name}站告示牌.jpg"), quality=88)


def main():
    os.makedirs(LINE_DIR, exist_ok=True)
    apartment("公寓_米白.png", (204, 196, 178), 12, 21)
    apartment("公寓_粉褐.png", (178, 142, 122), 12, 22)
    apartment("公寓_灰.png", (158, 158, 152), 0, 23)
    apartment("公寓_紅磚.png", (150, 82, 64), 10, 24, grille=False)
    balcony("大樓_白.png", (212, 210, 204), (196, 194, 188), 25)
    balcony("大樓_褐.png", (156, 124, 100), (196, 176, 150), 26)
    curtain_wall("辦公_灰.png", (182, 180, 174), (70, 92, 106), 27)
    sheet_metal("鐵皮.png", (150, 164, 162), 28)
    shopfront("騎樓店面_1.png", 31)
    shopfront("騎樓店面_2.png", 35)
    ground_textures()
    station_textures()
    default_textures()
    for code, name, latin in (("R18", "明德", "Mingde"), ("R20", "唭哩岸", "Qilian"),
                              ("R21", "奇岩", "Qiyan"), ("R22", "北投", "Beitou")):
        station_strip(code, name, latin)
    main_line = ("往淡水 To Tamsui", "往象山 To Xiangshan")
    station_board("R20", "唭哩岸", "Qilian", [("月台", *main_line)])
    station_board("R21", "奇岩", "Qiyan", [("月台", *main_line)])
    station_board("R22", "北投", "Beitou", [("一月台", "", main_line[0]), ("二、三月台", main_line[1], "往新北投 To Xinbeitou"),
                                            ("四月台", "往新北投 To Xinbeitou", "")])


if __name__ == "__main__":
    main()
