"""街景_濱海沙崙至淡水漁人碼頭.txt:藍海線兩旁的濱海路、沙崙段的淡海路、觀海路與中正路二段、巷道、自行車道、房屋、樹、路燈與車輛。

車道位置量自 2024 年正射影像(bc.py 的 LANES),巷道與有樓層的房屋來自 OSM,其餘房屋輪廓與樹林來自國土測繪中心。
沒有樓層資料的房屋依位置與面積估計,車輛、路燈、樹的位置是示意。先跑 bc.py、bc_bridge.py、bc_sta.py。
"""
import math

import numpy as np

import bc
import dh as green
from dh import PLAIN, SURFACE, WALL

line = bc.line
town = bc.load("dh_town", line)                  # 沿用房屋、矩形、溪流等工具
beam, off, gap, yt, road = line.beam, line.off, line.gap, line.yt, line.road
corners, PAVED, SOLID, ground_at, nearest = town.corners, town.PAVED, town.SOLID, town.ground_at, town.nearest
rng = np.random.default_rng(41)

MAIN = ((bc.START, 970.0, 12.0), (1435.0, 1726.0, 7.2), (1768.0, 2262.0, 5.0))      # 與輕軌並行的車道:(起, 訖, 單側寬)
OPEN = 1006.0, 1435.0                            # 沒有並行車道、軌道漸漸架高的一段
WALLS = 1800.0, 1905.0                           # 兩側有圍牆
# 過了路口,往漁港方向右側是一整片圍牆圍起的院區(2024 年正射影像把裡面遮住了),左側的圍牆較短;依前方展望影片
YARD_FRONT, LEFT_WALL = (1948.0, 2283.0), (1948.0, 2070.0)
YARD = ((9978, 12958), (10021, 12945), (10044, 12920), (10092, 12872), (10121, 12845), (10179, 12822), (10207, 12858), (10242, 12910), (10315, 12961), (10401, 13027),
        (10479, 13066), (10444, 13110), (10403, 13149), (10349, 13199), (10303, 13220), (10254, 13168), (10208, 13210), (10137, 13266))
WIDTH = {"primary": 9, "secondary": 9, "tertiary": 9, "trunk": 9, "residential": 6, "unclassified": 6, "service": 4, "primary_link": 6, "tertiary_link": 6, "cycleway": 3}
CYCLE = "沿線/藍海橋_自行車道.png"


def outside(p, grow=0.0):
    """接縫以東由 dh_town.py 產生"""
    return p[0] <= green.BLUE_X - 12


def lane_width(s):
    """單側車道寬;沒有並行車道時是 0"""
    return next((w for a, b, w in MAIN if a - 0.01 <= s <= b + 0.01), 0.0)


def band(s):
    """路廊(軌道帶加兩側車道)的兩個外緣"""
    a, b = line.level_lanes(s)
    w = lane_width(s)
    if not w:
        inside = [p for p in bc.JUNCTIONS if p[0] <= s <= p[1]]
        if not inside:
            return -4.0, gap(s) + 4.0
        w = max(lane_width(inside[0][0]), lane_width(inside[0][1]))
    return a - w / 2, b + w / 2


def inner(s):
    """軌道帶的兩個邊緣"""
    w = lane_width(s)
    a, b = line.level_lanes(s)
    return (a + w / 2, b - w / 2) if w else (-4.0, gap(s) + 4.0)


def steps(first, last, cuts=(), size=10.0):
    """first 到 last 每 size 公尺一段,在 cuts 處切開"""
    marks = sorted({first, last, *(k for k in cuts if first < k < last), *(k for k in np.arange(math.ceil(first / size) * size, last, size) if first < k)})
    return [(a, b) for a, b in zip(marks, marks[1:]) if b - a > 0.05]


