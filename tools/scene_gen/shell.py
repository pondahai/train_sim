"""淡水殼牌倉庫(淡水文化園區):產生獨立子場景檔 淡水殼牌倉庫.txt 與貼圖 殼牌_*.png。

原點在世界座標 ORIGIN 的地面,方位與世界座標相同。平面輪廓與名稱取自 OSM(© OpenStreetMap contributors,ODbL);
牆高、屋脊高、門窗位置、樹與遺址的高度是示意。參數 --tex 只重畫貼圖。
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
T = 'textures/沿線/殼牌_'
ORIGIN = (7185.0, 11065.0)
GROUND = -.4
ONE = ' 0 0.01 0 2 4 3'  # 每面貼一整張
out = []


def textures():
    rng = np.random.default_rng(5)
    brick = Image.open('textures/沿線/紅磚.png').convert('RGB').resize((128, 128))
    aged = np.asarray(brick, float) * (.80, .72, .70)

    def wall(w, h):
        a = np.tile(aged, (h // 128 + 1, w // 128 + 1, 1))[:h, :w].copy()
        a *= np.linspace(1.04, .84, h)[:, None, None]                      # 牆腳較暗
        return Image.fromarray(np.clip(a + rng.normal(0, 4, a.shape), 0, 255).astype('uint8'))

    def arch(d, x0, x1, y0, y1, fill, frame=(176, 160, 138)):
        r = (x1 - x0) / 2
        for m, c in ((7, frame), (0, fill)):
            d.pieslice((x0 - m, y0 - m, x1 + m, y0 + 2 * r * .7 + m), 180, 360, fill=c)
            d.rectangle((x0 - m, y0 + r * .7, x1 + m, y1), fill=c)

    im = wall(256, 256); d = ImageDraw.Draw(im)                            # 長牆一個開間:扶壁與弧拱窗
    d.rectangle((0, 0, 255, 12), fill=(150, 92, 74)); d.rectangle((0, 13, 255, 16), fill=(92, 56, 46))
    d.rectangle((0, 17, 26, 255), fill=(150, 88, 70)); d.rectangle((27, 17, 31, 255), fill=(88, 54, 46))
    arch(d, 108, 180, 78, 176, (52, 66, 62))
    for x in (126, 144, 162): d.line((x, 82, x, 176), fill=(150, 146, 130), width=3)
    d.line((108, 130, 180, 130), fill=(150, 146, 130), width=4); d.rectangle((98, 177, 190, 184), fill=(176, 160, 138))
    im.save(T + '長牆.png')
    im = wall(512, 192); d = ImageDraw.Draw(im)                            # 端牆:中央木門、兩側窗
    arch(d, 206, 306, 30, 191, (70, 88, 74))
    for x in range(218, 306, 12): d.line((x, 40, x, 191), fill=(54, 70, 58), width=2)
    d.line((256, 32, 256, 191), fill=(34, 42, 36), width=4)
    for x in (82, 374):
        arch(d, x, x + 56, 60, 140, (52, 66, 62)); d.line((x + 28, 64, x + 28, 140), fill=(150, 146, 130), width=4)
    im.save(T + '端牆.png')
    im = wall(512, 128).convert('RGBA'); d = ImageDraw.Draw(im)            # 山牆三角形,中央圓氣窗
    d.ellipse((232, 58, 280, 106), fill=(176, 160, 138, 255)); d.ellipse((238, 64, 274, 100), fill=(44, 52, 50, 255))
    mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).polygon(((0, 127), (256, 0), (511, 127)), fill=255)
    im.putalpha(mask); im.save(T + '山牆.png')
    a = np.asarray(Image.open('textures/沿線/屋頂浪板.png').convert('RGB').resize((256, 256)), float)   # 舊浪板:灰底加鏽痕
    rust = np.asarray(Image.fromarray(rng.integers(0, 255, (5, 24), dtype='uint8')).resize((256, 256), Image.BICUBIC), float)[..., None] / 255
    a = a * (.86, .84, .82) * (1 - .5 * rust ** 2) + np.array((132, 78, 52)) * .5 * rust ** 2
    Image.fromarray(np.clip(a, 0, 255).astype('uint8')).save(T + '屋頂.png')


def box(x, y, z, w, d, h, tex, rx=0., ry=0.):
    out.append('building %.2f %.2f %.2f %.2f %.2f 0 %.2f %.2f %.2f 沿線/%s' % (x - ORIGIN[0], y, z - ORIGIN[1], rx, ry, w, d, h, tex))


def warehouse(name, corner, along, across, eave, rise, bays, over=.45):
    """corner 為一角,along/across 為長邊、短邊向量(世界 x z)。"""
    along, across = np.array(along, float), np.array(across, float)
    L, W = np.hypot(*along), np.hypot(*across)
    c = np.array(corner) + (along + across) / 2
    ry = math.degrees(math.atan2(-along[1], along[0]))                     # 局部 +x = (cos, -sin)
    u, v = along / L, np.array((-along[1], along[0])) / L                  # 局部 x、z 軸
    out.append('#' + name)
    box(*(c[0], GROUND, c[1]), L, W, eave, '殼牌_長牆.png 0 0.01 0 2 %d 3' % (4 * bays), 0, ry)
    for s in (-1, 1):
        p = c + u * s * (L / 2 + .04)
        box(p[0], GROUND, p[1], .1, W, eave, '殼牌_端牆.png' + ONE, 0, ry)
        p = c + u * s * (L / 2 + .06)
        box(p[0], GROUND + eave, p[1], .02, W, rise, '殼牌_山牆.png' + ONE, 0, ry)
    tilt = math.atan2(rise, W / 2); slope = (W / 2 + over) / math.cos(tilt)
    for s in (-1, 1):                                                      # 兩片斜屋面,從屋脊往外斜
        m = c + v * s * slope / 2 * math.cos(tilt)
        box(m[0], GROUND + eave + rise - slope / 2 * math.sin(tilt) + .02, m[1], L + 2 * over, slope, .12,
            '殼牌_屋頂.png 0 0 0 2 %d 3' % (4 * round(L / 6)), -s * math.degrees(tilt), ry)
    box(c[0], GROUND + eave + rise + .02, c[1], L + 2 * over, .5, .16, '暗紅鋼.png' + ONE, 0, ry)


def scene():
    warehouse('舊潤滑油倉庫', (7178.4, 11095.5), (30.5, -8.1), (-4.5, -16.6), 4.8, 3.7, 6)
    warehouse('舊煤油桶倉庫', (7170.8, 11066.8), (30.6, -8.0), (-4.5, -16.9), 4.8, 3.7, 6)
    warehouse('前殼牌製罐工廠', (7170.7, 11096.9), (-7.3, -28.9), (-10.8, 2.7), 5.2, 2.6, 6)
    warehouse('倉庫北側附屋', (7198.1, 11065.0), (8.8, -2.3), (-1.3, -5.0), 3., 1.1, 2, .25)
    out.append('#公廁')
    box(7210.2, GROUND, 11042., 12.5, 6.1, 3.2, '紅磚.png 0 0 0 2 8 3', 0, 14.4)
    box(7210.2, GROUND + 3.2, 11042., 13.1, 6.7, .3, '屋頂.png 0 0 0 2 8 3', 0, 14.4)
    out.append('#2500 噸油槽遺址(圓形基座)')
    x, z = 7110.2 - ORIGIN[0], 11046. - ORIGIN[1]
    out.append('cylinder %.2f %.2f %.2f 0 0 0 8.40 0.70 沿線/混凝土長面.jpg 0 0 0 0 6 6' % (x, GROUND, z))
    for k in range(20):                                                    # 殘存的環牆,缺口朝軌道
        a = 2 * math.pi * (k + .5) / 20
        if k in (5, 6, 7, 13): continue
        box(7110.2 + 8.1 * math.cos(a), GROUND + .7, 11046. + 8.1 * math.sin(a), 2.6, .35, (1.5, 1.1, 1.8, .8)[k % 4],
            '混凝土長面.jpg 0.%d 0.3 0 2 0.6 0.4' % (k % 10), 0, 90 - math.degrees(a))
    out.append('#亞細亞支線遺址')
    line = [(7146.7, 11077.7), (7139.5, 11056.8), (7131.9, 11034.6)]
    for (x0, z0), (x1, z1) in zip(line, line[1:]):
        n = np.hypot(x1 - x0, z1 - z0); dx, dz = (x1 - x0) / n, (z1 - z0) / n; ry = math.degrees(math.atan2(dx, dz))
        for s in (-.53, .53): box((x0 + x1) / 2 + s * dz, GROUND + .1, (z0 + z1) / 2 - s * dx, .07, n, .13, '鋼軌灰.png' + ONE, 0, ry)
        for m in np.arange(.4, n, .9): box(x0 + dx * m, GROUND, z0 + dz * m, 2., .22, .12, '舊站房木牆.png 0 0 0 2 0.5 0.3', 0, ry)
    out.append('#樹(位置是示意)')
    for x, z, h in ((7152, 11062, 8), (7147, 11046, 9), (7160, 11043, 8.5), (7212, 11067, 8), (7215, 11082, 9)):
        out.append('tree %.2f %.2f %.2f %.1f 沿線/樹_闊葉.png' % (x - ORIGIN[0], GROUND - .05, z - ORIGIN[1], h))
    with open('淡水殼牌倉庫.txt', 'w', encoding='utf-8', newline='\n') as f:
        f.write('#淡水殼牌倉庫(淡水文化園區;獨立子場景,原點在園區中央,方位同世界座標)\n'
                '#由 tools/scene_gen/shell.py 產生;平面取自 OSM(© OpenStreetMap contributors,ODbL),高度、門窗與樹是示意\n' + '\n'.join(out) + '\n')
    print('淡水殼牌倉庫.txt', len(out))


textures()
if '--tex' not in sys.argv:
    scene()
