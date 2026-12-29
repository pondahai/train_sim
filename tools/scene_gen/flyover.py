"""
北投機廠旁的立體交叉:往淡水線走高架,跨過已降到地面的往象山線(OSM 橋梁標籤與 2024 年正射影像);
並以獨立的 start 軌道補上機廠南端的兩條進出線。

用法,依序執行:
    python tools/scene_gen/flyover.py            改 scene.txt 的縱坡、放進出線(可重跑)
    python tools/scene_gen/turnouts.py           進出線之間的剪式交叉軌
    python tools/scene_gen/flyover.py --bed      產生 北投機廠立體交叉.txt,拿掉路基、軌旁兩檔在這一段的舊物件
    python tools/scene_gen/near.py
    python tools/scene_gen/turnouts.py --deck
"""
import contextlib
import io
import math
import re
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

sys.path[:0] = ["tools", ".", "tools/scene_gen"]
import scene_cli  # noqa: E402
import turnouts  # noqa: E402

SCENE, FILE = "scene.txt", "北投機廠立體交叉.txt"
IMPORT = "import " + FILE + " 25.0657556 121.5181223"
TOP = 6.25042
# 縱坡:(原本連續的幾行去掉坡度後, [要套用坡度的長度…]);坡度由高度與長度算出
OUT = ["curve 560.4 -12.087", "straight 105.07", "straight 111.83", "curve 433.8 -14.277", "straight 181.40"]
IN = ["straight 56.210", "curve 458.4 -23.616", "straight 181.96", "straight 175.64", "curve 371.0 -30.785"]
DOWN = 111.0                                               # 往淡水線在 181.40 公尺直線上還要下降的長度
LEADS = "#北投機廠進出線:"
# (名稱, 分出的路線, 分岔里程, OSM 節點, 弧線段數, 起點先走平幾公尺, 到地面的長度)
WAYS = [
    ("由往淡水線分出,下坡進機廠", 0, 9640.0,
     [(2344.6, 7730.9), (2386.0, 7758.7), (2405.9, 7772.2), (2479.9, 7815.6), (2507.8, 7830.6), (2567.0, 7864.8),
      (2631.5, 7900.8), (2731.3, 7958.5)], 45.0, 330.0),
    ("由往象山線分出", 1, 29126.0,
     [(2463.0, 7817.4), (2510.0, 7842.0), (2560.9, 7871.0), (2628.6, 7910.1), (2690.0, 7945.6)], 0.0, 0.0),
]
SINK, SINK_LENGTH = -0.42, 40.0                            # 末端降到機廠側線貼圖的高度
RANGES = [(0, 9492.0, 10075.0), (1, 28811.0, 29645.0)]     # 要重做路基的 (路線, 起, 訖)


def read():
    return open(SCENE, encoding="utf-8", newline="").read()


def write(text):
    open(SCENE, "w", encoding="utf-8", newline="").write(text)


def tracks():
    with contextlib.redirect_stdout(io.StringIO()):
        return turnouts.load([read()])


def regrade(lines, wanted, grades):
    """找到連續的 wanted(忽略坡度),換成 grades 裡的指令"""
    plain = [" ".join(x.split()[:2 if x.startswith("straight") else 3]) for x in lines]
    n = len(wanted)
    found = [i for i in range(len(lines)) if plain[i:i + n] == wanted]
    if len(found) != 1:
        return False
    lines[found[0]:found[0] + n] = grades
    return True


def length(command):
    w = command.split()
    return float(w[1]) if w[0] == "straight" else float(w[1]) * math.radians(abs(float(w[2])))


def walk(p, h, pieces, step=4.0):
    """pieces 是 [(曲率, 長度)];回傳沿線的點(用圓弧公式直接算)"""
    out = [np.array(p)[None]]
    for k, size in pieces:
        d = np.linspace(0, size, max(1, math.ceil(size / step)) + 1)[1:]
        chord = d * np.sinc(k * d / 2 / math.pi)
        out.append(out[-1][-1] + np.column_stack([chord * np.cos(h + k * d / 2), chord * np.sin(h + k * d / 2)]))
        h += k * size
    return np.vstack(out), h


def gap(line, nodes):
    """每個節點到折線的距離"""
    a, v = line[:-1], np.diff(line, axis=0)
    w = nodes[:, None] - a
    k = np.clip((w * v).sum(2) / np.maximum((v * v).sum(1), 1e-9), 0, 1)
    return np.linalg.norm(w - k[..., None] * v, axis=2).min(1)


