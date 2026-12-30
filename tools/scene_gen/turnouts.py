"""
在 scene.txt 的正線上補道岔(橫渡線、側線岔口):把軌道在岔尖處切成兩段,中間插入 vbranch。

位置依 2024 年航照沿軌道量得,道岔長度比 OSM 標的長。可以重跑:先拿掉自己上次加的 vbranch 再重放
(切開的軌道不併回去,線形不受影響)。

用法,依序執行:
    python tools/scene_gen/turnouts.py [--dry]      切軌道、插入 vbranch
    python tools/scene_gen/via.py                   重新產生橋面
    python tools/scene_gen/near.py                  重新產生近軌構件
    python tools/scene_gen/turnouts.py --deck       高架兩處補橋面,並把岔軌經過處的護欄、第三軌、溝蓋截斷
"""
import contextlib
import io
import math
import sys

import numpy as np
from scipy.optimize import brentq, fsolve
from scipy.spatial import cKDTree

sys.path[:0] = ["tools", "."]
import scene_cli  # noqa: E402

SCENE = "scene.txt"
MARK = "#補道岔:"
RELATIVE = ("import", "building", "cylinder", "tree", "sphere", "gableroof", "flexroof", "sound")
TO_TAMSUI, TO_XIANGSHAN, TO_XINBEITOU, FROM_XINBEITOU = 0, 1, 3, 4           # 路線在 scene.txt 內的順序
DEPOT_LOW, DEPOT_HIGH = 6, 5                                # 機廠進出線(flyover.py):由往象山線、由往淡水線分出

# (名稱, 起點路線, 起點里程, 終點路線, 終點里程, 半徑);里程都以「起點路線」計,終點取另一條軌道上最近的點
# 淡水站前實際約從 18850 開始,場景在 18892 之前還是上坡,岔軌會陷進正線道碴,所以縮到坡頂之後
CROSSOVERS = [
    ("北投站北側剪式交叉軌", TO_XIANGSHAN, 28580, FROM_XINBEITOU, 28716, 180),
    ("北投站北側剪式交叉軌", TO_XIANGSHAN, 28720, FROM_XINBEITOU, 28584, 180),
    ("北投站北端新北投支線橫渡線", TO_XINBEITOU, 39538, FROM_XINBEITOU, 39474, 180),
    ("北投站北側橫渡線", TO_TAMSUI, 9442, TO_XIANGSHAN, 9506, 180),
    ("復興崗站北側橫渡線", TO_TAMSUI, 11890, TO_XIANGSHAN, 11954, 180),
    ("忠義站南側橫渡線", TO_TAMSUI, 12107, TO_XIANGSHAN, 12043, 180),
    ("竹圍站北側橫渡線", TO_TAMSUI, 15292, TO_XIANGSHAN, 15354, 140),
    ("竹圍站北側橫渡線", TO_TAMSUI, 15510, TO_XIANGSHAN, 15448, 140),
    ("淡水站前剪式交叉軌", TO_TAMSUI, 18895, TO_XIANGSHAN, 19033, 180),
    ("淡水站前剪式交叉軌", TO_TAMSUI, 19033, TO_XIANGSHAN, 18899, 180),
    ("北投機廠進出線剪式交叉軌", DEPOT_LOW, 42581, DEPOT_HIGH, 42309, 140),
    ("北投機廠進出線剪式交叉軌", DEPOT_LOW, 42667, DEPOT_HIGH, 42227, 140),
]
# (名稱, 路線, 該路線里程, 目標點 x y z, 半徑):一段圓弧接直線,直接接到北投機廠.txt 畫的側線上
SIDINGS = [("北投機廠北端側線", TO_XIANGSHAN, 31312, (4309.2, -0.42, 7370.1), 180)]