def main_road(rows):
    rows.append("#濱海路三段、淡海路、觀海路")
    for first, last, wide in MAIN:
        for s, e in steps(first, last):
            y0, y1 = float(road(s)), float(road(e))
            for i, sign in ((0, -1), (1, 1)):
                a, b = line.level_lanes(s)[i], line.level_lanes(e)[i]
                p, q = off(s, a), off(e, b)
                beam(rows, p, q, y0 - 0.4, y1 - 0.4, wide, 0.4, "沿線/%s.png" % ("道路_單向3" if wide > 10 else "道路_單向2" if wide > 6 else "巷道"), "0 0 0 2 4 %.2f" % ((e - s) / 3))
                PAVED.add(corners(*((p + q) / 2), wide, e - s, math.degrees(math.atan2(*(q - p)))))
                walk = sign * (wide / 2 + 0.9)
                beam(rows, off(s, a + walk), off(e, b + walk), y0 - 0.4, y1 - 0.4, 1.8, 0.52, "沿線/廣場磚.png", "0 0 0 2 4 15")


def median(rows):
    """軌道帶:兩軌之間與兩旁的草地或混凝土;路口鋪黃色鋪面,行人穿越道漆綠底白條"""
    rows.append("#軌道帶、平交路口與行人穿越道")
    walks = [(q - 1.6, q + 1.6) for q, _ in bc.CROSSWALKS]
    cuts = [k for pair in (*bc.JUNCTIONS, *walks, *bc.SLAB, *bc.DETAILED.values(), *(m[:2] for m in MAIN)) for k in pair]

    def strip(s, e, a, b, y, high, texture, uv=PLAIN):
        if min(a[1] - a[0], b[1] - b[0]) > 0.1:
            beam(rows, off(s, sum(a) / 2), off(e, sum(b) / 2), yt(s) + y, yt(e) + y, (a[1] - a[0] + b[1] - b[0]) / 2, high, texture, uv)
    for first, last in ((bc.START, bc.DECK[0]), (bc.DECK[1], line.LENGTH)):
        sharp = [k for a, b in bc.JUNCTIONS if np.abs(line.OUT[(line.OUT[:, 0] >= a) & (line.OUT[:, 0] <= b), 4]).max() > 1 / 80 for k in np.arange(a, b, 1.0)]
        for s, e in steps(first, last, cuts + sharp, 5.0):       # 急彎上的路口切細,外側才不會出現鋸齒
            m = (s + e) / 2
            within = lambda pairs: any(a < m < b for a, b in pairs)
            crossing, walk = within(bc.JUNCTIONS), within(walks)
            near = lambda k: min(max(k, s + 0.02), e - 0.02)     # 邊界上取本段這一側的寬度
            if crossing or walk:
                a, b = band(near(s)), band(near(e))
                p, q = off(s, sum(a) / 2), off(e, sum(b) / 2)
                bend = abs(float(np.interp(m, line.OUT[:, 0], line.OUT[:, 4])))
                more = (q - p) / math.hypot(*(q - p)) * (e - s) * bend * (a[1] - a[0]) * 0.4      # 彎道上兩端加長,蓋住外側的縫
                beam(rows, p - more, q + more, yt(s) - 0.3, yt(e) - 0.3, (a[1] - a[0] + b[1] - b[0]) / 2, (0.3 if crossing else 0.29) + SURFACE,
                     "沿線/黃色鋪面.png" if crossing else "沿線/素面黑.png", "0 0 0 2 %.1f %.2f" % (a[1] - a[0], 3 * (e - s) / 4))
                PAVED.add(np.array([off(s, a[0]), off(e, b[0]), off(e, b[1]), off(s, a[1])]))
                continue
            a, b, g, h = inner(near(s)), inner(near(e)), gap(s), gap(e)
            if within(bc.DETAILED.values()):                     # 站內只補月台外側
                room = 4.75 if 500 < m < 620 else 1.43
                parts = [((a[0], -room), (b[0], -room)), ((g + room, a[1]), (h + room, b[1]))]
            else:
                parts = [((a[0], -1.43), (b[0], -1.43)), ((1.43, g - 1.43), (1.43, h - 1.43)), ((g + 1.43, a[1]), (h + 1.43, b[1]))]
            hard = within(bc.SLAB) or within(bc.DETAILED.values())
            for u, v in parts:
                flush = 0.025 if bc.CROSSOVER[0] - 5 < m < bc.CROSSOVER[1] + 5 else 0      # 交叉軌一帶要蓋住引擎畫的道碴
                strip(s, e, u, v, -0.4, 0.49 + flush, WALL if hard else "沿線/草地.png", "0 0 0 2 2 3")
            if lane_width(m):                                    # 車道邊的緣石
                for u, v in ((a[0], b[0]), (a[1] - 0.22, b[1] - 0.22)):
                    strip(s, e, (u, u + 0.22), (v, v + 0.22), -0.4, 0.4 + SURFACE + 0.15, WALL)
    for q, _ in bc.CROSSWALKS:
        if q < bc.START:
            continue
        a, b = band(q)
        beam(rows, off(q, a), off(q, b), yt(q) + SURFACE - 0.2, yt(q) + SURFACE - 0.2, 3.0, 0.217, "沿線/穿越道_綠.png", "0 0 0 2 4 %.1f" % (3 * (b - a) / 1.8))