def lead(track, way):
    """由正線切線方向起,以 弧、直、弧、直 四段擬合 OSM 節點;回傳 start 與軌道指令"""
    name, route, s, nodes, flat, down = way
    p, y, h = turnouts.spot(track, s)
    nodes = np.array(nodes)
    total = np.hypot(*np.diff(np.vstack([p, nodes]), axis=0).T).sum()

    def pieces(v):
        a, b, c = np.abs(v[1:4])
        return [(v[0] / 100, a), (0.0, b), (v[4] / 100, c), (0.0, max(1.0, total - a - b - c))]

    def miss(v):
        line, _ = walk(p, h, pieces(v))
        return np.r_[gap(line, nodes), .05 * max(0, abs(v[0]) - 1 / 1.8), .05 * max(0, abs(v[4]) - 1 / 1.8)]

    best = min((least_squares(miss, (k, a, total * b, 40, q), bounds=((-.55, 8, 5, 8, -.55), (.55, 90, total * .6, 90, .55)))
                for k in (-.3, .3) for a in (20, 50) for b in (.15, .45) for q in (-.1, .1)), key=lambda r: r.cost)
    found = pieces(best.x)
    print("  各節點誤差", np.round(best.fun[:len(nodes)], 2))
    print(name, "長 %.1f 擬合最大誤差 %.2f" % (total, np.abs(best.fun[:len(nodes)]).max()), [(round(1 / k) if k else 0, round(d, 1)) for k, d in found])
    # 縱坡轉折處切開
    cuts, s0 = [flat, down, total - SINK_LENGTH], 0.0
    out = ["start %.4f %.4f %.4f %.5f" % (p[0], y, p[1], math.degrees(h)), "skydome 天空_關渡平原.png"]
    for k, size in found:
        marks = [s0, *[c for c in cuts if s0 + .5 < c < s0 + size - .5], s0 + size]
        for a, b in zip(marks, marks[1:]):
            m = (a + b) / 2
            g = -y / (down - flat) if flat < m < down else SINK / SINK_LENGTH if m > total - SINK_LENGTH else 0.0
            tail = " %.4f" % (g * 1000) if g else ""
            out.append(("curve %.3f %.5f" % (1 / abs(k), math.degrees(k * (b - a))) if k else "straight %.3f" % (b - a)) + tail)
        s0 += size
    return [LEADS + name, *out]


def track_main():
    text = read()
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(newline)
    fall = TOP / (length(OUT[3]) + DOWN) * 1000
    rest = float(OUT[4].split()[1]) - DOWN
    new = [OUT[0], OUT[1], OUT[2], OUT[3] + " %.4f" % -fall, "straight %.2f %.4f" % (DOWN, -fall), "straight %.2f" % rest]
    drop = TOP / (length(IN[0]) + length(IN[1])) * 1000
    if regrade(lines, OUT, new):
        print("往淡水線 %.1f‰" % fall)
    if regrade(lines, IN, [IN[0] + " %.4f" % -drop, IN[1] + " %.4f" % -drop, *IN[2:]]):
        print("往象山線 %.1f‰" % drop)
    names = {"#北投到淡水(往淡水):先下坡到地面,從往象山線下方穿過": "#北投到淡水(往淡水):走高架跨過往象山線,再下坡到地面",
             "#北投到淡水(往象山側):從往淡水線上方跨過,再下坡到地面": "#北投到淡水(往象山側):先下坡到地面,從往淡水線下方穿過"}
    lines = [names.get(x, x) for x in lines]
    first = next((i for i, x in enumerate(lines) if x.startswith(LEADS)), None)      # 進出線固定放在檔案最後
    if first is not None:
        lines = lines[:first]
    while lines and not lines[-1].strip():
        lines.pop()
    write(newline.join(lines) + newline)
    track = tracks()
    more = [x for way in WAYS for x in lead(track, way)]
    write(newline.join(lines + more) + newline)
    track = tracks()
    for route in sorted({t[2] for t in track}):
        part = [t for t in track if t[2] == route]
        print("路線", route, "里程 %.1f–%.1f" % (part[0][0], part[-1][0] + part[-1][1].length), "末端", np.round(part[-1][1].points[-1], 2))