# 高架上的兩處剪式交叉軌:兩軌之間原本是空的,要補橋面
DECKS = ("北投站北側剪式交叉軌", "北投站北端新北投支線橫渡線", "淡水站前剪式交叉軌")
DECK_FILE = "道岔橋面.txt"
OPEN = 3.0                                                 # 兩塊橋面之間的空隙小於這個寬度就補滿
TRIM_FILES = ("新北投支線.txt", "北投機廠立體交叉.txt", "路基_北投至淡水.txt", "高架橋_民權西路至北投_校正.txt", "近軌_民權西路至淡水_校正.txt")
# 貼圖: (離岔軌中心多近要截斷, 沿長度重複的是第幾個貼圖倍數)
TRIM = {"高架護欄": (1.95, -2), "混凝土長面": (1.95, -1), "第三軌護蓋": (1.4, -2), "護蓋支腳": (1.4, -2),
        "電纜架": (1.8, -2), "金屬隔音板": (1.95, -2), "電纜溝蓋": (1.55, -1)}
PATHS = []                                                 # plan() 算出的渡線折線 [(名稱, 路線a, 路線b, 點 x y z)]


def load(lines):
    """回傳 [(里程, 軌道段, 路線)],里程為全部軌道段連續累計"""
    with open(SCENE, "w", encoding="utf-8", newline="") as f:
        f.write("".join(lines))
    with contextlib.redirect_stdout(io.StringIO()):
        scene, _ = scene_cli.parse(SCENE)
    found, total, end, route = [], 0.0, None, -1
    for segment in scene.track.segments:
        if end is None or np.hypot(*(np.array(segment.points[0]) - end)[[0, 2]]) > 1:
            route += 1
        found.append((total, segment, route))
        total += segment.length
        end = np.array(segment.points[-1])
    return found


def spot(track, s):
    """里程 s 處的 (位置 xz, 高度, 朝里程增加方向的航向);圓弧用公式算,不受內插點間距影響"""
    start, g, _ = next(t for t in track if t[0] <= s < t[0] + t[1].length)
    k = (s - start) / g.length
    h = g.start_angle_rad + math.radians(g.angle_deg) * k
    first, last = np.array(g.points[0]), np.array(g.points[-1])      # 路線最後一段的 end_pos 會被下一個 start 改掉
    y = first[1] + (last[1] - first[1]) * k
    if g.angle_deg:
        turn = math.copysign(math.pi / 2, g.angle_deg)
        p = np.array(g.center_xz) - np.array((math.cos(h + turn), math.sin(h + turn))) * g.radius
    else:
        p = first[[0, 2]] + (last - first)[[0, 2]] * k
    return p, y, h


def nearest(track, route, p):
    """路線 route 上離 p 最近處的里程"""
    best = None
    for start, g, r in track:
        if r == route:
            a = np.array(g.points)[:, [0, 2]]
            d = np.hypot(*(a - p).T)
            if best is None or d.min() < best[0]:
                best = (d.min(), start + g.length * d.argmin() / (len(a) - 1))
    s = best[1]
    for _ in range(4):
        q, _y, h = spot(track, s)
        s += (p - q) @ (math.cos(h), math.sin(h))
    return s


def snap(track, s):
    """2 公尺內已有切點就用它:前面的線形改過、里程差了一點時,才不會在舊切點旁再切出碎段"""
    joint = min((q for start, g, _ in track for q in (start, start + g.length)), key=lambda q: abs(q - s))
    return joint if abs(joint - s) < 2 else s


def arc(p, h, turn, radius, v):
    """由 p 沿航向 h 走弧長 v,turn 為 1 時航向增加"""
    k = turn / radius
    return p + np.array((math.sin(h + k * v) - math.sin(h), math.cos(h) - math.cos(h + k * v))) / k, h + k * v


def side_of(p, h, q):
    return 1 if math.cos(h) * (q - p)[1] - math.sin(h) * (q - p)[0] > 0 else -1


def command(radius, turn, v, grade, forward, tail):
    grade = grade if abs(grade) > 1e-5 else 0.0
    return "vbranch curve %.3f %.4f %.4f %s %.3f" % (
        radius, turn * math.degrees(v / radius), grade * 1000, "forward" if forward else "backward", tail)