def signals(rows):
    rows.append("#路口號誌")
    for first, last in bc.JUNCTIONS:
        for k, way in ((first, -1), (last, 1)):
            s = k + way * 4.5
            if not lane_width(s):
                continue
            a, b = band(s)
            foot, out = (a - 0.6, -1) if way > 0 else (b + 0.6, 1)
            p = off(s, foot)
            rows.append("cylinder %.2f %.2f %.2f 0 0 0 .11 6.4 沿線/素面.png 0 0 0 2 1 3" % (p[0], yt(s), p[1]))
            reach = min(5.0, lane_width(s))                      # 橫臂不伸到軌道上方
            line.bar(rows, s - 0.06, s + 0.06, foot - out * reach / 2, foot - out * reach / 2, reach, 5.9, 0.12, "沿線/素面.png", "0 0 0 2 1 1")
            line.bar(rows, s - 0.18, s + 0.18, foot - out * (reach - 0.9), foot - out * (reach - 0.9), 1.6, 5.55, 0.42, "沿線/路口號誌.png", PLAIN)


def beside_tails(p, q, wide):
    """道路一段的兩端:與留置軌平行的往旁邊讓開,橫越的照舊"""
    middle = sum(np.column_stack([np.interp(np.linspace(0, 1, 80), np.linspace(0, 1, len(t)), t[:, i]) for i in (0, 1)])
                 for t in (bc.dense(np.array(path)[:, [0, 2]], 1.0) for *_, path in bc.tails())) / 2
    moved, room = [], wide / 2 + 4.4
    for c in (p, q):
        i = min(max(int(np.argmin(np.hypot(*(middle - c).T))), 1), 78)
        way = middle[i + 1] - middle[i - 1]
        way /= math.hypot(*way)
        side, (past, left) = np.array((way[1], -way[0])), ((c - middle[i]) @ way, (c - middle[i]) @ (way[1], -way[0]))
        if abs(left) < room and abs((q - p) @ way) > 0.7 * math.hypot(*(q - p)):
            c = c + side * math.copysign(room - abs(left), left) * (1 - float(bc.ease(abs(past), 3, 28)))      # 過了止衝擋漸漸回到原位
        moved.append(c)
    return moved


