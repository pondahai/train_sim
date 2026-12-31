"""1904 年淡水河上的船:產生 戎克船_揚帆.txt、戎克船_停泊.txt、淡水河船.txt 與貼圖 textures/沿線/戎克船_*.png。

自身座標 +z 是船頭,原點在船中央的水線;位置與朝向在 ts.py 的 JUNKS、RIVER_BOATS。
外形看臺灣大學圖書館「臺灣舊照片資料庫」的淡水港照片(網址見 docs/淡海二期1904復原紀錄.md):
大船三桅、深色船身、白底、尖頂的硬篷帆、白色有彩繪的船尾板;岸邊多是單桅、蓋半圓筒竹篷的河船。
船長、顏色與彩繪細部是示意(照片是黑白的),帆的紅褐色依臺灣史博館的彩色明信片。
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
P = "沿線/戎克船_"
WOOD, MAT = "沿線/舊站房木牆.png", "沿線/竹篷1904.png"
rng = np.random.default_rng(1684)


def save(image, name):
    image.save("textures/" + P + name + ".png")


def planks(w, h, tone, row=16):
    image = Image.new("RGB", (w, h), tone)
    draw = ImageDraw.Draw(image)
    for y in range(0, h, row):
        k = int(rng.integers(-9, 10))
        draw.rectangle((0, y, w, y + row - 2), fill=tuple(c + k for c in tone))
        draw.line((0, y + row - 1, w, y + row - 1), fill=tuple(int(c * 0.6) for c in tone))
    return image, draw


def textures():
    image, draw = planks(256, 256, (62, 50, 42))                 # 船舷:上緣木色、白線、深色船身、白底
    draw.rectangle((0, 0, 256, 26), fill=(120, 84, 56))
    draw.rectangle((0, 26, 256, 36), fill=(222, 214, 194))
    draw.rectangle((0, 170, 256, 256), fill=(206, 200, 184))
    save(image, "船舷")
    save(planks(256, 256, (150, 120, 84), 20)[0], "甲板")
    image, draw = planks(256, 192, (58, 84, 74))                 # 平船頭
    draw.rectangle((0, 0, 256, 22), fill=(150, 44, 34))
    draw.rectangle((96, 40, 160, 104), fill=(156, 42, 32), outline=(214, 170, 84), width=5)
    save(image, "船頭")
    image, draw = planks(256, 256, (92, 74, 58))                 # 船尾板:上段白底彩繪,中間是舵孔
    draw.rectangle((0, 0, 256, 78), fill=(222, 216, 200))
    draw.rectangle((0, 78, 256, 90), fill=(120, 48, 38))
    draw.ellipse((104, 14, 152, 62), fill=(168, 60, 44), outline=(60, 70, 90), width=4)
    for x in (52, 204):
        draw.pieslice((x - 34, 20, x + 34, 88), 200, 340, fill=(64, 92, 112), outline=(120, 48, 38), width=3)
    draw.rectangle((78, 100, 178, 256), fill=(34, 28, 24))
    save(image, "船尾")
    image = Image.new("RGBA", (128, 96), (0, 0, 0, 0))           # 船眼
    draw = ImageDraw.Draw(image)
    draw.ellipse((8, 14, 120, 82), fill=(232, 226, 208, 255), outline=(30, 26, 24, 255), width=5)
    draw.ellipse((50, 26, 98, 74), fill=(24, 22, 22, 255))
    save(image, "船眼")
    image, draw = planks(256, 384, (150, 74, 48), 400)           # 帆:梯形塊的展開圖,側面在中間三分之一,上下緣是竹條
    pixels = np.array(image).astype(float) + rng.normal(0, 5, (384, 256, 1)) + np.repeat(rng.normal(0, 8, (1, 32, 1)), 8, 1)
    image = Image.fromarray(np.clip(pixels, 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(image)
    for y in (128, 256):
        draw.rectangle((0, y - 9, 256, y + 9), fill=(90, 46, 32))
    save(image, "帆")


class Boat:
    def __init__(self, length):
        self.k, self.rows = length / 24, []                      # 以 24 公尺長的船為準放大縮小

    def box(self, x, y, z, w, d, h, texture, ry=0.0, rx=0.0, uv="0 0 0 2 4 3"):
        k = self.k
        self.rows.append("building %.2f %.2f %.2f %.2f %.2f 0 %.2f %.2f %.2f %s %s" % (x * k, y * k, z * k, rx, ry, w * k, d * k, h * k, texture if "/" in texture else P + texture + ".png", uv))

    def pole(self, x, y, z, r, h, rx=0.0):
        k = self.k
        self.rows.append("cylinder %.2f %.2f %.2f %.2f 0 0 %.2f %.2f %s 0 0 0 0 2 3" % (x * k, y * k, z * k, rx, r * k, h * k, P + "甲板.png"))

    def hull(self, river=False):
        wide, rise = (3.1, 0.45) if river else (3.3, 1.0)        # 河船首尾沒那麼翹
        half = lambda z: wide * (1 - max(0, (z - 1) / 11) ** 2.4 * 0.62 - max(0, (-z - 2) / 10) ** 2.2 * 0.30)
        top = lambda z: 1.7 + rise * 2.0 * max(0, (z + 1) / 13) ** 2.2 + rise * 3.0 * max(0, (-z - 1) / 11) ** 1.9
        self.half, self.top = half, top
        knots = np.linspace(-12, 12, 7 if river else 13)      # 河船數量多又小,船身分段減半
        for a, b in zip(knots, knots[1:]):
            m = (a + b) / 2
            for s in (-1, 1):
                dx, dy = half(b) - half(a), top(b) - top(a)
                ry, rx = math.degrees(math.atan2(s * dx, b - a)), math.degrees(math.atan2(dy, b - a))
                high = 3.6
                self.box(s * (half(a) + half(b)) / 2, (top(a) + top(b)) / 2 - high, m, 0.18, math.hypot(b - a, dx, dy) * 1.05, high, "船舷", ry, rx)
            self.box(0, min(top(a), top(b)) - 0.95, m, 2 * min(half(a), half(b)), b - a + 0.05, 0.2, "甲板")
            self.box(0, -1.2, m, 2 * min(half(a), half(b)) - 0.1, b - a + 0.05, max(0.4, min(top(a), top(b)) + 0.2), "船舷")
        self.box(0, top(12) - 3.4, 12.0, 2 * half(12) + 0.2, 0.2, 3.7, "船頭")
        self.box(0, top(-12) - 5.2, -12.0, 2 * half(-12) + 0.2, 0.2, 5.5, "船尾")
        if river:
            self.canopy(-3.4, 0.7, 2.65, 9.0)
            self.canopy(-8.4, 0.9, 2.35, 4.0)
            self.box(0, -1.0, -12.6, 0.2, 1.4, 3.4, "甲板")
            return
        for s in (-1, 1):                                        # 船眼
            z = 10.2
            self.box(s * (half(z) + 0.16), top(z) - 1.55, z, 0.02, 1.5, 0.95, "船眼", math.degrees(math.atan2(s * (half(11) - half(9.4)), 1.6)))
        self.box(0, -1.4, -12.9, 0.16, 1.7, 4.4, "甲板")           # 舵
        self.pole(0, 2.8, -12.6, 0.12, 3.2)
        self.box(0, 0.8, 1.6, 3.6, 5.2, 1.5, MAT)                # 艙篷與尾樓
        self.box(0, 2.2, -8.6, 4.2, 4.0, 1.9, WOOD)
        self.box(0, 4.1, -8.6, 4.6, 4.5, 0.16, "甲板")

    def sail(self, z, y, wide, tall, turn, rake=7.0):
        """尖頂的硬篷帆,八節梯形疊起來;前緣在桅杆前一點,整面往後仰,繞桅杆轉開 turn 度"""
        front = lambda t: wide * float(np.interp(t, (0, 0.55, 1), (0.22, 0.24, -0.20)))      # 上半收成尖頂
        back = lambda t: -wide * float(np.interp(t, (0, 0.45, 1), (0.66, 0.74, 0.24)))
        k, r, q = self.k, math.radians(turn), math.radians(rake)
        for a, b in zip(np.linspace(0, 1, 9), np.linspace(0, 1, 9)[1:]):
            mid, up = (front(a) + back(a)) / 2, a * tall
            along, high = mid * math.cos(q) - up * math.sin(q), up * math.cos(q) + mid * math.sin(q)
            self.rows.append("flexroof %.2f %.2f %.2f %.1f %.1f 0 0.06 %.2f 0.06 %.2f %.2f 0 %.2f %s帆.png" % (
                (0.3 + math.sin(r) * along) * k, (y + high) * k, (z + math.cos(r) * along) * k, rake, turn,
                (front(a) - back(a)) * k, max(front(b) - back(b), 0.3) * k, (b - a) * tall * k, (mid - (front(b) + back(b)) / 2) * k, P))      # 物件自身的 z 與場景相反

    def canopy(self, z, y, radius, long):
        """半圓筒形的竹篷:圓柱下半埋在船身裡"""
        k = self.k
        self.rows.append("cylinder 0 %.2f %.2f 90 0 0 %.2f %.2f %s 0 0 0 0 4 3" % (y * k, (z + long / 2) * k, radius * k, long * k, MAT))

    def rig(self, masts, sailing, turn=24.0):
        for z, high, wide, tall, lean in masts:
            foot = self.top(z) - 0.9
            self.pole(0, foot, z, 0.13 + high * 0.007, high, lean)
            low, back = foot + 1.5, z - math.sin(math.radians(lean)) * high * 0.4
            if sailing:
                self.sail(back, low, wide, tall, turn)
            else:                                                # 下帆:帆和竹條收成一捆擱在甲板上方
                self.box(0.35, low, back - wide * 0.25, 0.6, wide, 0.55, "帆捆")
                self.box(0.35, low + 0.5, back - wide * 0.25, 0.36, wide * 0.94, 0.3, "帆捆")
                self.pole(0.35, low - 0.9, back - wide * 0.7, 0.07, 1.0)

    def write(self, name):
        rows = sorted(self.rows, key=lambda r: (r.split()[0], next(w for w in r.split() if w.endswith(".png"))))
        with open(name + ".txt", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(["#%s(獨立子場景,原點在水線、+z 是船頭),由 tools/scene_gen/ts_junk.py 產生" % name, "#外形參考日治時期的淡水港照片;船長、顏色與彩繪是示意"] + rows) + "\n")
        print(name, len(rows), "長 %.0f 公尺" % (24 * self.k))


THREE = ((8.6, 12.5, 5.6, 8.6, -5.0), (0.8, 19.0, 10.0, 15.0, 0.0), (-9.6, 9.5, 3.6, 5.0, 3.0))      # 桅的位置、桅高、帆寬、帆高、前傾角
if __name__ == "__main__":
    textures()
    save(planks(256, 64, (112, 70, 50), 8)[0], "帆捆")
    for name, length, sailing in (("戎克船_揚帆", 24, True), ("戎克船_停泊", 26, False)):
        boat = Boat(length)
        boat.hull()
        boat.rig(THREE, sailing)
        boat.write(name)
    boat = Boat(11)
    boat.hull(river=True)
    boat.rig(((4.6, 21.0, 9.0, 0, 1.5),), False)
    boat.write("淡水河船")