def plan(track):
    """[(里程, 指令, 名稱)]"""
    out = []
    for name, ra, sa, rb, sb, radius in CROSSOVERS:
        sa = snap(track, sa)
        sb = snap(track, nearest(track, rb, spot(track, sb)[0]))
        (p, ya, hp), (q, yb, hq) = spot(track, sa), spot(track, sb)
        ends = []
        for p0, h0, other in ((p, hp, q), (q, hq, p)):         # 兩端都朝對方走
            ahead = (other - p0) @ (math.cos(h0), math.sin(h0)) > 0
            h0 = h0 if ahead else h0 + math.pi
            ends.append((p0, h0, side_of(p0, h0, other), ahead))
        (p, hp, tp, fp), (q, hq, tq, fq) = ends

        chord = math.atan2(*(q - p)[::-1])

        def miss(extra):
            """中間直線比兩端連線再偏 extra 時,兩段圓弧末端的 (橫向誤差, 間距, 弧長, 弧長)"""
            h = chord + tp * extra
            va, vb = (radius * t * math.remainder(k - own, math.tau) for k, own, t in ((h, hp, tp), (h + math.pi, hq, tq)))
            d = arc(q, hq, tq, radius, vb)[0] - arc(p, hp, tp, radius, va)[0]
            return math.cos(h) * d[1] - math.sin(h) * d[0], d @ (math.cos(h), math.sin(h)), va, vb

        tries = np.radians(np.arange(0, 20, .1))
        found = next((k for k in zip(tries, tries[1:]) if miss(k[0])[0] * miss(k[1])[0] <= 0), None)
        _, gap, va, vb = miss(brentq(lambda k: miss(k)[0], *found)) if found else (0, 0, 0, 0)
        if min(va, vb, gap) <= 0:
            sys.exit(f"{name} 解不出來,把半徑改小")
        a, b = arc(p, hp, tp, radius, va)[0], arc(q, hq, tq, radius, vb)[0]
        tail, middle = gap / 2, (ya + yb) / 2
        line = [arc(p, hp, tp, radius, w)[0] for w in np.linspace(0, va, 10)]
        line += [a + (b - a) * k for k in np.linspace(0, 1, max(3, round(gap / 6)))[1:-1]]
        line += [arc(q, hq, tq, radius, w)[0] for w in np.linspace(vb, 0, 10)]
        PATHS.append((name, ra, rb, np.array([(x, middle, z) for x, z in line])))
        for s, y, v, t, f in ((sa, ya, va, tp, fp), (sb, yb, vb, tq, fq)):
            out.append((s, command(radius, t, v, (middle - y) / (v + tail), f, tail), name))
        print("%s 里程 %.0f→%.0f 轉角 %.1f/%.1f 直線 %.1f 中點 %s 高 %.2f/%.2f" % (
            name, sa, sb, math.degrees(va / radius), math.degrees(vb / radius), gap, ((a + b) / 2).round(1), ya, yb))
    for name, route, s, (x, y, z), radius in SIDINGS:
        s = snap(track, s)
        p, y0, h = spot(track, s)
        q = np.array((x, z))
        ahead = (q - p) @ (math.cos(h), math.sin(h)) > 0
        h = h if ahead else h + math.pi
        t = side_of(p, h, q)

        def off(v):
            a, ha = arc(p, h, t, radius, v[0])
            return [math.cos(ha) * (q - a)[1] - math.sin(ha) * (q - a)[0]]

        v = float(fsolve(off, [radius * .08])[0])
        tail = math.hypot(*(q - arc(p, h, t, radius, v)[0]))
        out.append((s, command(radius, t, v, (y - y0) / (v + tail), ahead, tail), name))
        print("%s 里程 %.0f 轉角 %.1f 直線 %.1f" % (name, s, math.degrees(v / radius), tail))
    return out