def side_roads(rows):
    """OSM 的道路與自行車道;並行車道的部分由 main_road 畫"""
    rows.append("#巷道與自行車道")
    count, drawn = 0, []
    order = sorted(town.OSM["roads"], key=lambda r: -WIDTH[r["kind"]])
    for item in order:
        if item["bridge"] or item["name"] in ("淡江大橋", "公車專用道", "機車專用道"):
            continue                                             # 藍海橋旁的自行車道在 bc_bridge.py;淡江大橋與它的專用道在 tj_bridge.py
        cycle, width = item["kind"] == "cycleway", WIDTH[item["kind"]]
        points = np.array(item["line"])
        for a, b in zip(points, points[1:]):
            size = math.hypot(*(b - a))
            n = max(1, math.ceil(size / 10))
            for i in range(n if size > 0.8 else 0):
                p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
                p, q = beside_tails(p, q, WIDTH[item["kind"]])
                m = (p + q) / 2
                distance, s = nearest(m)
                if distance > 290 or outside(m) or s < 60 or bc.shore([p, m, q])[0].min() < 2.5:
                    continue
                left = town.side_of(m, s)
                wide = 12.0 if item["name"] == "濱海路三段" and s > 900 else width
                parallel = abs(math.sin(math.atan2(*(q - p)[::-1]) - line.at(s)[1])) < 0.5
                if s > bc.START and not OPEN[0] < s < OPEN[1]:
                    e0, e1 = band(s)
                    if e0 - 0.5 < left < e1 + 0.5 or lane_width(s) and parallel and e0 - 5 < left < e1 + 5:
                        continue
                elif s > bc.START and distance < 9 and not bc.VIADUCT[0] + 3 < s < bc.VIADUCT[1] - 3:
                    continue
                if s <= bc.START and distance < 32:
                    continue
                turn = math.degrees(math.atan2(*(q - p)))
                if PAVED.hit(corners(*m, 1.2, max(0.5, size / n - 2), turn)):
                    continue
                y = [max(float(ground_at(*(c + k))) for k in town.side_offsets(p, q, wide)) for c in (p, q)]
                if lane_width(s) or s <= bc.START:               # 路口附近接到主車道的高度
                    near = [1 - float(line.ground._ease(nearest(c)[0], 26, 48)) for c in (p, q)]
                    y = [u * (1 - w) + max(u, float(road(s)) - 0.09) * w for u, w in zip(y, near)]
                if town.ANY_WATER.query(m)[0] < 11:              # 跨溪處用兩岸較高的一側當橋面
                    y = [max(max(float(ground_at(*(c + (q - p) / size * n * j))) for j in (-14, 0, 14)), v) for c, v in zip((p, q), y)]
                    beam(rows, p, q, y[0] - 1.1, y[1] - 1.1, wide + 0.8, 0.75, WALL)
                up = 0.003 * (count % 7) - 0.33
                texture = CYCLE if cycle else "沿線/道路.png" if wide >= 8 else "沿線/巷道.png"
                beam(rows, p, q, y[0] + up, y[1] + up, wide, 0.4, texture, "0 0 0 2 4 %.2f" % (3 * size / n / 9))
                drawn.append(corners(*m, wide, size / n, turn))
                count += 1
    for c in drawn:
        PAVED.add(c)
    return count


# 位置與面積估不準的房屋,樓層改依 2024 年正射影像的屋頂樣式與影長判讀:(樓層, 房屋中心)
SEEN = {1: [(9653, 14132), (9128, 13623), (10041, 12869), (10083, 12803), (10024, 12761), (9947, 12834), (9855, 12821), (9849, 12844), (10237, 12850)],
        2: [(9854, 13521), (9230, 14087), (9276, 13649), (9715, 13067), (9776, 13001), (9785, 12924), (9771, 12918), (9882, 12844), (10001, 12927), (10041, 12942)],
        3: [(10089, 12865), (10081, 12874), (9796, 13121), (9849, 12982)],
        4: [(9798, 13238), (9769, 13224), (9820, 13227), (9817, 13213), (9768, 13170), (9786, 13123), (9740, 13186), (9774, 13184), (9815, 13075), (9232, 13991), (9320, 13975),
            (9854, 12986), (9898, 12973), (9873, 12947)],
        5: [(9192, 13620), (9170, 13622), (9146, 13599)],
        7: [(9887, 13264), (9908, 13268), (9881, 13089), (9923, 12994), (9918, 12997)]}


def seen_floors(center):
    near = [(math.hypot(center[0] - x, center[1] - z), floors) for floors, spots in SEEN.items() for x, z in spots]
    distance, floors = min(near)
    if distance < 5:
        return floors, "factory" if floors == 1 else "house"
    if center[0] > 10100 and center[1] > 12760:                  # 終點以西到漁港之間都是矮樓
        return 4, "house"
    return None


