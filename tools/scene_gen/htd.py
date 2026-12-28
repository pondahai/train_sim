"""紅樹林淡水_軌旁.txt:紅樹林站到淡水站之間的路塹、擋土牆、跨軌道路橋、開闊段與兩側圍籬,以及小丘高度格檔。

依車窗影片(河側 2024 年 10 月、靠山側 2026 年 9 月)。自行車道與中正東路 42 巷的平面位置取自 htd.json(OSM)。
影片畫面換算成里程約有數十公尺誤差;牆高、小丘形狀、路橋兩端的坡道、停車與樹是示意。軌道線形不變。
要在 ter.py、zyp.py(共用汽車與圍籬貼圖)之後、near.py 之前執行;會刪掉 軌旁_北投至淡水.txt 裡同範圍的樹。
參數 --tex 只重畫貼圖。
"""
exec(open(__file__.replace('htd.py', 'sc.py'), encoding='utf-8').read())
sys.path.insert(0, SP)
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
from ground import G

OUT = '紅樹林淡水_軌旁.txt'
HEIGHTS = '地形_淡水小丘_高度.txt'
SIDE = '軌旁_北投至淡水.txt'
T = 'textures/沿線/'
IMPORT = '25.0657556 121.5181223'
FLOOR = -.4                                      # 平地高度
CELL = 1.5
GAP = 3.2                                        # 圍籬與牆面離外側軌道中心的距離
START, OPEN0, OPEN1, END = 7700, 8130, 8372, 9345
# 牆頂(或坡頂)高度:(往淡水軌里程, 高度)
LEFT = [(8984, -.4), (8990, .6), (9030, 3.9), (9150, 3.9), (9192, 2.3), (9232, 2.3), (9335, 4.6), (9372, -.4)]
RIGHT = [(8180, -.4), (8190, 2.9), (8262, 2.9), (8285, 2.2), (8340, 2.0), (8352, -.4), (8386, -.4), (8394, 2.0), (8436, 1.8), (8450, -.4),
         (8946, -.4), (8952, .6), (8978, 3.9), (9160, 3.9), (9200, 5.0), (9345, 5.3), (9362, -.4)]
WALLS = {1: [(8990, 9345)], -1: [(8186, 8266), (8952, 9345)]}
BLUE = (8475, 8740)                              # 靠山側的藍色隔板
BRIDGE = 9184                                    # 42 巷跨越處
DECK = 6.55
rng = np.random.default_rng(47)

out, back = F['out'], F['in']
out_tree, back_tree = cKDTree(out[:, [0, 2]]), cKDTree(back[:, [0, 2]])


def at(s, lateral):
    j = min(max(np.searchsorted(out[:, 6], s, 'right') - 1, 0), len(out) - 1)
    h, r = out[j, 3], s - out[j, 6]
    return np.array((out[j, 0] + math.cos(h) * r + lateral * math.sin(h), out[j, 2] + math.sin(h) * r - lateral * math.cos(h)))


def rail(s):
    return float(np.interp(s, out[:, 6], out[:, 1]))


_s = np.arange(START - 20, 9700, 5.)
_gap = []
for _v in _s:
    _p = at(_v, 0)
    _q = back[back_tree.query(_p)[1], [0, 2]]
    _gap.append(math.dist(_p, _q))


def edge(side, s):
    """外側軌道中心加 GAP:圍籬、牆面的側移"""
    return float(np.interp(s, _s, _gap)) + GAP if side > 0 else -GAP


def top(side, s):
    return np.interp(s, *zip(*(LEFT if side > 0 else RIGHT)))