def insert(lines, track, items, newline):
    """由後往前切,行號才不會跑掉"""
    for s, text, name in sorted(items, key=lambda i: -i[0]):
        start, g, _ = next(t for t in track if t[0] <= s < t[0] + t[1].length)
        i, k = g.source_line_number - 1, (s - start) / g.length
        words = lines[i].split()
        if (s - start) < .01 or g.length - (s - start) < .01:       # 重跑時已經切開
            i += s - start > .01
            lines[i:i] = [MARK + name + newline, text + newline]
            continue
        if words[0] not in ("straight", "curve"):
            sys.exit(f"第 {i + 1} 行不是軌道: {lines[i]}")
        at = 1 if words[0] == "straight" else 2                 # 直線切長度,彎道切角度;坡度照舊
        full = float(words[at])
        # 同一段可能切兩次:先切後面那刀,之後這一行只剩前半
        done = getattr(g, "cut", 1.0)
        size = "%.3f" if at == 1 else "%.6f"
        first, second = words[:], words[:]
        first[at], second[at] = size % (full * k / done), size % (full * (1 - k / done))
        g.cut = k
        end = i + 1
        while end < len(lines) and lines[end].split(" ")[0].strip() not in ("straight", "curve", "start", "vbranch"):
            end += 1
        # 相對座標的原點是「最後一段軌道的起點」,跟在後面的物件要移到前半段之後,位置才不會變
        follow = lines[i + 1:end]
        while follow and (not follow[-1].strip() or follow[-1].startswith("#")):
            follow.pop()                                        # 空行與下一段的說明留在原處
        moved = [x for x in follow if x.split(" ")[0].strip() in RELATIVE or x.startswith("#")]
        if not any(not x.startswith("#") for x in moved):
            moved = []
        stay = [x for x in lines[i + 1:end] if not any(x is m for m in moved)]
        lines[i:end] = [" ".join(first) + newline, *moved, MARK + name + newline, text + newline,
                        " ".join(second) + newline, *stay]
    return lines


def dense(points, step=.5):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(points[:, [0, 2]], axis=0).T))]
    s = np.linspace(0, d[-1], max(2, round(d[-1] / step) + 1))
    return np.column_stack([np.interp(s, d, points[:, i]) for i in range(3)])


def beam(a, b, width, bottom, high, texture, uv):
    """由 a 到 b(x y z)的長方塊,bottom 是底面相對 y 的高度"""
    d = b - a
    flat = math.hypot(d[0], d[2])
    m = (a + b) / 2
    return "building %.2f %.3f %.2f %.2f %.2f 0 %.2f %.2f %.2f 沿線/%s %s" % (
        m[0], m[1] + bottom, m[2], math.degrees(math.atan2(d[1], flat)), math.degrees(math.atan2(d[0], d[2])),
        width, flat + .1, high, texture, uv(flat))


def parapet(a, b):
    return beam(a, b, .2, -1.0, 1.75, "高架護欄.png", lambda n: "0 0 0 2 %d 3" % (4 * max(1, round(n / 3.6))))


def concrete(length):
    return "0 0 0 2 %.2f %.2f" % (2.7, 3 * length / 8)


def runs(flags):
    """連續為真的 [起, 訖] 索引"""
    out, k = [], 0
    while k < len(flags):
        if flags[k]:
            m = k
            while m + 1 < len(flags) and flags[m + 1]:
                m += 1
            out.append((k, m))
            k = m
        k += 1
    return out