def guess(area, s, left, kind, name, key):
    """沒有樓層資料的房屋"""
    if kind in ("terrace", "residential"):
        return 4, "house"
    if kind == "house":
        return 2 + key % 2, "house"
    if kind == "hotel" or name in ("長緹海景飯店",):
        return 12, "house"
    if kind == "apartments":
        return (15 + key % 6 if area > 260 else 7), "house"
    if kind in ("industrial", "commercial", "temple", "civic", "dormitory", "university"):
        return 2 + (kind == "dormitory") * 4, "factory" if kind in ("industrial", "commercial") else "school"
    if name:                                                     # 營區、救生訓練館等
        return 2, "school"
    if s < 1110 and area > 420:
        return 14 + key % 4, "house"
    if s > 2180 and area > 420:
        return 13 + key % 5, "house"
    if area > 160 or key % 3 == 0:
        return 1, "factory"
    return 1 + key % 3, "house"


def fences(rows):
    """中正路二段兩旁的圍牆"""
    rows.append("#圍牆")
    for s, e in steps(*WALLS) + steps(*LEFT_WALL):
        a, b = band(s), band(e)
        for u, v in ((a[0] - 2.2, b[0] - 2.2), (a[1] + 2.2, b[1] + 2.2))[int(s >= LEFT_WALL[0]):]:
            p, q = off(s, u), off(e, v)
            c = corners(*((p + q) / 2), 0.3, e - s - 0.4, math.degrees(math.atan2(*(q - p))))
            if not PAVED.hit(c) and not SOLID.hit(c):
                beam(rows, p, q, float(road(s)) - 0.5, float(road(e)) - 0.5, 0.2, 2.7, WALL, "0 0 0 2 %.1f 1" % ((e - s) / 1.5))
                SOLID.add(c)


def yard_line():
    """院區圍牆的中線,每段約 8 公尺;沿軌道的一面貼著人行道"""
    front = [off(s, band(s)[0] - 2.2) for s in np.arange(YARD_FRONT[0], YARD_FRONT[1] + 1, 8.0)]
    ring = [np.array(p, float) for p in YARD]
    points = list(front)
    for p, q in zip([front[-1]] + ring, ring + [front[0]]):
        n = max(1, round(math.dist(p, q) / 8))
        points += [p + (q - p) * k / n for k in range(1, n + 1)]
    return points, len(front)


def yard_wall(rows, points):
    """白色圍牆,牆頭加鐵絲網。返回牆長"""
    mesh, total = [], 0.0
    for p, q in zip(points, points[1:]):
        size = math.dist(p, q)
        c = corners(*((p + q) / 2), 0.3, size - 0.4, math.degrees(math.atan2(*(q - p))))
        if size < 0.5 or PAVED.hit(c) or SOLID.hit(c):
            continue
        a, b = float(ground_at(*p)), float(ground_at(*q))
        beam(rows, p, q, a - 0.6, b - 0.6, 0.25, 3.0, "沿線/圍牆_白.png", "0 0 0 2 %d 3" % (4 * max(1, round(size / 4))))
        beam(mesh, p, q, a + 2.4, b + 2.4, 0.03, 0.9, "沿線/網狀圍籬.png", "0 0 0 2 %d 3" % (4 * max(1, round(size / 2.5))))
        SOLID.add(c)
        total += size
    rows += ["#牆頭鐵絲網"] + mesh
    return total


def wall_texture():
    """白色圍牆:一格 4 公尺,頂端壓條、每格一根牆柱、下緣水漬"""
    noise = np.random.default_rng(5)
    image = np.full((256, 320, 3), (221, 223, 217), float) + noise.normal(0, 3, (256, 320, 1))
    image[:, :14] -= 16
    image[:, 14:17] -= 38
    image[:14] = (196, 198, 192)
    image[14:18] -= 45
    stain = np.convolve(noise.random(320), np.ones(9) / 9, "same")
    y = np.arange(256)[:, None]
    image -= (np.clip((y - 120) / 136, 0, 1) ** 1.6 * (22 + 46 * stain))[..., None] * (1, 0.95, 1.05)
    green.Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save("textures/沿線/圍牆_白.png")


