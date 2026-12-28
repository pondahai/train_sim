"""關渡平原.txt:北投站到關渡站之間,平原側(往淡水方向左側)的樹林與溪溝。

範圍取自 gdp.json(OSM),只做在現有地面(離軌道約 330 公尺)以內;樹種、樹高與溝寬是示意。
會避開軌道、機廠、道路與房屋,所以要在其他檔案都產生之後才執行。參數 --tex 只重畫貼圖。
"""
exec(open(__file__.replace('gdp.py', 'sc.py'), encoding='utf-8').read())
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree

OUT = '關渡平原.txt'
T = 'textures/沿線/'
FROM, TO = 150, 3600            # 往淡水軌的里程範圍(公尺)
CLEAR = 13                      # 樹離軌道中心的最小距離
rng = np.random.default_rng(23)


def draw_tree(name, dark, light, blobs):
    """blobs:(中心 x, 中心 y, 半徑 x, 半徑 y),由後往前疊的樹冠團"""
    r = np.random.default_rng(len(name) + blobs[0][0])
    image = Image.new('RGBA', (256, 384), (*dark, 0))
    d = ImageDraw.Draw(image)
    d.polygon([(118, 384), (124, 200), (133, 200), (139, 384)], fill=(84, 72, 56, 255))
    for cx, cy, rx, ry in blobs:
        for _ in range(170):
            a, q = r.uniform(0, 6.283), r.uniform() ** .5
            u, v = q * math.cos(a), q * math.sin(a)
            t = min(max((1 - v) / 2 * .8 + (1 - cy / 384) * .3, 0), 1)
            c = (np.array(dark) * (1 - t) + np.array(light) * t) * r.uniform(.82, 1.12)
            for _ in range(6):
                x, y, s = cx + u * rx + r.normal(0, 7), cy + v * ry + r.normal(0, 6), r.uniform(3, 7)
                d.ellipse((x - s, y - s * .8, x + s, y + s * .8), fill=(*np.clip(c * r.uniform(.9, 1.1), 0, 255).astype(int), 255))
    pixels = np.array(image)
    pixels[:3, :, 3] = pixels[-3:, :, 3] = 0       # 上下緣留空,重複貼圖時樹幹才不會滲到樹頂
    Image.fromarray(pixels).save(T + name)


def textures():
    draw_tree('樹_平原深.png', (34, 54, 28), (84, 116, 54), [(128, 130, 92, 100), (72, 200, 58, 70), (186, 196, 58, 74), (128, 238, 84, 58)])
    draw_tree('樹_平原淺.png', (48, 70, 34), (124, 148, 72), [(140, 104, 74, 84), (84, 176, 66, 70), (184, 184, 56, 64), (126, 238, 72, 48)])
    draw_tree('樹_平原灌叢.png', (38, 58, 28), (100, 126, 58), [(70, 250, 62, 90), (186, 240, 62, 96), (128, 290, 110, 84)])


def rings(item):
    done = []
    parts = [[W(*p) for p in way] for role, way in item['ways'] if role != 'inner']
    while parts:
        ring = parts.pop(0)
        joined = True
        while joined and math.dist(ring[0], ring[-1]) > .5:
            joined = False
            for i, part in enumerate(parts):
                for candidate in (part, part[::-1]):
                    if math.dist(candidate[0], ring[-1]) < .5:
                        ring = ring + candidate[1:]
                        parts.pop(i)
                        joined = True
                        break
                if joined:
                    break
        done.append(ring)
    return done + [[W(*p) for p in way] for role, way in item['ways'] if role == 'inner']


def inside(points, ring_list):
    result = np.zeros(len(points), bool)
    x, z = points.T
    for ring in ring_list:
        a = np.array(ring)
        for (x0, z0), (x1, z1) in zip(a, np.roll(a, -1, 0)):
            if z0 != z1:
                result ^= ((z0 > z) != (z1 > z)) & (x < (x1 - x0) * (z - z0) / (z1 - z0) + x0)
    return result


def along(ring, step):
    out = []
    for a, b in zip(ring, ring[1:]):
        a, b = np.array(a), np.array(b)
        n = max(1, round(math.dist(a, b) / step))
        out += [a + (b - a) * i / n for i in range(n)]
    return out