def ease(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Obstacles:
    """道路與房屋:小丘在碰到它們之前降回平地"""
    def __init__(self):
        rows = []
        for name in ('道路_北投至淡水.txt', '房屋_北投至淡水.txt'):
            for line in open(name, encoding='utf-8'):
                w = line.split()
                if not w or w[0] != 'building' or float(w[2]) > 8 or float(w[7]) < 1.5:
                    continue
                s, l = rel((float(w[1]), float(w[3])))
                if START - 50 < s < 9500 and abs(l) < 90:
                    rows.append([float(w[1]), float(w[3]), math.radians(float(w[5])), float(w[7]) / 2, float(w[8]) / 2])
        self.b = np.array(rows)

    def distance(self, p):
        dx, dz = p[0] - self.b[:, 0], p[1] - self.b[:, 1]
        c, s = np.cos(self.b[:, 2]), np.sin(self.b[:, 2])
        u = np.maximum(np.abs(dx * c - dz * s) - self.b[:, 3], 0)
        v = np.maximum(np.abs(dx * s + dz * c) - self.b[:, 4], 0)
        return float(np.hypot(u, v).min())


def hill(p):
    """小丘高度;不在小丘範圍時返回 None"""
    p = np.asarray(p, float)
    d, j = out_tree.query(p)
    if d > 60:
        return None
    h = out[j, 3]
    dx, dz = p[0] - out[j, 0], p[1] - out[j, 2]
    s = out[j, 6] + dx * math.cos(h) + dz * math.sin(h)
    l = dx * math.sin(h) - dz * math.cos(h)
    side = 1 if l > 0 else -1
    away = (l - edge(side, s)) * side - .5
    crest = float(top(side, s))
    if away < 0 or crest <= FLOOR + .01:
        return None
    walled = any(a <= s <= b for a, b in WALLS[side])
    if side > 0:
        bump = 1.2 * ease(s, 9010, 9050) + 2.2 * ease(s, 9170, 9215) - 3.4 * ease(s, 9320, 9365)
        fall = 1 - ease(away, 11, 30)
        level = (crest - FLOOR + bump * ease(away, 1, 10)) * fall
    else:
        if away > 16:
            return None
        free = min(max(obstacles.distance(p) - .6, 0), 16 - away)
        t = max(away - 1.5, 0)
        level = (crest - FLOOR) * (1 - ease(t / (t + free + 1e-6), 0, 1))
        if not walled:
            level *= ease(away, -.5, 3.5)
    level += FLOOR - .1
    return level if level > FLOOR - .05 else None


def surface(p):
    """地面、既有山坡、小丘三者最高的一個"""
    h = hill(p)
    return max(FLOOR, float(G(p)[0]) - .5, h if h is not None else -9)


def box(p, q, yp, yq, w, h, tex, uv, extra=.14):
    """p、q 是兩端平面位置,yp、yq 是兩端的底面高度"""
    m, d = (p + q) / 2, q - p
    flat = math.hypot(*d)
    return 'building %.2f %.3f %.2f %.2f %.2f 0 %g %.2f %g 沿線/%s %s' % (
        m[0], (yp + yq) / 2, m[1], math.degrees(math.atan2(yq - yp, flat)), math.degrees(math.atan2(*d)), w, math.hypot(flat, yq - yp) + extra, h, tex, uv(flat))


mesh_uv = lambda n: '0 0 0 2 %.2f 3' % (4 * max(1, round(n / 2.5)))         # 每段剛好整數格,柱子才不會重複
wall_uv = lambda n: '%.2f 0 0 2 %.2f 3' % (rng.random(), 4 * n / 8)
grass_uv = lambda n: '%.2f %.2f 0 2 1.5 %.2f' % (*rng.random(2), n / 4)
bush_uv = lambda n: '%.2f 0 0 2 %.2f 3' % (rng.random(), n / 2)


def pieces(a, b, step=10.):
    n = max(1, round((b - a) / step))
    v = np.linspace(a, b, n + 1)
    return list(zip(v, v[1:]))


def textures():
    g = Image.new('RGB', (512, 256), (30, 92, 176))
    d = ImageDraw.Draw(g)
    for x in range(0, 512, 16):
        d.line((x, 0, x, 255), fill=(24, 80, 158), width=3)
    for x in range(0, 512, 128):
        d.rectangle((x, 0, x + 5, 255), fill=(150, 168, 190))
    for y in (0, 122, 246):
        d.rectangle((0, y, 511, y + 9), fill=(62, 124, 200))
    g.save(T + '藍色隔板.png')


def write_hill():
    points = [at(s, l) for s in np.arange(8170, 9380, 5) for l in (-24, 45)]
    low = np.floor(np.min(points, 0) / CELL) * CELL
    n = np.ceil((np.max(points, 0) - low) / CELL).astype(int) + 1
    rows = []
    for k in range(n[1]):
        row = []
        for i in range(n[0]):
            h = hill(low + np.array((i, k)) * CELL)
            row.append('-' if h is None else '%.2f' % h)
        rows.append(' '.join(row))
    open(HEIGHTS, 'w', encoding='utf-8', newline='\n').write('#淡水站前小丘與路旁土坡的高度(公尺),由 tools/scene_gen/htd.py 產生;形狀為示意,- 表示不畫\n%g\n' % CELL + '\n'.join(rows) + '\n')
    return 'terrain %s %.2f 0 %.2f 沿線/草地.png 24' % (HEIGHTS, *low)


def build():
    lines = ['#紅樹林站到淡水站的路塹、擋土牆、路橋、開闊段與圍籬(世界座標子場景),由 tools/scene_gen/htd.py 產生;依車窗影片,位置與高度為示意',
             '#資料來源: 自行車道與 42 巷 © OpenStreetMap contributors (ODbL)', '#小丘', write_hill()]
    walls, caps, fences, weeds, bushes, panels = [], [], [], [], [], []
    for side in (1, -1):
        for a, b in pieces(START, END, 8.):
            m = (a + b) / 2
            pa, pb = at(a, edge(side, a)), at(b, edge(side, b))
            ta, tb = float(top(side, a)), float(top(side, b))
            shift = lambda s, k: at(s, edge(side, s) + side * k)
            if any(u <= m <= v for u, v in WALLS[side]):
                walls.append(box(shift(a, .25), shift(b, .25), ta - 5.85, tb - 5.85, .5, 6., '混凝土長面.jpg', wall_uv))
                caps.append(box(shift(a, 1.6), shift(b, 1.6), ta - .55, tb - .55, 2.4, .5, '草地.png', grass_uv))
                if max(abs(ta - tb), 0) < 2.5:
                    fences.append(box(shift(a, .3), shift(b, .3), ta + .1, tb + .1, .03, 2., '網狀圍籬.png', mesh_uv))
                bushes.append(box(shift(a, 1.8), shift(b, 1.8), ta - .1, tb - .1, .05, rng.uniform(.8, 1.6), '灌木帶.png', bush_uv))
                continue
            if side > 0 and OPEN0 <= m <= OPEN1:              # 開闊段:矮水泥牆加圍籬
                walls.append(box(pa, pb, -.9, -.9, .3, 1.65, '混凝土長面.jpg', wall_uv))
                fences.append(box(pa, pb, .72, .72, .03, 1.7, '網狀圍籬.png', mesh_uv))
                continue
            if side < 0 and BLUE[0] <= m <= BLUE[1]:
                panels.append(box(pa, pb, -.45, -.45, .08, 2.3, '藍色隔板.png', lambda n: '0 0 0 2 %.2f 3' % n))
            else:
                fences.append(box(pa, pb, -.45, -.45, .03, 2.6 if side > 0 else 2.2, '網狀圍籬.png', mesh_uv))
            if rng.random() < .7:
                weeds.append(box(shift(a, -.5), shift(b, -.5), -.45, -.45, .05, rng.uniform(.3, .55), '灌木帶.png', bush_uv))
            if side < 0 and 8270 < m < 8450:              # 路旁草坡:用高灌木擋住後面的馬路
                bushes += [box(shift(a, k), shift(b, k), -.45, -.45, .05, rng.uniform(h, h + .6), '灌木帶.png', bush_uv) for k, h in ((.5, 1.9), (1., 2.6))]
            elif rng.random() < .4 and top(side, m) < 0:
                bushes.append(box(shift(a, 1.), shift(b, 1.), -.45, -.45, .05, rng.uniform(.8, 1.5), '灌木帶.png', bush_uv))
    # 靠山側路塹之後、高架上的藍黃隔音牆
    sound = [box(at(a, -2.28), at(b, -2.28), rail(a) - .1, rail(b) - .1, .1, 2.2, '隔音牆_藍黃.png', lambda n: '0 0 0 2 %.2f 3' % n) for a, b in pieces(9350, 9470, 12.)]
    for title, group in (('擋土牆與矮牆', walls), ('牆頂草地', caps), ('網狀圍籬', fences), ('藍色隔板', panels), ('藍黃隔音牆', sound), ('雜草', weeds), ('灌木', bushes)):
        lines += ['#' + title] + group

    # 自行車道:沿地面或小丘表面
    lines.append('#自行車道')
    ways = json.load(open(SP + '/htd.json', encoding='utf-8'))['ways']
    path = []
    for way in ways:
        if way['name'] != '金色水岸自行車道':
            continue
        p = [np.array(W(*q)) for q in way['points']]
        for a, b in zip(p, p[1:]):
            n = max(1, math.ceil(math.dist(a, b) / 8))
            for i in range(n):
                u, v = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                s, l = rel((u + v) / 2)
                if not (START + 10 < s < 9420 and edge(1, s) + 2.2 < l < 32) or obstacles.distance((u + v) / 2) < 1.5:
                    continue
                path.append((u + v) / 2)
                lines.append(box(u, v, surface(u) - .2, surface(v) - .2, 2.6, .32, '廣場磚.png', lambda k: '0 0 0 2 2 %.2f' % (k * .75), .4))
    path = cKDTree(np.array(path))

    # 42 巷路橋:橋面跨過兩側擋土牆,兩端以坡道降到地面
    lines.append('#中正東路42巷路橋')
    l0, l1 = -8.2, edge(1, BRIDGE) + 4.
    lines.append(box(at(BRIDGE, l0), at(BRIDGE, l1), DECK - .8, DECK - .8, 5.4, .8, '混凝土長面.jpg', wall_uv, 0))
    lines.append(box(at(BRIDGE, l0), at(BRIDGE, l1), DECK, DECK, 4.6, .03, '巷道.png', lambda n: '0 0 0 2 4 %.2f' % (n / 3), 0))
    for k in (-2.6, 2.6):
        lines.append(box(at(BRIDGE + k, l0), at(BRIDGE + k, l1), DECK, DECK, .2, 1., '混凝土長面.jpg', wall_uv, 0))
    ramps = [[(9184, -8.2, DECK), (9181, -10.6, DECK), (9172, -11.4, 5.9), (9150, -11.6, 4.3), (9128, -11.8, 2.6), (9106, -12.2, 1.), (9096, -14.5, .45), (9088, -17.5, .36), (9075, -20.5, .33)],
             [(9184, l1, DECK), (9187, l1 + 6, DECK - .5), (9196, l1 + 11, DECK - 1.4), (9212, l1 + 15, DECK - 3.), (9228, l1 + 18, 1.7), (9242, l1 + 21, .2), (9250, l1 + 24, -.2)]]
    for ramp in ramps:
        for (s, l, y), (s2, l2, y2) in zip(ramp, ramp[1:]):
            u, v = at(s, l), at(s2, l2)
            lines.append(box(u, v, y - 5., y2 - 5., 4.6, 5., '混凝土長面.jpg', wall_uv, .5))
            lines.append(box(u, v, y, y2, 4.2, .04, '巷道.png', lambda n: '0 0 0 2 4 %.2f' % (n / 3), .5))
    ramp_points = cKDTree(np.array([at(s + (s2 - s) * t, l + (l2 - l) * t) for r in ramps for (s, l, _), (s2, l2, _) in zip(r, r[1:]) for t in (0, .25, .5, .75)]))

    # 河側的空地停車與矮房
    lines.append('#空地停車與矮房')
    lines.append(box(at(8596, 20.5), at(8650, 20.5), -.65, -.65, 8., .4, '柏油.png', lambda n: '0 0 0 2 5 %.1f' % (n / 2)))
    lines.append(box(at(8566, 21), at(8580, 21), -.45, -.45, 6.5, 3.4, '廠房牆.png', lambda n: '0 0 0 2 10 3'))
    lines.append(box(at(8565.5, 21), at(8580.5, 21), 2.95, 2.95, 7.3, .25, '屋頂浪板.png', lambda n: '0 0 0 2 6 9'))
    cars = {}
    for l, first in ((18.6, 8600), (22.4, 8603)):
        for s in np.arange(first, 8645, 6.2):
            if rng.random() < .8:
                p, d = at(s, l), at(s + 1, l) - at(s, l)
                ry = math.degrees(math.atan2(*d)) + rng.uniform(-3, 3)
                name = ('白', '銀', '灰', '黑')[rng.integers(4)]
                cars.setdefault('a' + name, []).append('flexroof %.2f -.25 %.2f 0 %.1f 0 1.78 4.4 1.66 4.24 .86 0 0 沿線/汽車_%s.png' % (*p, ry, name))
                cars.setdefault('b' + name, []).append('flexroof %.2f .61 %.2f 0 %.1f 0 1.6 2.8 1.24 1.6 .56 0 0 沿線/汽車_%s_車頂.png' % (*p, ry, name))
    for name in sorted(cars):
        lines += cars[name]

    # 樹:路旁成排、丘上濃密
    lot = lambda s, l: 8560 < s < 8656 and 15 < l < 26
    trees = {}
    for a, b, near, far, step, low, high in ((7745, 8110, 5.5, 20, 6., 6, 9.5), (8385, 8550, 6, 20, 6.5, 6, 9), (8665, 8985, 5.5, 19, 6.5, 6, 9.5),
                                              (9005, 9172, 4, 22, 5.5, 5, 8), (9196, 9340, 2.5, 26, 4.2, 4.5, 8)):
        for s in np.arange(a, b, step):
            for k in np.arange(near, far, step):
                v = s + rng.uniform(-.4, .4) * step
                l = edge(1, v) + k + rng.uniform(-.4, .4) * step
                p = at(v, l)
                if lot(v, l) or path.query(p)[0] < 3.6 or ramp_points.query(p)[0] < 4.5 or obstacles.distance(p) < 2 or rng.random() < .2:
                    continue
                name = ('樹_平原深.png', '樹_平原淺.png', '樹_闊葉.png')[rng.choice(3, p=(.45, .3, .25))]
                trees.setdefault(name, []).append('tree %.1f %.2f %.1f %.1f 沿線/%s' % (p[0], surface(p) - .15, p[1], rng.uniform(low, high), name))
    for s in np.arange(9194, 9342, 2.4):             # 小丘腳的灌叢
        p = at(s, edge(1, s) + rng.uniform(1.8, 3.))
        trees.setdefault('樹_平原灌叢.png', []).append('tree %.1f %.2f %.1f %.1f 沿線/樹_平原灌叢.png' % (p[0], surface(p) - .15, p[1], rng.uniform(2.2, 3.6)))
    for a, b in ((8480, 8740), (8960, 9340)):          # 靠山側隔板與擋土牆後
        for s in np.arange(a, b, 9):
            p = at(s + rng.uniform(-3, 3), -GAP - rng.uniform(2.6, 5.))
            if obstacles.distance(p) > 1.5 and ramp_points.query(p)[0] > 4.5:
                trees.setdefault('樹_闊葉.png', []).append('tree %.1f %.2f %.1f %.1f 沿線/樹_闊葉.png' % (p[0], surface(p) - .15, p[1], rng.uniform(4, 6.5)))
    lines.append('#樹')
    for name in sorted(trees):
        lines += trees[name]
    open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')

    raw = open(SIDE, 'rb').read().decode('utf-8')
    kept, gone = [], 0
    for line in raw.split('\n'):
        w = line.split()
        if w and w[0] == 'tree' and '闊葉' in line:
            s, l = rel((float(w[1]), float(w[3])))
            if (8120 < s < 8380 and 0 < l < 30) or (8945 < s < 9385 and -20 < l < 36) or (8180 < s < 8455 and -13 < l < 0) or (l > 0 and lot(s, l)):
                gone += 1
                continue
        kept.append(line)
    open(SIDE, 'wb').write('\n'.join(kept).encode('utf-8'))
    scene = open('scene.txt', 'rb').read()
    if ('import ' + OUT).encode() not in scene:
        key = ('import ' + SIDE + ' ' + IMPORT).encode()
        assert scene.count(key) == 1
        end = b'\r\n' if b'\r\n' in scene else b'\n'
        open('scene.txt', 'wb').write(scene.replace(key, key + end + ('import %s %s' % (OUT, IMPORT)).encode()))
    print('牆', len(walls), '圍籬', len(fences), '隔板', len(panels), '樹', sum(map(len, trees.values())), '刪去的樹', gone, '行數', len(lines))


if __name__ == '__main__':
    textures()
    if '--tex' not in sys.argv:
        obstacles = Obstacles()
        build()