def yard_trees(points, count):
    """圍牆內側的一排樹"""
    middle, out = np.mean(YARD, axis=0), []
    for k, (p, q) in enumerate(zip(points, points[1:])):
        d = (q - p) / max(math.dist(p, q), 0.1)
        side = np.array((d[1], -d[0]))
        if side @ (middle - p) < 0:
            side = -side
        for row in (4.5, 10.5) if k < count else (4.5,):         # 面向軌道的一側種兩排
            t = p + (q - p) * rng.random() + side * (row + rng.uniform(-1, 1))
            c = corners(*t, 2.4, 2.4, 0)
            if rng.random() < 0.85 and not SOLID.hit(c) and not PAVED.hit(c) and bc.shore([t])[0][0] > 9:
                out.append((t, float(ground_at(*t)), rng.uniform(6, 9.5)))
    return out


def trees(rows, more=()):
    rows.append("#樹")
    wood = np.array([[c == "1" for c in row] for row in town.MAP["wood"]["rows"]])
    names = ("樹_平原深", "樹_闊葉", "樹_平原淺")
    groups = {n: [] for n in names}
    groups["樹_闊葉"] += more
    for s in np.arange(150.0, line.LENGTH, 7.0):
        for left in np.arange(-160, 167, 7.0):
            if rng.random() < min(0.78, abs(left) / 140):
                continue
            p = off(s, left) + rng.uniform(-3, 3, 2)
            distance, k = nearest(p)
            i, j = int((p[0] - town.MAP["wood"]["x"]) / 10 + 0.5), int((p[1] - town.MAP["wood"]["z"]) / 10 + 0.5)
            if not (0 <= j < wood.shape[0] and 0 <= i < wood.shape[1]) or not wood[j, i] or outside(p) or distance < 12:
                continue
            side = town.side_of(p, k)
            a, b = band(k)
            if a - 4 < side < b + 4 or bc.ARCH[0] - 25 < k < bc.ARCH[1] + 12 and distance < 40:   # 橋頭保留看海的視野
                continue
            c = corners(*p, 3.2, 3.2, 0)
            if bc.shore([p])[0][0] < 9 or SOLID.hit(c) or PAVED.hit(c) or town.ANY_WATER.query(p)[0] < 8:
                continue
            groups[names[rng.choice(3, p=(0.4, 0.35, 0.25))]].append((p, float(ground_at(*p)), rng.uniform(5, 9)))
    for first, last, wide in MAIN:                               # 行道樹
        for s in np.arange(first + 12, last - 6, 13.0):
            if any(a - 8 < s < b + 8 for a, b in bc.JUNCTIONS):
                continue
            for side, sign in zip(band(s), (-1, 1)):
                p = off(s, side + sign * 2.4)
                c = corners(*p, 2.0, 2.0, 0)
                if rng.random() < 0.4 or outside(p) or SOLID.hit(c) or PAVED.hit(c):
                    continue
                groups["樹_闊葉"].append((p, float(ground_at(*p)), rng.uniform(4, 6)))
    for name, items in groups.items():
        rows += ["tree %.1f %.2f %.1f %.1f 沿線/%s.png" % (p[0], y - 0.3, p[1], h, name) for p, y, h in items]
    return sum(map(len, groups.values()))