def decks(track):
    """高架剪式交叉軌的橋面與護欄;回傳 (指令, 補滿的範圍 [(軌道a 點, 軌道b 點)])"""
    out, filled = [], []
    lines = {r: dense(np.concatenate([np.array(g.points) for _, g, k in track if k == r])) for r in {t[2] for t in track}}
    trees = {r: cKDTree(v[:, [0, 2]]) for r, v in lines.items()}
    for name in DECKS:
        group = [p for p in PATHS if p[0] == name]
        ra, rb = group[0][1], group[0][2]
        branch = [dense(p[3]) for p in group]
        near = [cKDTree(b[:, [0, 2]]) for b in branch]
        # 沿軌道 a 每 2 公尺一個橫斷面,找出各軌道的側移,相鄰橋面空隙小的地方補滿
        base = lines[ra]
        hit = trees[ra].query(np.concatenate(branch)[:, [0, 2]])
        lo, hi = hit[1].min(), hit[1].max()             # 整條岔軌,單條渡線只有一端靠近軌道 a
        sections = []
        for i in range(lo, hi + 1, 4):
            p = base[i, [0, 2]]
            f = base[min(i + 1, len(base) - 1), [0, 2]] - base[i - 1, [0, 2]]
            f /= np.hypot(*f)
            left = np.array((f[1], -f[0]))
            across = []
            for pts in [lines[rb], *branch]:
                v = pts[:, [0, 2]] - p
                k = np.abs(v @ f)
                k[np.hypot(*v.T) > 25] = 99
                if k.min() < .6:
                    across.append(v[k.argmin()] @ left)
            if not across:
                continue
            far = across[0]
            side = 1 if far > 0 else -1
            inner = sorted([0.0, *(side * c for c in across)])
            pairs = [(a, b) for a, b in zip(inner, inner[1:]) if b - a - 4 < OPEN]
            sections.append((p, left * side, base[i, 1], f, pairs, len(pairs) == len(inner) - 1))
        area, full = [], []
        for n, (p, l, y, f, pairs, whole) in enumerate(sections):
            for u, v in pairs:
                area += [p + l * k for k in np.linspace(u, v, 12)]
                if v - u > 3.8:
                    m = p + l * (u + v) / 2
                    ends = [np.array((q[0], y, q[1])) for q in (m - f * 1.05, m + f * 1.05)]
                    out.append(beam(*ends, v - u - 3.8, -1.06 - .004 * (n % 2), 1.0, "混凝土長面.jpg", concrete))
            if whole:
                full.append((p + l * pairs[-1][1] / 2, y))
        for (x, z), y in full[6::12]:                           # 橋墩
            out.append("cylinder %.2f -.8 %.2f 0 0 0 1.1 %.2f 沿線/素面.png 0 0 0 2 8 6" % (x, z, y - .2))
        area_tree = cKDTree(area)
        filled.append(area_tree)
        # 沒有補滿的地方:橋面沿岔軌鋪,外側加護欄
        for n, pts in enumerate(branch):
            d = np.gradient(pts[:, [0, 2]], axis=0)
            d /= np.hypot(*d.T)[:, None]
            for a, b in zip(range(0, len(pts), 12), [*range(12, len(pts), 12), len(pts) - 1]):
                if b > a:
                    out.append(beam(pts[a], pts[b], 4.0, -1.09 - .004 * n, 1.0, "混凝土長面.jpg", concrete))
            for s in (-1, 1):
                edge = pts[:, [0, 2]] + np.column_stack([d[:, 1], -d[:, 0]]) * 2.1 * s
                others = [t for k, t in enumerate(near) if k != n] + [trees[r] for r in trees]
                free = area_tree.query(edge)[0] > 1.6
                for t in others:
                    free &= t.query(edge)[0] > 2.2         # 正線自己的護欄在 2.12
                for a, b in runs(free):
                    for c in range(a, b, 12):
                        e = min(c + 12, b)
                        if e - c > 1:
                            q = np.column_stack([edge[:, 0], pts[:, 1], edge[:, 1]])
                            out.append(parapet(q[c], q[e]))
    return out, filled


