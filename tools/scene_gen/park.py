"""圓山舊兒童樂園的摩天輪與旋轉木馬:產生兩個獨立子場景檔、公園草地與貼圖。

輸出 圓山摩天輪.txt、圓山旋轉木馬.txt、圓山兒童樂園_草地.txt(世界座標)、textures/沿線/樂園_*.png。前兩個檔的原點在設施中心的地面。
摩天輪的 +z 是車廂那一側(正面),+x 是正面看過去的右邊。
平面大小取自 OSM(摩天輪長 18.8 公尺,旋轉木馬棚頂直徑 17.5 公尺);高度依照片比例估算。
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
T = 'textures/沿線/'
S = '沿線/樂園_'
sin, cos, pi = math.sin, math.cos, math.pi
# 色票:素色零件共用一張貼圖,才能合併繪製
COLORS = dict(紅=(206, 32, 48), 橙=(238, 96, 34), 黃=(246, 176, 34), 白=(232, 236, 226), 綠=(64, 186, 158),
              藍=(38, 120, 190), 淡紫=(182, 166, 212), 灰藍=(116, 146, 164), 黑=(34, 34, 38), 水泥=(176, 174, 166),
              柱藍=(120, 150, 182), 褐=(116, 74, 48), 金=(196, 160, 84), 粉紅=(204, 92, 104), 暗藍=(40, 48, 66), 米白=(238, 226, 206))
CELL = {name: (i % 4, i // 4) for i, name in enumerate(COLORS)}


def solid(name):
    """色票格中央的 u v(貼圖最下方 v=0)。"""
    c, r = CELL[name]
    return (c + .5) / 4, 1 - (r + .5) / 4


class Out(list):
    def box(self, x, y, z, w, d, h, tex, rx=0, ry=0, rz=0):
        """底面中心在 x y z 的方塊;tex 是色名,或完整的貼圖參數。"""
        if tex in CELL:
            tex = '%s色票.png %.3f %.3f 0 2 0.001 0.001' % ((S,) + solid(tex))
        self.append('building %.3f %.3f %.3f %.2f %.2f %.2f %.3f %.3f %.3f %s' % (x, y, z, rx, ry, rz, w, d, h, tex))

    def cyl(self, x, y, z, r, h, tex, rx=0, ry=0, rz=0):
        if tex in CELL:
            tex = '%s色票.png %.3f %.3f 0 0 1000 1000' % ((S,) + solid(tex))
        self.append('cylinder %.3f %.3f %.3f %.2f %.2f %.2f %.3f %.3f %s' % (x, y, z, rx, ry, rz, r, h, tex))

    def beam(self, p, q, w, d, tex):
        """兩點之間的方形桿件,以高度方向伸展。"""
        v = np.subtract(q, p)
        length = np.linalg.norm(v)
        # 高度方向 (0,1,0) 依 Ry·Rx 轉到 v;解析器在恆等方位下另轉 180 度,故 rx 取負
        rx = math.degrees(math.acos(max(-1, min(1, v[1] / length))))
        ry = math.degrees(math.atan2(v[0], v[2]))
        self.box(*p, w, d, length, tex, rx, ry + 180)

    def save(self, name, title, origin='原點在設施中心的地面'):
        with open(name, 'w', encoding='utf-8', newline='\n') as f:
            f.write('#%s(獨立子場景,%s)\n#由 tools/scene_gen/park.py 產生;平面大小與位置取自 OSM(© OpenStreetMap contributors,ODbL),高度依照片估算\n' % (title, origin))
            f.write('\n'.join(self) + '\n')
        print(name, len(self))


FULL = '%s%s.png 0 0.01 0 2 4 3'      # 每一面各貼整張
ATLAS = '%s%s.png 0 0 0 2 1 1'        # 十字展開圖,各面取自己的格子


def textures():
    im = Image.new('RGB', (256, 256))
    d = ImageDraw.Draw(im)
    for name, (c, r) in CELL.items():
        d.rectangle((c * 64, r * 64, c * 64 + 63, r * 64 + 63), fill=COLORS[name])
    im.save(T + '樂園_色票.png')

    # 以 4 倍大小繪製再縮小,邊緣較平滑
    def clear(w, h):
        im = Image.new('RGBA', (w * 4, h * 4), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    def sheet(im, name):
        """存成十字展開圖:只有前後兩面有圖(背面鏡像),薄片的側邊才不會出現細線。"""
        im = im.resize((256, 256), Image.LANCZOS)
        out = Image.new('RGBA', (1024, 768), (0, 0, 0, 0))
        out.paste(im, (256, 258))
        out.paste(im.transpose(Image.FLIP_LEFT_RIGHT), (768, 258))
        out.save(T + '樂園_%s.png' % name)

    def done(im, name):
        a = im.resize((im.width // 4, im.height // 4), Image.LANCZOS)
        a.save(T + '樂園_%s.png' % name)

    # 中央星芒:14 片花瓣,深紅底、淺色燈泡線
    im, d = clear(512, 512)
    c = 1024
    pt = lambda a, r: (c + r * sin(a), c - r * cos(a))
    for k in range(14):
        a = k * 2 * pi / 14
        d.polygon([pt(a - .2, 330), pt(a - .16, 560), pt(a, 1010), pt(a + .16, 560), pt(a + .2, 330), (c, c)], fill=(120, 18, 26, 255))
        d.polygon([pt(a - .12, 330), pt(a - .11, 560), pt(a, 900), pt(a + .11, 560), pt(a + .12, 330), (c, c)], fill=(196, 40, 40, 255))
        for r in range(260, 880, 44):
            for s in (-1, 1):
                x, y = pt(a + s * .16 * (1 - (r - 200) / 760) * .8, r)
                d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(246, 214, 170, 255))
        d.line([(c, c), pt(a, 860)], fill=(90, 14, 22, 255), width=10)
    for r, col in ((250, (120, 18, 26)), (205, (196, 40, 40)), (150, (60, 40, 48)), (95, (214, 190, 170)), (50, (70, 60, 70))):
        d.ellipse((c - r, c - r, c + r, c + r), fill=col + (255,))
    sheet(im, '星芒')

    im, d = clear(128, 128)
    for k in range(16):
        a = k * pi / 8
        r = 246 if k % 2 == 0 else 190
        d.line([(256, 256), (256 + r * sin(a), 256 - r * cos(a))], fill=(92, 124, 142, 255), width=30)
    d.ellipse((190, 190, 322, 322), fill=(136, 164, 178, 255))
    sheet(im, '小星')

    # 車廂護欄:橫桿加中央門框
    im, d = clear(128, 128)
    for y in range(20, 512, 92):
        d.rectangle((0, y, 511, y + 17), fill=(226, 228, 226, 255))
    for x in (0, 150, 336, 486):
        d.rectangle((x, 0, x + 25, 511), fill=(226, 228, 226, 255))
    done(im, '車廂護欄')

    # 圓錐屋面用的三角片(尖端朝上);米白棚頂與深藍布幕
    for name, fill, seam in (('棚頂', (240, 226, 206), (206, 140, 110)), ('布幕', (44, 52, 74), (150, 120, 60))):
        im, d = clear(256, 256)
        d.polygon([(0, 1023), (512, 0), (1023, 1023)], fill=fill + (255,))
        for x in range(128, 1024, 128):
            d.line([(x, 1023), (512, 0)], fill=tuple(int(v * .93) for v in fill) + (255,), width=6)
        d.line([(0, 1023), (512, 0), (1023, 1023)], fill=seam + (255,), width=12)
        sheet(im, name)

    # 木馬圍欄(粉紅)
    im, d = clear(256, 128)
    for x in range(8, 1024, 64):
        d.rectangle((x, 60, x + 18, 500), fill=(206, 92, 100, 255))
    for y in (40, 440):
        d.rectangle((0, y, 1023, y + 34), fill=(188, 70, 82, 255))
    done(im, '圍欄')

    # 簷板:一圈重複 12 次;金色雕花框、藍綠風景畫,下緣為垂飾
    im, d = clear(256, 128)
    d.rectangle((0, 0, 1023, 360), fill=(226, 208, 160, 255))
    for x in range(0, 1024, 256):
        d.pieslice((x, 210, x + 255, 505), 0, 180, fill=(226, 208, 160, 255))
        d.arc((x + 8, 220, x + 247, 490), 0, 180, fill=(176, 134, 60, 255), width=20)
    d.rounded_rectangle((120, 70, 904, 320), 110, fill=(176, 134, 60, 255))
    d.rounded_rectangle((150, 95, 874, 295), 90, fill=(70, 142, 168, 255))
    d.polygon([(190, 290), (330, 170), (450, 260), (600, 150), (830, 290)], fill=(66, 116, 96, 255))
    d.rectangle((0, 0, 1023, 34), fill=(176, 134, 60, 255))
    for x in (0, 960):
        d.ellipse((x - 20, 120, x + 84, 280), fill=(196, 156, 78, 255))
    done(im, '簷板')

    # 中央鼓:鏡面與雕花柱,重複 8 次
    im = Image.new('RGB', (256, 512), (150, 128, 84))
    d = ImageDraw.Draw(im)
    for y in (0, 256):
        d.rectangle((26, y + 40, 229, y + 226), fill=(212, 190, 136))
        d.rounded_rectangle((52, y + 58, 203, y + 210), 60, fill=(84, 98, 88))
        d.polygon([(70, y + 190), (128, y + 70), (150, y + 70), (100, y + 200)], fill=(126, 142, 132))
        d.rectangle((0, y, 255, y + 22), fill=(196, 160, 84))
        for x in range(8, 256, 32):
            d.ellipse((x, y + 2, x + 16, y + 18), fill=(240, 220, 170))
    for x in (0, 236):
        d.rectangle((x, 0, x + 19, 511), fill=(224, 204, 156))
    im.save(T + '樂園_中央鼓.png')

    # 花紋鋼板地坪
    r = np.random.default_rng(3)
    a = np.ones((256, 256, 3)) * (168, 150, 118)
    y, x = np.mgrid[0:256, 0:256]
    a[((x + y) % 16 < 3) | ((x - y) % 16 < 3)] *= 1.14
    Image.fromarray(np.clip(a + r.normal(0, 4, (256, 256, 1)), 0, 255).astype('uint8')).save(T + '樂園_鋼板.png')

    # 木馬側面:十字展開圖,正面格朝右、背面格鏡像,兩側看都是同一匹
    for name, cloth, trim in (('木馬1', (206, 40, 50), (250, 200, 50)), ('木馬2', (60, 80, 180), (240, 120, 50)), ('木馬3', (50, 150, 120), (240, 210, 90))):
        h, d = clear(256, 256)
        W, G = (240, 238, 230, 255), (196, 196, 190, 255)
        leg = lambda *p: d.line(p, fill=W, width=54, joint='curve')
        leg((300, 560), (190, 660), (110, 640), (40, 730))                   # 後腿
        d.line([(330, 590), (270, 720), (190, 760), (130, 860)], fill=G, width=48, joint='curve')
        leg((690, 580), (820, 650), (900, 620), (930, 720))                  # 前腿
        d.line([(660, 600), (740, 720), (840, 740), (850, 850)], fill=G, width=48, joint='curve')
        for x, y in ((40, 740), (130, 870), (930, 730), (850, 860)):
            d.ellipse((x - 34, y - 26, x + 34, y + 30), fill=(60, 52, 48, 255))
        d.ellipse((230, 400, 760, 680), fill=W)                                # 身體
        d.ellipse((220, 390, 450, 660), fill=W)
        d.polygon([(600, 420), (740, 170), (840, 200), (830, 330), (770, 560)], fill=W)   # 頸
        d.polygon([(730, 130), (840, 110), (985, 250), (960, 310), (890, 310), (800, 270)], fill=W)  # 頭
        d.polygon([(745, 140), (765, 60), (800, 125)], fill=W)
        d.ellipse((838, 160, 866, 188), fill=(30, 26, 30, 255))
        d.line([(960, 255), (820, 300), (800, 130)], fill=cloth + (255,), width=18)
        d.polygon([(740, 110), (690, 180), (610, 330), (560, 430), (640, 430), (710, 290), (770, 150)], fill=(150, 112, 70, 255))  # 鬃毛
        d.line([(240, 470), (130, 480), (90, 580), (110, 680)], fill=(150, 112, 70, 255), width=50, joint='curve')
        d.polygon([(380, 395), (620, 400), (640, 600), (560, 650), (420, 650), (370, 590)], fill=cloth + (255,))
        d.line([(380, 595), (430, 640), (560, 640), (632, 590)], fill=trim + (255,), width=24, joint='curve')
        d.ellipse((410, 370, 600, 480), fill=(150, 80, 36, 255))
        d.line([(640, 560), (770, 480)], fill=trim + (255,), width=22)
        sheet(h, name)


def wheel():
    o = Out()
    N, R, HUB = 14, 7.3, 9.6                       # 車廂數、吊點半徑、軸心高
    at = lambda k, r, z: (r * sin(math.radians(6) + k * 2 * pi / N), HUB + r * cos(math.radians(6) + k * 2 * pi / N), z)
    o.append('#基座與短柱')
    o.box(0, -.4, -.8, 12, 6.4, .52, '水泥')
    for x in np.linspace(-5.7, 5.7, 5):
        for z in (2.2, -3.8):
            o.cyl(x, .1, z, .16, .55, '水泥')
    o.append('#支架:正面立柱與兩支後斜撐')
    o.box(0, .1, -.35, 1.35, 1.2, 1.5, '黑')
    o.box(0, 1.5, -.35, 1.0, .85, HUB - 1.3, '淡紫')
    for s in (-1, 1):
        o.beam((s * 2.2, .1, -3.7), (s * .3, HUB - .1, -.5), .36, .36, '淡紫')
    o.append('#輪臂、外環')
    for k in range(N):
        o.beam(at(k, .5, .5), at(k, 6.4, .5), .3, .2, '淡紫')
        o.beam(at(k, 6.35, .5), at(k, R, 1.35), .24, .2, '淡紫')
        o.beam(at(k, 3.95, .66), at(k + 1, 3.95, .66), .13, .13, '灰藍')
    o.append('#軸、星芒')
    o.box(0, HUB - .55, .15, 1.1, 1.0, 1.1, '灰藍')
    a = math.radians(6)                             # 貼圖不轉,由方塊繞軸心轉 6 度對齊輪臂
    o.box(-3.95 * sin(a), HUB - 3.95 * cos(a), .74, 7.9, .01, 7.9, ATLAS % (S, '星芒'), rz=-6)
    for k in range(0, N, 2):
        x, y, z = at(k + 1, 3.95, .8)
        o.box(x, y - .65, z, 1.3, .01, 1.3, ATLAS % (S, '小星'))
    o.append('#車廂(正面看,由最上方起順時針)')
    cars = '紅 橙 黃 白 綠 藍 橙 紅 橙 黃 白 綠 藍 橙'.split()
    cages = []
    for k, col in enumerate(cars):
        x, y, _ = at(k, R, 0)
        z = 2.0
        q = Out()
        q.box(x, y - 1.75, z, 1.62, 1.2, .3, col)
        q.box(x, y - 1.46, z, 1.86, 1.42, .3, col)
        q.box(x, y - 1.17, z, 1.9, 1.46, .1, '白')
        q.box(x, y - 1.08, z, 1.86, 1.42, .22, col)
        q.box(x, y + .78, z, 2.06, 1.62, .13, col)
        for sx in (-1, 1):
            for sz in (-1, 1):
                q.box(x + sx * .88, y - .9, z + sz * .66, .07, .07, 1.7, '白')
        o.extend(q)
        cages.append((x, y - .87, z))
    for x, y, z in cages:
        o.box(x, y, z, 1.8, 1.36, 1.65, FULL % (S, '車廂護欄'))
    o.save('圓山摩天輪.txt', '圓山舊兒童樂園摩天輪')


def carousel():
    o = Out()
    ring = lambda a, r: (r * sin(a), r * cos(a))

    def cone(r, y0, y1, n, tex):
        """用 n 片三角薄片拼成圓錐。"""
        ap = r * cos(pi / n)
        w = 2 * r * sin(pi / n)
        slope = math.hypot(ap, y1 - y0)
        for k in range(n):
            a = k * 2 * pi / n
            x, z = ring(a, ap)
            # 薄片高度方向由屋簷指向尖頂
            tilt = math.degrees(math.atan2(ap, y1 - y0))
            o.box(x, y0, z, w * 1.01, .01, slope, ATLAS % (S, tex), tilt, math.degrees(a) + 180 + 180)

    def rim(r0, y0, r1, y1, n, w, tex):
        """繞一圈的斜板,下緣半徑 r0、上緣半徑 r1。"""
        for k in range(n):
            a = k * 2 * pi / n
            x, z = ring(a, r0 * cos(pi / n))
            h = math.hypot(r1 - r0, y1 - y0)
            o.box(x, y0, z, 2 * max(r0, r1) * sin(pi / n) * 1.01, w, h, tex, -math.degrees(math.atan2(r1 - r0, y1 - y0)), math.degrees(a))

    n = 16
    o.append('#地坪、棚柱、圍欄')
    o.cyl(0, -.4, 0, 8.75, .5, '水泥')
    for k in range(8):
        x, z = ring((k + .5) * pi / 4, 7.7)
        o.cyl(x, .1, z, .2, 7.9, '柱藍')
    for k in range(n):
        if k == 0:                                  # 入口
            continue
        a = k * 2 * pi / n
        x, z = ring(a, 7.35 * cos(pi / n))
        o.box(x, .1, z, 2 * 7.35 * sin(pi / n), .01, 1.1, '%s圍欄.png 0 0.01 0 2 8 3' % S, 0, math.degrees(a))
    o.append('#棚頂:外傾簷口、上下藍邊、圓錐屋面')
    o.cyl(0, 7.95, 0, 7.9, .1, '暗藍')
    rim(7.95, 7.85, 8.05, 8.05, 24, .16, '柱藍')
    rim(8.0, 8.05, 8.6, 9.35, 24, .1, '褐')
    rim(8.62, 9.35, 8.66, 9.6, 24, .2, '柱藍')
    cone(8.2, 9.25, 12.5, 12, '棚頂')
    o.append('#轉台')
    o.cyl(0, .1, 0, 6.5, .12, '金')
    o.cyl(0, .2, 0, 5.9, .3, '粉紅')
    o.cyl(0, .4, 0, 5.92, .12, S + '鋼板.png')
    o.cyl(0, .5, 0, 1.9, 6.2, '%s中央鼓.png 0 0 0 0 0.125 0.5' % S)
    o.append('#上層:樓板、簷板、布幕')
    o.cyl(0, 3.3, 0, 4.7, .14, '金')
    o.cyl(0, 2.735, 0, 4.7, .01, '金')
    o.cyl(0, 2.75, 0, 4.75, .72, '%s簷板.png 0 0 0 0 0.0833 1' % S)
    o.cyl(0, 6.35, 0, 5.75, .1, '金')
    o.cyl(0, 5.685, 0, 5.9, .01, '金')
    o.cyl(0, 5.7, 0, 5.95, .95, '%s簷板.png 0 0 0 0 0.0833 1' % S)
    cone(5.9, 6.5, 7.9, 12, '布幕')
    for k in range(12):
        x, z = ring((k + .5) * pi / 6, 5.6)
        o.cyl(x, .5, z, .05, 5.9, '金')
    rim(4.6, 3.44, 4.6, 4.2, 12, .01, '%s圍欄.png 0 0.01 0 2 8 3' % S)
    o.append('#木馬:側面貼圖加立體身體,朝同一方向繞圈')
    horses = []
    for y0, top, r, n, phase in ((.52, 5.8, 4.9, 12, 0), (.52, 2.9, 3.4, 8, .2), (3.44, 6.35, 3.6, 10, .1)):
        for k in range(n):
            a = k * 2 * pi / n + phase
            x, z = ring(a, r)
            y = y0 + (.45, .7, .25)[k % 3]
            ry = math.degrees(a)
            horses.append((k % 3, x, y, z, ry))
            o.cyl(x, y0, z, .035, top - y0, '金')
            for half, rad, col in ((.36, .19, '白'), (.15, .205, ('紅', '藍', '綠')[k % 3])):
                o.cyl(x - half * cos(a), y + .56, z + half * sin(a), rad, 2 * half, col, 0, ry, 90)
    for t in range(3):                              # 同貼圖排在一起
        for k, x, y, z, ry in horses:
            if k == t:
                o.box(x, y - .2, z, 1.6, .02, 1.6, ATLAS % (S, '木馬%d' % (t + 1)), 0, ry)
    o.save('圓山旋轉木馬.txt', '圓山舊兒童樂園旋轉木馬(雙層,外有圓形棚頂)')


# 公園範圍(世界座標 X, Z),取自 OSM way 183801913
PARK = [(-346, 980), (-349, 1000), (-407, 1124), (-493, 1086), (-525, 1062), (-553, 1041), (-589, 992), (-607, 959), (-622, 906),
        (-599, 870), (-582, 843), (-566, 814), (-550, 811), (-526, 761), (-504, 750), (-476, 714), (-444, 699), (-407, 689),
        (-367, 700), (-356, 756), (-316, 764), (-291, 801), (-297, 841), (-375, 941)]
WHEEL, HORSES = (-512.8, 1046), (-597, 959)


def hill_height(name='地形_圓山_高度.txt', x0=-660, z0=560):
    """傳回查詢圓山坡面高度的函式;沒有坡面的地方為 0。起點要和 yp.py 的 X、Z 相同。"""
    if not os.path.exists(name):
        return lambda x, z: 0
    sys.path.insert(0, '.')
    from terrain import load_grid
    cell, h = load_grid(name)
    h = np.nan_to_num(h)

    def at(x, z):
        i, j = (x - x0) / cell, (z - z0) / cell
        a, b = int(i), int(j)
        if not (0 <= i < h.shape[1] - 1 and 0 <= j < h.shape[0] - 1):
            return 0
        u, v = i - a, j - b
        return (h[b, a] * (1 - u) + h[b, a + 1] * u) * (1 - v) + (h[b + 1, a] * (1 - u) + h[b + 1, a + 1] * u) * v
    return at


def lawn():
    o = Out()
    step = 15
    spans = []
    for z0 in range(690, 1124, step):
        z = z0 + step / 2
        xs = sorted(a[0] + (z - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(PARK, PARK[1:] + PARK[:1]) if (a[1] > z) != (b[1] > z))
        for lo, hi in zip(xs[::2], xs[1::2]):
            spans.append((lo, hi, z))
            # 草地往河岸側(-X)加寬,與河濱綠地相接;頂面高 1.0,略高於既有的市區地面(0.95)
            lo -= 34 if z > 890 else 6
            hi -= 5 if z > 990 else 0              # 不穿出西側防洪牆
            w = hi - lo
            o.box((lo + hi) / 2, -.5, z, w, step, 1.5, '沿線/綠地.png %.2f %.2f 0 2 %.2f 4' % (z0 * .37 % 1, z0 * .61 % 1, w / 5))
    r = np.random.default_rng(12)
    trees = []
    while len(trees) < 46:
        lo, hi, z = spans[r.integers(len(spans))]
        x, z = r.uniform(lo + 6, hi - 6), z + r.uniform(-7, 7)
        near = min(math.dist((x, z), q) for q in (WHEEL, HORSES))
        # 摩天輪正面(往軌道方向)留空,列車上才看得到
        front = (x - WHEEL[0]) * .649 + (z - WHEEL[1]) * .761 > -4 and near < 90
        if near > 17 and math.dist((x, z), (-388, 982)) > 22 and not front and all(math.dist((x, z), t) > 9 for t in trees) and z > 880:
            trees.append((x, z))
    up = hill_height()                         # 樹種在圓山的坡面上(高度格由 yp.py 產生)
    for x, z in trees:
        o.append('tree %.1f %.4g %.1f %.1f 沿線/樹_闊葉.png' % (x, max(1, up(x, z)), z, r.uniform(7, 11)))
    o.save('圓山兒童樂園_草地.txt', '圓山自然景觀公園草地與樹(樹的位置是示意)', '世界座標')


if __name__ == '__main__':
    textures()
    if '--tex' not in sys.argv:
        wheel()
        carousel()
        lawn()