def build():
    import scene_cli
    old = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
    open(OUT, 'w').close()                       # 避讓時不可把自己上次的結果算進去
    try:
        scene, _ = scene_cli.parse('scene.txt')
    except BaseException:
        open(OUT, 'w', encoding='utf-8').write(old)
        raise
    track = np.vstack([F['out'], F['in']])[:, [0, 2]]
    near_track = cKDTree(track)
    line = F['out']
    line_tree = cKDTree(line[:, [0, 2]])

    B = np.array([d[1:10] for _, d in scene.buildings], float)
    B = B[(B[:, 0] > 1900) & (B[:, 0] < 5700) & (B[:, 2] > 6000) & (B[:, 2] < 8300)]
    top = B[:, 1] + B[:, 8]
    is_ground = (np.abs(top + .4) < .02) & (B[:, 6] >= 40) & (B[:, 7] >= 40)
    ground = B[is_ground]
    solid = B[~is_ground & (top > -.39) & (B[:, 1] < 4)]
    reach = np.hypot(solid[:, 6], solid[:, 7]) / 2
    cos, sin = np.cos(np.radians(solid[:, 4])), np.sin(np.radians(solid[:, 4]))
    planted = np.array([d[1:4] for _, d in scene.trees], float)[:, [0, 2]]
    planted = cKDTree(planted)

    def plain(p):
        """在平原側、里程範圍內、腳下有地面"""
        j = line_tree.query(p)[1]
        h = line[j, 3]
        side = (p[:, 0] - line[j, 0]) * np.sin(h) - (p[:, 1] - line[j, 2]) * np.cos(h)
        ok = (side > 0) & (line[j, 6] > FROM) & (line[j, 6] < TO)
        for i in np.flatnonzero(ok):
            ok[i] = ((np.abs(ground[:, 0] - p[i, 0]) < ground[:, 6] / 2) & (np.abs(ground[:, 2] - p[i, 1]) < ground[:, 7] / 2)).any()
        return ok

    def blocked(p, margin):
        out = np.zeros(len(p), bool)
        for i, (x, z) in enumerate(p):
            a, b = x - solid[:, 0], z - solid[:, 2]
            k = np.flatnonzero(np.hypot(a, b) < reach + margin)
            u, v = a[k] * cos[k] - b[k] * sin[k], a[k] * sin[k] + b[k] * cos[k]
            out[i] = ((np.abs(u) < solid[k, 6] / 2 + margin) & (np.abs(v) < solid[k, 7] / 2 + margin)).any()
        return out

    items = json.load(open(SP + '/gdp.json', encoding='utf-8'))['items']
    lines = ['#關渡平原(世界座標子場景):平原側的樹林與溪溝,範圍依 OSM;樹種、樹高與溝寬為示意',
             '#資料來源: © OpenStreetMap contributors (ODbL)']

    # 溪溝:先做,樹再避開水面
    width = {'river': 9., 'canal': 3., 'drain': 1.8, 'stream': 2., 'ditch': 1.5}
    water, banks, wet = [], [], []
    for item in items:
        if item['kind'] not in width or item['tunnel'] or item['covered']:
            continue
        w = width[item['kind']]
        for _, way in item['ways']:
            p = [np.array(W(*q)) for q in way]
            for a, b in zip(p, p[1:]):
                n = max(1, math.ceil(math.dist(a, b) / 12))
                for i in range(n):
                    s, e = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                    length, middle = math.dist(s, e), (s + e) / 2
                    if length < .3:
                        continue
                    direction = (e - s) / length
                    normal = np.array((direction[1], -direction[0]))
                    test = np.array([s + (e - s) * t + normal * k * w / 2 for t in (0, .25, .5, .75, 1) for k in (-1, 0, 1)])
                    if not plain(test).all() or near_track.query(test)[0].min() < 6 or blocked(test, .3).any():
                        continue
                    ry = math.degrees(math.atan2(direction[0], direction[1]))
                    wet.append(np.r_[middle, w / 2 + length / 2])
                    water.append('building %.2f -.8 %.2f 0 %.2f 0 %g %.2f .5 沿線/河水.png %.2f %.2f 0 2 %.2f %.2f' % (*middle, ry, w, length + .3, *rng.random(2), w / 4, length / 4))
                    if item['kind'] != 'river':
                        continue
                    for k in (-1, 1):            # 溪岸矮堤
                        c = middle + normal * k * (w / 2 + .9)
                        if not blocked(np.array([c + direction * t for t in (-length / 2, 0, length / 2)]), .9).any():
                            banks.append('building %.2f -.8 %.2f 0 %.2f 0 1.8 %.2f 1.1 沿線/草地.png %.2f %.2f 0 2 .5 %.2f' % (*c, ry, length + .5, *rng.random(2), length / 6))
    lines += ['#溪溝水面'] + water + ['#溪岸'] + banks

    # 池塘:以 3 公尺寬的長條近似輪廓
    ponds = []
    for item in items:
        if item['kind'] != 'water' or item['water'] == 'river':
            continue
        shape = rings(item)
        a = np.vstack([np.array(r) for r in shape])
        (x0, z0), (x1, z1) = a.min(0), a.max(0)
        if (x1 - x0) * (z1 - z0) > 60000:
            continue
        for z in np.arange(z0 + 1.5, z1, 3):
            xs = np.arange(x0 + .5, x1, 1.)
            if not len(xs):
                continue
            q = np.c_[xs, np.full(len(xs), z)]
            ok = inside(q, shape)
            if not ok.any() or not plain(q[ok][[0, -1]]).all():
                continue
            ok &= ~blocked(q, .2)
            edge = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0]))
            for i, j in zip(edge[::2], edge[1::2]):
                if j - i >= 2:
                    c = (xs[i] + xs[j - 1]) / 2
                    ponds.append('building %.2f -.8 %.2f 0 0 0 %d 3.05 .5 沿線/河水.png %.2f %.2f 0 2 %.2f .75' % (c, z, j - i, 0, (z / 12) % 1, (j - i) / 4))
                    wet += [np.array((x, z, 2.5)) for x in np.arange(xs[i], xs[j - 1] + 1, 3)]
    lines += ['#池塘'] + ponds

    # 樹林:外緣密,內部疏;外緣再種一排灌叢遮住樹幹之間的空隙
    big, low = [], []
    for item in items:
        if item['kind'] not in ('wood', 'forest', 'orchard'):
            continue
        shape = rings(item)
        a = np.vstack([np.array(r) for r in shape])
        (x0, z0), (x1, z1) = a.min(0), a.max(0)
        if x1 < 1900 or x0 > 5700 or z0 > 8300 or z1 < 6000:
            continue
        orchard = item['kind'] == 'orchard'
        boundary = cKDTree(np.array([p for r in shape for p in along(r + r[:1], 2.)]))
        for step, first, last in ((5., 1.5, 16.), (9., 16., 1e9)):
            gx, gz = np.meshgrid(np.arange(x0, x1, step), np.arange(z0, z1, step))
            p = np.c_[gx.ravel(), gz.ravel()] + rng.uniform(-.38, .38, (gx.size, 2)) * step
            p = p[inside(p, shape)] if len(p) else p
            if len(p):
                q = boundary.query(p)[0]
                for point in p[(q >= first) & (q < last)]:
                    big.append((*point, rng.uniform(3.5, 5.5) if orchard else rng.uniform(6.5, 11.5)))
        if not orchard:
            low += [(*(point + rng.normal(0, .6, 2)), rng.uniform(2.6, 4.2)) for r in shape for point in along(r + r[:1], 2.6)]
    wet = np.array(wet)

    def keep(points, margin):
        p = np.array(points)
        ok = plain(p[:, :2]) & (near_track.query(p[:, :2])[0] > CLEAR) & (planted.query(p[:, :2])[0] > 2.5)
        p = p[ok]
        p = p[~blocked(p[:, :2], margin)]
        dry = [np.hypot(wet[:, 0] - x, wet[:, 1] - z).min(initial=99) > 0 and (np.hypot(wet[:, 0] - x, wet[:, 1] - z) > wet[:, 2] * .8 + .5).all() for x, z, _ in p]
        return p[np.array(dry, bool)]

    big, low = keep(big, 2.4), keep(low, 1.2)
    pick = rng.random(len(big))
    for title, group, name in (('樹林(深)', big[pick < .55], '樹_平原深.png'), ('樹林(淺)', big[pick >= .55], '樹_平原淺.png'), ('林緣灌叢', low, '樹_平原灌叢.png')):
        lines.append('#' + title)
        lines += ['tree %.1f -.55 %.1f %.1f 沿線/%s' % (*p, name) for p in group]
    open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('水面', len(water), '溪岸', len(banks), '池塘', len(ponds), '樹', len(big), '灌叢', len(low))


if __name__ == '__main__':
    textures()
    if '--tex' not in sys.argv:
        build()