def trim(filled):
    """把岔軌經過處(與補滿的橋面內)的細長構件截斷"""
    tree = cKDTree(np.concatenate([dense(p[3])[:, [0, 2]] for p in PATHS]))
    level = np.concatenate([dense(p[3])[:, 1] for p in PATHS])
    total = {}
    for name in TRIM_FILES:
        text = open(name, encoding="utf-8", newline="").read()
        out = []
        for line in text.splitlines(keepends=True):
            w = line.split()
            kind = w[10].split("/")[-1].split(".")[0] if len(w) >= 17 and w[0] == "building" else ""
            if kind not in TRIM or float(w[7]) > .7 or float(w[8]) < 1:
                out.append(line)
                continue
            clear, scale = TRIM[kind]
            x, y, z, rx, ry, _, _, length = map(float, w[1:9])
            e = np.array((math.sin(math.radians(ry)), math.cos(math.radians(ry))))
            t = np.linspace(-length / 2, length / 2, max(2, round(length / .25) + 1))
            pts = np.array((x, z)) + t[:, None] * e
            gap, k = tree.query(pts)
            keep = (gap > clear) | (np.abs(level[k] - y) > 2.5)
            if kind in ("高架護欄", "混凝土長面", "電纜架", "金屬隔音板"):
                for area in filled:                             # 補滿的橋面上只留外側的護欄
                    keep &= area.query(pts)[0] > .75
            if keep.all():
                out.append(line)
                continue
            total[kind] = total.get(kind, 0) + 1
            for a, b in runs(keep):
                size = t[b] - t[a]
                if size < 1:
                    continue
                v, c = w[:], (t[a] + t[b]) / 2
                v[1], v[3] = "%.2f" % (x + c * e[0]), "%.2f" % (z + c * e[1])
                v[2] = "%.3f" % (y + c * math.sin(math.radians(rx)))
                v[8], v[scale] = "%.2f" % size, "%.2f" % max(.01, float(w[scale]) * size / length)
                out.append(" ".join(v) + line[len(line.rstrip("\r\n")):])
        if "".join(out) != text:
            open(name, "w", encoding="utf-8", newline="").write("".join(out))
    print("截斷", total)


def deck_main():
    original = open(SCENE, encoding="utf-8", newline="").read()
    newline = "\r\n" if "\r\n" in original else "\n"
    with contextlib.redirect_stdout(io.StringIO()):
        track = load([original])
        plan(track)
    out, filled = decks(track)
    head = ["#高架剪式交叉軌的橋面、護欄(世界座標子場景):北投站北側、淡水站前", "#由 tools/scene_gen/turnouts.py --deck 產生,橋墩位置為示意"]
    out.sort(key=lambda s: s.split("沿線/")[1].split()[0])
    open(DECK_FILE, "w", encoding="utf-8", newline="").write("\n".join(head + out) + "\n")
    print(DECK_FILE, len(out))
    trim(filled)
    if "import " + DECK_FILE not in original:
        key = next(x for x in original.splitlines() if x.startswith("import 高架橋_民權西路至北投_校正.txt"))
        open(SCENE, "w", encoding="utf-8", newline="").write(
            original.replace(key, key + newline + "import " + DECK_FILE + " 25.0657556 121.5181223"))


def main():
    original = open(SCENE, encoding="utf-8", newline="").read()
    newline = "\r\n" if "\r\n" in original else "\n"
    lines, skip = [], False
    for line in original.splitlines(keepends=True):
        if line.startswith(MARK):
            skip = True
        elif skip and line.startswith("vbranch"):
            skip = False
        else:
            lines.append(line)
    try:
        track = load(lines)
        ends = [np.array(t[1].points[-1]) for t in track]
        lines = insert(lines, track, plan(track), newline)
        after = load(lines)
        moved = max(np.abs(np.array([t[1].points[-1] for t in after]) - e).sum(1).min() for e in ends)
        print("軌道段", len(track), "→", len(after), "原段落末端最大位移 %.4f" % moved)
        if moved > .02:
            sys.exit("線形被動到了,不寫入")
        done = "--dry" not in sys.argv
    except BaseException:
        done = False
        raise
    finally:
        if not done:
            open(SCENE, "w", encoding="utf-8", newline="").write(original)


if __name__ == "__main__":
    deck_main() if "--deck" in sys.argv else main()
