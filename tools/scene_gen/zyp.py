"""忠義停車場.txt:忠義站前平原側的網狀圍籬、停車場、路燈與站前大樹。

依 2024 年 10 月車窗影片:機廠側線盡頭到車站之間是草坡,外側為頂端有刺線的網狀圍籬,再過去是停滿車的空地。
道路位置取自 OSM;車輛、路燈與樹的位置是示意。參數 --tex 只重畫貼圖。
要在 rds.py、sta.py、depot.py 之後執行,會刪掉 軌旁_北投至淡水.txt 裡停車場範圍與圍籬前草坡上的樹。
"""
exec(open(__file__.replace('zyp.py', 'sc.py'), encoding='utf-8').read())
from PIL import Image, ImageDraw

OUT = '忠義停車場.txt'
SIDE = '軌旁_北投至淡水.txt'
T = 'textures/沿線/'
TOP = -.25                                       # 停車場鋪面高度
FENCE = [(2519, 17.4), (2600, 16.6), (2612, 15.2), (2637.6, 14.2)]       # (往淡水軌里程, 側移)
LOT = (2522, 2600, 27.8)                         # 起、訖、靠道路側的側移
COLORS = {'白': (232, 232, 228), '銀': (168, 172, 176), '灰': (84, 90, 96), '黑': (34, 36, 40), '紅': (156, 32, 34), '黃': (236, 178, 28)}
rng = np.random.default_rng(31)


def car_texture(name, color):
    """flexroof 的展開圖:中列由左到右是左側、車頭、右側、車尾;下列第二格是頂面。左半張圖給車身,車窗另存一張"""
    dark = tuple(int(c * .72) for c in color)
    body = Image.new('RGBA', (1024, 768), (*color, 0))
    glass = Image.new('RGBA', (1024, 768), (*color, 255))
    d, g = ImageDraw.Draw(body), ImageDraw.Draw(glass)
    d.rectangle((256, 512, 511, 767), fill=color)
    for k in range(4):                           # 四面;下緣留空,只露出輪胎
        x = k * 256
        d.rectangle((x, 256, x + 255, 462), fill=color)
        d.rectangle((x, 420, x + 255, 462), fill=dark)
        if k % 2 == 0:                           # 側面
            for cx in (50, 205):
                d.ellipse((x + cx - 24, 370, x + cx + 24, 511), fill=(26, 26, 28))
                d.ellipse((x + cx - 13, 408, x + cx + 13, 476), fill=(150, 152, 156))
            d.line((x + 128, 262, x + 128, 418), fill=dark, width=2)
            front = x + 6 if k == 0 else x + 232
            back = x + 236 if k == 0 else x + 4
            d.rectangle((front, 300, front + 16, 330), fill=(240, 240, 226))
            d.rectangle((back, 296, back + 14, 336), fill=(170, 26, 24))
        else:
            for a in (16, 188):
                d.rectangle((x + a, 296, x + a + 50, 338), fill=(240, 240, 226) if k == 1 else (170, 26, 24))
                d.rectangle((x + (14 if a == 16 else 200), 462, x + (54 if a == 16 else 240), 511), fill=(26, 26, 28))
            d.rectangle((x + 92, 352, x + 164, 386), fill=(236, 236, 232))
        g.rectangle((x + 10, 276, x + 245, 500), fill=(40, 48, 56))
        if k % 2 == 0:
            for cx in (128, 60 if k else 196):
                g.rectangle((x + cx - 4, 276, x + cx + 4, 500), fill=color)
    body.save(T + '汽車_%s.png' % name)
    glass.save(T + '汽車_%s_車頂.png' % name)


def textures():
    for name, color in COLORS.items():
        car_texture(name, color)
    # 機車:只有左右兩側有圖
    g = Image.new('RGBA', (1024, 768), (40, 40, 44, 0))
    d = ImageDraw.Draw(g)
    for x, m in ((0, 0), (512, 1)):
        X = lambda v: x + (255 - v if m else v)
        P = lambda *q: [(X(a), b) for a, b in q]
        for c in (42, 212):
            d.ellipse((X(c) - 36, 420, X(c) + 36, 511), fill=(24, 24, 26, 255))
        d.polygon(P((30, 300), (58, 300), (84, 440), (130, 440), (150, 372), (246, 366), (236, 440), (170, 470), (70, 470)), fill=(70, 76, 90, 255))
        d.polygon(P((140, 350), (240, 340), (246, 368), (140, 376)), fill=(24, 24, 26, 255))
        d.polygon(P((34, 262), (44, 262), (60, 310), (44, 310)), fill=(30, 30, 32, 255))
    g.save(T + '機車.png')
    # 網狀圍籬:2.5 公尺一格,高 2.6 公尺;上緣為外斜支架與刺線
    n = 512
    g = Image.new('RGBA', (n, n), (186, 190, 190, 0))
    d = ImageDraw.Draw(g)
    line = (150, 156, 158, 255)
    for k in range(-n, 2 * n, 64):                # 網目放大、線加粗,遠看才不會變成雜點
        d.line((k, 80, k + n, 80 + n), fill=line, width=5)
        d.line((k, 80 + n, k + n, 80), fill=line, width=5)
    d.rectangle((0, 0, n, 79), fill=(186, 190, 190, 0))
    for y in (10, 34, 58):
        d.line((0, y, n, y), fill=line, width=5)
    for y in (80, 494):
        d.rectangle((0, y, n, y + 9), fill=(168, 173, 174, 255))
    d.rectangle((0, 4, 13, n), fill=(176, 180, 180, 255))
    pixels = np.array(g)
    pixels[:3, :, 3] = 0
    Image.fromarray(pixels).save(T + '網狀圍籬.png')