def lamps_and_cars(rows):
    rows.append("#路燈")
    for first, last, wide in MAIN:
        for s in np.arange(first + 10, last - 4, 36.0):
            if any(a - 5 < s < b + 5 for a, b in bc.JUNCTIONS) or any(abs(s - q) < 3 for q, _ in bc.CROSSWALKS):
                continue
            for side, sign in zip(band(s), (-1, 1)):
                p, y = off(s, side + sign * 0.5), float(road(s))
                rows.append("cylinder %.2f %.2f %.2f 0 0 0 .08 8.4 沿線/素面.png 0 0 0 2 1 4" % (p[0], y, p[1]))
                line.bar(rows, s - 0.07, s + 0.07, side - sign * 0.6, side - sign * 0.6, 2.2, 0, 0.12, "沿線/素面.png", "0 0 0 2 1 1", ground_y=y + 8.3)
    rows.append("#車輛")
    body, roof = {}, {}
    for first, last, wide in MAIN:
        for i, forward in ((0, 1), (1, -1)):
            for lane in ((-3.6, 0.0, 3.6) if wide > 10 else (-1.8, 1.8) if wide > 6 else (0.0,)):
                s = first + rng.uniform(5, 60)
                while s < last - 5:
                    p, q = (off(k, line.level_lanes(k)[i] + lane) for k in (s - 2, s + 2))
                    ry = math.degrees(math.atan2(*((q - p) * forward)))
                    m, y = (p + q) / 2, float(road(s))
                    tilt = math.degrees(math.atan2(float(road(s + 2) - road(s - 2)) * forward, 4))
                    color = ("白", "黑", "灰", "銀", "紅", "黃")[rng.choice(6, p=(0.28, 0.2, 0.2, 0.2, 0.06, 0.06))]
                    body.setdefault(color, []).append("flexroof %.2f %.2f %.2f %.2f %.1f 0 1.78 4.4 1.66 4.24 .86 0 0 沿線/汽車_%s.png" % (m[0], y + 0.12, m[1], tilt, ry, color))
                    roof.setdefault(color, []).append("flexroof %.2f %.2f %.2f %.2f %.1f 0 1.6 2.8 1.24 1.6 .56 0 0 沿線/汽車_%s_車頂.png" % (m[0], y + 0.98, m[1], tilt, ry, color))
                    s += rng.uniform(35, 170)
    for group in (body, roof):
        for color in group:
            rows += group[color]
    return sum(map(len, body.values()))


def occupied():
    """車站、橋與留置軌已經占用的地方"""
    for *_, path in bc.tails():
        for p, q in zip(np.array(path)[:, [0, 2]], np.array(path)[1:, [0, 2]]):
            SOLID.add(corners(*((p + q) / 2), 4.6, math.dist(p, q), math.degrees(math.atan2(*(q - p)))))
    for name in ("輕軌站_台北海洋大學", "輕軌站_沙崙", "輕軌站_淡水漁人碼頭", "藍海橋", "漁人碼頭", "情人塔與福容飯店"):
        for row in open(name + ".txt", encoding="utf-8"):
            t = row.split()
            if t and t[0] == "building" and float(t[7]) > 1 and float(t[8]) > 1 and "海面" not in row:
                SOLID.add(corners(float(t[1]), float(t[3]), float(t[7]), float(t[8]), float(t[5]), 0.5))


def main():
    town.in_depot, town.SEAMED, town.guess_level, town.seen_floors = outside, 60.0, guess, seen_floors
    rows = ["#淡海輕軌藍海線(濱海沙崙站到淡水漁人碼頭站)兩旁的街景(世界座標子場景),由 tools/scene_gen/bc_town.py 產生;樓層多為估計",
            "#資料來源: © OpenStreetMap contributors (ODbL)、內政部國土測繪中心"]
    town.OSM["houses"] = [h for h in town.OSM["houses"] if h["kind"] != "hotel" or "福容" not in h["name"]]      # 在 wharf.py
    occupied()
    main_road(rows)
    median(rows)
    signals(rows)
    town.water(rows)
    print("巷道", side_roads(rows), "段")
    print("房屋", town.houses(rows))
    fences(rows)
    points, count = yard_line()
    wall_texture()
    print("院區圍牆 %.0f 公尺" % yard_wall(rows, points))
    print("樹", trees(rows, yard_trees(points, count)), "車", lamps_and_cars(rows))
    green.write("街景_濱海沙崙至淡水漁人碼頭.txt", rows)


if __name__ == "__main__":
    main()