def bed_main():
    track = tracks()
    routes = sorted({t[2] for t in track})
    line = {r: turnouts.dense(np.concatenate([np.array(g.points) for _, g, k in track if k == r]), 1.0) for r in routes}
    first = {r: next(t[0] for t in track if t[2] == r) for r in routes}
    tree = {r: cKDTree(v[:, [0, 2]]) for r, v in line.items()}
    with contextlib.redirect_stdout(io.StringIO()):
        scene, _ = scene_cli.parse(SCENE)
    road = [b for _, b in scene.buildings if re.search("道路|巷道|匝道|柏油", str(b[16])) and b[2] < 2]

    def on_road(p):
        for b in road:
            c, s, dx, dz = math.cos(math.radians(b[5])), math.sin(math.radians(b[5])), p[0] - b[1], p[1] - b[3]
            if abs(dx * c - dz * s) < b[7] / 2 + 1.2 and abs(dx * s + dz * c) < b[8] / 2 + 1.2:
                return True
        return False

    # 舊的路基、枕木、樹:離哪條軌道最近、里程在重做範圍內就拿掉
    for name, kinds in (("路基_北投至淡水.txt", ("混凝土長面", "道碴.png", "素面")), ("軌旁_北投至淡水.txt", ("道碴枕木",))):
        text = open(name, encoding="utf-8", newline="").read()
        keep, gone = [], 0
        for x in text.splitlines(keepends=True):
            w = x.split()
            if w and w[0] == "tree" and any(tree[r].query((float(w[1]), float(w[3])))[0] < 3.2 for r in routes[-len(WAYS):]):
                gone += 1                                   # 立在進出線上的樹
                continue
            if w and w[0] in ("building", "cylinder") and (w[0] == "cylinder" or any(k in x for k in kinds)):
                p = (float(w[1]), float(w[3]))
                near = min((tree[r].query(p) + (r,) for r in (0, 1)), key=lambda q: q[0])
                s = first[near[2]] + near[1]
                if near[0] < 3 and any(r == near[2] and a <= s <= b for r, a, b in RANGES):
                    gone += 1
                    continue
            keep.append(x)
        if gone:
            open(name, "w", encoding="utf-8", newline="").write("".join(keep))
        print(name, "拿掉", gone)
    out = []

    def others(r, p, y):
        """其他軌道相對此點: [(距離, 高差, 向量)]"""
        found = []
        for q in routes:
            if q != r:
                d, i = tree[q].query(p)
                found.append((d, line[q][i, 1] - y, line[q][i, [0, 2]] - p))
        return found

    parts = [(r, line[r][int(a - first[r]):int(b - first[r]) + 1]) for r, a, b in RANGES] + [(r, line[r]) for r in routes[-len(WAYS):]]
    piers = {"單柱": 0, "門型": 0, "略過": 0}
    for r, pts in parts:
        is_lead = r in routes[-len(WAYS):]
        d = np.gradient(pts[:, [0, 2]], axis=0)
        d /= np.hypot(*d.T)[:, None]
        left = np.column_stack([d[:, 1], -d[:, 0]])
        at = lambda i, side: np.array((pts[i, 0] + left[i, 0] * side, pts[i, 1], pts[i, 2] + left[i, 1] * side))  # noqa: E731
        k = 0
        while k < len(pts) - 1:
            e = min(k + 6, len(pts) - 1)
            m, y = (k + e) // 2, pts[(k + e) // 2, 1]
            n = k // 6
            if y > 1.6:
                # 分岔處較低編號的橋面已蓋住時仍鋪,略低以免閃爍;兩橋面間的窄縫由較後面的一條補上
                out.append(turnouts.beam(at(k, 0), at(e, 0), 4.0, -1.03 - .006 * r, 1.0, "混凝土長面.jpg", turnouts.concrete))
                for dist, dy, v in others(r, pts[m, [0, 2]], y):
                    if is_lead and 3.8 < dist < 6.6 and abs(dy) < .6:
                        side = float(v @ left[m]) / 2
                        out.append(turnouts.beam(at(k, side), at(e, side), dist - 3.4, -1.09, 1.0, "混凝土長面.jpg", turnouts.concrete))
                for s in (-1, 1):
                    free = all(not (dist < 6.6 and abs(dy) < .8 and v @ left[i] * s > 0) and not (np.hypot(*(v - left[i] * 2.12 * s)) < 2.1 and abs(dy) < 3.5)
                               for i in (k, m, e) for dist, dy, v in others(r, pts[i, [0, 2]], pts[i, 1]))
                    if free:
                        out.append(turnouts.beam(at(k, s * 2.12), at(e, s * 2.12), .2, -1.1, 1.75, "混凝土長面.jpg", lambda q: "0 0 0 2 %.2f 1.5" % (4 * q / 8)))
            elif y > .2:
                a, b = at(k, 0), at(e, 0)
                for s, w, base, high in ((0, 4.2, 0, y + .8),):
                    out.append(turnouts.beam(a, b, w, -(y + .8), high, "混凝土長面.jpg", turnouts.concrete))
            else:
                out.append(turnouts.beam(at(k, 0), at(e, 0), 4.2, -.8 - .004 * (n % 2), .8, "道碴.png", lambda q: "%.1f 0 0 2 7 %.2f" % (n * .37 % 1, q * 1.25)))
            if not is_lead and y < 1.6:
                out.append(turnouts.beam(at(k, 0), at(e, 0), 2.6, .07, .05, "道碴枕木.png", lambda q: "0 0 0 2 4 %.2f" % (3 * q / 2.8)))
            k = e
        # 橋墩:約 24 公尺一座;下方有軌道或道路時改在兩側立柱,上面架橫梁
        k = 10
        while k < len(pts) - 3:
            if pts[k, 1] < 2.6:
                k += 1
                continue
            if is_lead and min(q[0] for q in others(r, pts[k, [0, 2]], pts[k, 1])) < 4.6:
                k += 4
                continue
            done = None
            for shift in (0, 3, -3, 6, -6, 9, -9):
                i = k + shift
                if not 2 < i < len(pts) - 2:
                    continue
                y = pts[i, 1]

                def clear(side):
                    p = at(i, side)[[0, 2]]
                    return not on_road(p) and all(dist > 3.4 or dy > -.5 for dist, dy, _ in others(r, p, y))

                if clear(0):
                    out.append("cylinder %.2f -.8 %.2f 0 0 0 1.1 %.2f 沿線/素面.png 0 0 0 2 8 6" % (pts[i, 0], pts[i, 2], y - .2))
                    done = "單柱"
                    break
            if not done:
                for shift in (0, 4, -4, 8, -8):
                    i = min(max(k + shift, 3), len(pts) - 3)
                    y = pts[i, 1]

                    def clear(side):
                        p = at(i, side)[[0, 2]]
                        return not on_road(p) and all(dist > 3.4 or dy > -.5 for dist, dy, _ in others(r, p, y)) and all(
                            dist > 3 for dist, _, _ in others(r, p, y))

                    a = next((v for v in np.arange(2.2, 9, .4) if clear(v)), None)
                    b = next((v for v in np.arange(2.2, 9, .4) if clear(-v)), None)
                    if a and b and y > 5.2:
                        for v in (a, -b):
                            p = at(i, v)
                            out.append("cylinder %.2f -.8 %.2f 0 0 0 .8 %.2f 沿線/素面.png 0 0 0 2 8 6" % (p[0], p[2], y - .3))
                        out.append(turnouts.beam(at(i, a + .8), at(i, -b - .8), 1.6, -1.75, .72, "混凝土長面.jpg", turnouts.concrete))
                        done = "門型"
                        break
            piers[done or "略過"] += 1
            k += 24
    out.sort(key=lambda s: (s[0] != "b", s.split("沿線/")[1].split()[0]))
    head = ["#北投機廠旁的立體交叉(世界座標子場景):往淡水線高架、往象山線與機廠進出線的橋面、路基、枕木", "#由 tools/scene_gen/flyover.py --bed 產生,橋墩位置為示意"]
    open(FILE, "w", encoding="utf-8", newline="").write("\n".join(head + out) + "\n")
    print(FILE, len(out), piers)
    text = read()
    if IMPORT not in text:
        key = next(x for x in text.splitlines() if x.startswith("import 路基_北投至淡水.txt"))
        write(text.replace(key, key + ("\r\n" if "\r\n" in text else "\n") + IMPORT))


if __name__ == "__main__":
    bed_main() if "--bed" in sys.argv else track_main()