def at(s, lateral):
    f = F['out']
    j = min(max(np.searchsorted(f[:, 6], s, 'right') - 1, 0), len(f) - 1)
    h, r = f[j, 3], s - f[j, 6]
    return np.array((f[j, 0] + math.cos(h) * r + lateral * math.sin(h), f[j, 2] + math.sin(h) * r - lateral * math.cos(h)))


def box(p, q, y, w, h, tex, uv, extra=0.):
    m, d = (p + q) / 2, q - p
    return 'building %.2f %.2f %.2f 0 %.2f 0 %g %.2f %g 沿線/%s %s' % (m[0], y, m[1], math.degrees(math.atan2(*d)), w, math.hypot(*d) + extra, h, tex, uv)


def fence_at(s):
    return float(np.interp(s, *zip(*FENCE)))


def build():
    lines = ['#忠義停車場(世界座標子場景):忠義站前的網狀圍籬、停車場、路燈與大樹;車輛、路燈與樹的位置為示意',
             '#資料來源: 道路 © OpenStreetMap contributors (ODbL);景物依 2024 年車窗影片']
    s0, s1, edge = LOT
    lines.append('#鋪面')
    cuts = np.linspace(s0, s1, 8)
    for a, b in zip(cuts, cuts[1:]):
        inner = fence_at((a + b) / 2) + .5
        lines.append(box(at(a, (inner + edge) / 2), at(b, (inner + edge) / 2), TOP - .4, round(edge - inner, 2), .4, '柏油.png', '%.2f %.2f 0 2 %.2f %.2f' % (*rng.random(2), (edge - inner) / 1.5, (b - a) / 2), .1))

    lines.append('#網狀圍籬')
    a, end = FENCE[0][0], FENCE[-1][0]
    while a < end - .5:
        b = min(a + 5., end)
        lines.append(box(at(a, fence_at(a)), at(b, fence_at(b)), -.45, .03, 2.6, '網狀圍籬.png', '0 0 0 2 %.2f 3' % (4 * (b - a) / 2.5)))
        a = b

    roofs = {}
    names, share = list(COLORS), (.34, .22, .18, .16, .05, .05)
    count = 0
    for lateral, flip in ((19.6, 0), (22.3, 180), (26.3, 0)):
        s = s0 + rng.uniform(3, 5)
        while s < s1 - 4:
            if rng.random() < .9:
                van = rng.random() < .3
                l = rng.uniform(4.2, 4.7)
                p, q = at(s, lateral + rng.uniform(-.12, .12)), at(s + 1, lateral)
                d = at(s + 1, lateral) - at(s, lateral)
                ry = math.degrees(math.atan2(*d)) + flip + rng.uniform(-1.5, 1.5)
                name = names[rng.choice(len(names), p=share)]
                h = .95 if van else .86
                roofs.setdefault('汽車_%s.png' % name, []).append('flexroof %.2f %.2f %.2f 0 %.1f 0 1.78 %.2f 1.66 %.2f %.2f 0 0 沿線/汽車_%s.png' % (p[0], TOP, p[1], ry, l, l - .16, h, name))
                size = (1.62, l * .74, 1.36, l * .6, .78, -l * .1) if van else (1.6, l * .64, 1.24, l * .36, .56, -l * .05)
                shift = size[5]
                r = math.radians(ry)
                roofs.setdefault('汽車_%s_車頂.png' % name, []).append('flexroof %.2f %.2f %.2f 0 %.1f 0 %.2f %.2f %.2f %.2f %.2f 0 0 沿線/汽車_%s_車頂.png' % (p[0] + math.sin(r) * shift, TOP + h, p[1] + math.cos(r) * shift, ry, *size[:5], name))
                count += 1
            s += rng.uniform(5.3, 5.9)
    lines.append('#車輛')
    for name in sorted(roofs):
        lines += roofs[name]
    lines.append('#機車')
    for s in np.arange(2603, 2616, 1.):
        p = at(s, 24.4 + rng.uniform(-.1, .1))
        d = at(s + 1, 0) - at(s, 0)
        ry = math.degrees(math.atan2(*d)) + 60 + rng.uniform(-6, 6)
        lines.append('flexroof %.2f -.4 %.2f 0 %.1f 0 .4 1.75 .4 1.75 1.1 0 0 沿線/機車.png' % (*p, ry))

    lines.append('#路燈')
    for s in (2530, 2558, 2586, 2614):
        p, q = at(s, 25.), at(s, 27.2)
        lines.append('cylinder %.2f -.45 %.2f 0 0 0 .08 8.2 沿線/素面.png 0 0 0 2 1 4' % tuple(p))
        lines.append(box(p, q, 7.7, .12, .12, '素面.png', '0 0 0 2 1 1'))

    lines.append('#站前大樹')
    for s, lateral, h in ((2607, 20.5, 8.5), (2613, 18.8, 9.5), (2619, 21.6, 10.8), (2624, 18.2, 9.8), (2630, 20.4, 10.4), (2635, 17.6, 8.6)):
        lines.append('tree %.1f -.45 %.1f %.1f 沿線/樹_闊葉.png' % (*at(s, lateral), h))
    open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')

    raw = open(SIDE, 'rb').read().decode('utf-8')
    kept, gone = [], 0
    for line in raw.split('\n'):
        w = line.split()
        if w and w[0] == 'tree':
            s, lateral = rel((float(w[1]), float(w[3])))
            if FENCE[0][0] - 1 < s < end and 5 < lateral < edge + 1:
                gone += 1
                continue
        kept.append(line)
    open(SIDE, 'wb').write('\n'.join(kept).encode('utf-8'))
    print('車', count, '刪去的樹', gone, '行數', len(lines))


if __name__ == '__main__':
    textures()
    if '--tex' not in sys.argv:
        build()
