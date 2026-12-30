"""
竹圍站前後約 1.9 公里的線形:由 2024 年正射影像上的第三軌護蓋位置重新擬合兩軌,改寫 scene.txt。

護蓋貼近地面,不受車頂、屋頂那種拍攝角度的偏移影響;護蓋中線離軌道中心 1.47 公尺。
站南、站北路段的護蓋在兩軌之間,站北岔軌區在兩軌外側。往淡水軌在車站內被屋頂遮住,用往象山軌減去內插的軌距。
頭尾的位置與航向固定不變,所以前後的軌道、車站都不會移動;頭尾約 150~200 公尺由原線形漸漸接到實測位置。

用法: python tools/scene_gen/zw_fit.py [--dry]    改寫 scene.txt 的軌道
      python tools/scene_gen/zw_fit.py --bed      把道碴、枕木、草地、樹移到新線形旁;lay.py、gnd.py 重跑後要再跑一次
資料在 zw.json(舊往淡水軌上的里程、側移,以及舊線形);改軌道只能對還沒改過的 scene.txt 執行一次,重跑前先還原 scene.txt。
之後依序跑 turnouts.py → via.py → near.py → turnouts.py --deck。
"""
import json
import math
import os
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
STEP = 1.0
PIECE = 45.0                                    # 先切成這麼長的小段,再合併
TOLERANCE = 0.20                                # 合併小段時,線形最多可以移動多少公尺


def walk(x, z, h, pieces):
    """[(長度, 曲率)] → 每公尺一點 (x, z, 航向),最後一點是終點"""
    out = []
    for length, k in pieces:
        n = max(1, round(length / STEP))
        d = length / n
        for _ in range(n):
            out.append((x, z, h))
            chord = d if abs(k * d) < 1e-9 else 2 * math.sin(k * d / 2) / k
            x += math.cos(h + k * d / 2) * chord
            z += math.sin(h + k * d / 2) * chord
            h += k * d
    out.append((x, z, h))
    return np.array(out)


def solve(start, end, target, weight, lengths, guess=None):
    """target: 實測點 (x, z);end: 必須到達的 (x, z, 航向)"""
    tree = cKDTree(target)
    lengths = np.asarray(lengths, float)

    def residual(v):
        path = walk(*start, np.column_stack([lengths * v[-1], v[:-1] / 1000]))
        lat = []
        kd = cKDTree(path[:, :2])
        i = kd.query(target)[1]
        d = target - path[i, :2]
        lat = (d[:, 0] * np.sin(path[i, 2]) - d[:, 1] * np.cos(path[i, 2])) * weight
        e = path[-1]
        stop = [(e[0] - end[0]) * 300, (e[1] - end[1]) * 300, math.remainder(e[2] - end[2], math.tau) * 3e4]
        smooth = np.diff(v[:-1]) * .25
        return np.concatenate([lat, stop, smooth])

    v0 = np.r_[np.zeros(len(lengths)), 1.0] if guess is None else guess
    r = least_squares(residual, v0, x_scale=np.r_[np.ones(len(lengths)), .001], max_nfev=60)
    return r.x, residual(r.x)[:len(target)] / weight


def fit(start, end, target, weight, total, guess_path):
    n = round(total / PIECE)
    lengths = np.full(n, total / n)
    k0 = np.interp((np.arange(n) + .5) * total / n, *guess_path)
    v, off = solve(start, end, target, weight, lengths, np.r_[k0 * 1000, 1.0])
    solid = weight >= 1
    print("  小段 %d 誤差最大 %.2f 均方根 %.2f" % (n, np.abs(off[solid]).max(), np.sqrt((off[solid] ** 2).mean())))
    first = off
    while len(lengths) > 6:                     # 每次合併曲率最接近的兩段
        order = np.argsort(np.abs(np.diff(v[:-1])) * np.sqrt(np.minimum(lengths[1:], lengths[:-1])))
        for i in order[:3]:
            a, b = lengths[i], lengths[i + 1]
            trial = np.r_[lengths[:i], a + b, lengths[i + 2:]]
            guess = np.r_[v[:i], (v[i] * a + v[i + 1] * b) / (a + b), v[i + 2:]]
            w, o = solve(start, end, target, weight, trial, guess)
            if np.abs(o - first).max() < TOLERANCE:
                lengths, v, off = trial, w, o
                break
        else:
            break
    print("  合併成 %d 段,誤差最大 %.2f 均方根 %.2f 最小半徑 %.0f" % (
        len(lengths), np.abs(off[solid]).max(), np.sqrt((off[solid] ** 2).mean()), 1000 / np.abs(v[:-1]).max()))
    return lengths * v[-1], v[:-1] / 1000


def commands(lengths, curvature, turn):
    """turn: 總轉角(度),捨入誤差併入最後一段"""
    out, done = [], 0.0
    # 角度小的彎道在 track.py 只取頭尾兩點,會被拉直;弦與弧差超過 6 公分的切成幾段
    parts = [max(1, math.ceil(length * math.sqrt(abs(k) / 8 / .06))) if abs(length * k) < math.radians(3) else 1
             for length, k in zip(lengths, curvature)]
    lengths, curvature = np.repeat(lengths / np.array(parts), parts), np.repeat(curvature, parts)
    for i, (length, k) in enumerate(zip(lengths, curvature)):
        angle = round(math.degrees(length * k), 6)
        if i == len(lengths) - 1:
            angle = round(turn - done, 6)
        done += angle
        out.append("curve %.3f %.6f" % (length / abs(math.radians(angle)), angle))
    return out


BEDS = ("路基_北投至淡水.txt", "軌旁_北投至淡水.txt")
MOVED = "#竹圍站前後已移到新線形(tools/scene_gen/zw_fit.py)"


def bed():
    """道碴、枕木依新軌道重鋪;軌道 14 公尺內的草地、樹跟著最近的軌道平移"""
    sys.path[:0] = ["tools", "."]
    import scene_cli
    old = []
    for o in json.load(open(os.path.join(HERE, "zw.json"), encoding="utf-8"))["old"]:
        old.append(walk(*o["start"], [(length, math.radians(angle) / length) for length, angle in o["pieces"]]))
    scene, _ = scene_cli.parse("scene.txt")
    new = []
    for route, o in zip(scene_cli.split_routes(scene), old):
        points = np.array([(*g.get_position_orientation(t)[0][[0, 2]], *g.get_position_orientation(t)[1][:2])
                           for _, g in route for t in np.arange(0, g.length, .5)])
        i = [np.hypot(points[:, 0] - p[0], points[:, 1] - p[1]).argmin() for p in (o[0], o[-1])]
        new.append(points[i[0]:i[1] + 1])
    trees = [cKDTree(o[:, :2]) for o in old]
    fresh = [cKDTree(n[:, :2]) for n in new]

    def locate(x, z):
        """最近的舊軌道 (軌道, 距離, 點號)"""
        return min(((w, *t.query((x, z))) for w, t in enumerate(trees)), key=lambda q: q[1])

    def shift(x, z):
        w, _, i = locate(x, z)
        px, pz, h = old[w][i]
        q = new[w][fresh[w].query((px, pz))[1]]
        lat = (q[0] - px) * math.sin(h) - (q[1] - pz) * math.cos(h)
        return x + lat * math.sin(h), z - lat * math.cos(h)

    def lay(width, low, high, texture, uv, step):
        """沿新軌道鋪一條;航向變化大的地方切短"""
        out = []
        for w, n in enumerate(new):
            a = 0
            while a < len(n) - 1:
                b = min(a + int(step * 2), len(n) - 1)
                while b - a > 12:
                    m = n[(a + b) // 2, :2]
                    if np.hypot(*(m - (n[a, :2] + n[b, :2]) / 2)) < .05:
                        break
                    b -= 4
                p, q = n[a, :2], n[b, :2]
                length = math.hypot(*(q - p))
                out.append("building %.2f %g %.2f 0 %.2f 0 %g %.2f %g 沿線/%s %s" % (
                    (p[0] + q[0]) / 2, low, (p[1] + q[1]) / 2, math.degrees(math.atan2(q[0] - p[0], q[1] - p[1])),
                    width, length + (.4 if width > 3 else .06), high, texture, uv(length, len(out))))
                a = b
        return out

    fixed = [("道碴.png", lay(4.2, -.8, .8, "道碴.png", lambda n, k: "%.1f %.1f 0 2 7 %.1f" % (k * .37 % 1, k * .61 % 1, n * 1.25), 12)),
             ("道碴枕木.png", lay(2.6, .075, .05, "道碴枕木.png", lambda n, k: "0 0 0 2 4 %.2f" % (3 * n / 2.8), 48))]
    for name, (texture, strips) in zip(BEDS, fixed):
        raw = open(name, encoding="utf-8", newline="").read()
        newline = "\r\n" if "\r\n" in raw else "\n"
        lines = raw.split(newline)
        if MOVED in lines:
            print(name, "已經移過,略過")
            continue
        out, placed, moved, gone = [], False, 0, 0
        for line in lines:
            t = line.split()
            if len(t) > 4 and t[0] in ("building", "tree"):
                x, z = float(t[1]), float(t[3])
                w, d, i = locate(x, z)
                inner = 2 < i < len(old[w]) - 3
                if t[0] == "building" and t[10].endswith("/" + texture) and d < 1:
                    half, a = float(t[8]) / 2, math.radians(float(t[5]))
                    ends = [locate(x + s * half * math.sin(a), z + s * half * math.cos(a)) for s in (-1, 1)]
                    if inner and all(e[1] < 1 for e in ends):
                        gone += 1
                        if not placed:
                            out += strips
                            placed = True
                        continue
                elif inner and d < 14 and (t[0] == "tree" or "草地" in line):
                    x, z = shift(x, z)
                    if t[0] == "building":                      # 方向也跟著轉
                        half, a = float(t[8]) / 2, math.radians(float(t[5]))
                        ox, oz = float(t[1]), float(t[3])
                        p, q = (shift(ox + s * half * math.sin(a), oz + s * half * math.cos(a)) for s in (-1, 1))
                        t[5] = "%.2f" % math.degrees(math.atan2(q[0] - p[0], q[1] - p[1]))
                    t[1], t[3] = "%.2f" % x, "%.2f" % z
                    line = " ".join(t)
                    moved += 1
            out.append(line)
        out.insert(1, MOVED)
        open(name, "w", encoding="utf-8", newline="").write(newline.join(out))
        print(name, "重鋪", gone, "→", len(strips) if placed else 0, "平移", moved)


def main():
    if "--bed" in sys.argv:
        return bed()
    sys.path[:0] = ["tools", "."]
    import scene_cli
    data = json.load(open(os.path.join(HERE, "zw.json"), encoding="utf-8"))
    scene, _ = scene_cli.parse("scene.txt")
    routes = scene_cli.split_routes(scene)
    raw = open("scene.txt", encoding="utf-8", newline="").read()
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(newline)
    axis = np.array([(d + t, *g.get_position_orientation(t)[0][[0, 2]], *g.get_position_orientation(t)[1][:2])
                     for d, g in routes[0] if d < 16500 and d + g.length > 14300 for t in np.arange(0, g.length, .5)])

    def world(points):
        p = np.array(points)
        x, z, c, s = (np.interp(p[:, 0], axis[:, 0], axis[:, i]) for i in range(1, 5))
        return np.column_stack([x + p[:, 1] * s, z - p[:, 1] * c])

    edits = []
    for name, route, first in (("往淡水", 0, data["first_out"]), ("往象山", 1, data["first_in"])):
        segments = [(d, g) for d, g in routes[route] if first <= g.source_line_number <= first + data["span"]]
        a = next(i for i, (_, g) in enumerate(segments) if lines[g.source_line_number - 1] == data["from"][route])
        b = next(i for i, (_, g) in enumerate(segments) if lines[g.source_line_number - 1] == data["to"][route])
        part = segments[a:b + 1]
        total = sum(g.length for _, g in part)
        turn = sum(g.angle_deg for _, g in part)
        head = part[0][1]
        start = (head.points[0][0], head.points[0][2], head.start_angle_rad)
        tail = part[-1][1]
        end = (tail.points[-1][0], tail.points[-1][2], start[2] + math.radians(turn))
        along = np.cumsum([0] + [g.length for _, g in part])
        kv = [math.radians(g.angle_deg) / g.length for _, g in part]
        s = np.arange(0, total, 5.0)
        k = np.array([kv[min(np.searchsorted(along, q, "right") - 1, len(kv) - 1)] for q in s])
        k = np.convolve(np.pad(k, 8, "edge"), np.ones(17) / 17, "valid")
        target = world(data["out" if route == 0 else "in"])
        weight = np.ones(len(target))
        print(name, "行 %d-%d 長 %.2f 轉角 %.4f 實測點 %d" % (
            part[0][1].source_line_number, tail.source_line_number, total, turn, len(target)))
        lengths, curvature = fit(start, end, target, weight, total, (s, k))
        new = commands(lengths, curvature, turn)
        pieces = [(float(c.split()[1]) * abs(math.radians(float(c.split()[2]))),
                   math.copysign(1 / float(c.split()[1]), float(c.split()[2]))) for c in new]
        last = walk(*start, pieces)[-1]
        print("  終點誤差 %.4f m  長度差 %+.3f" % (math.hypot(last[0] - end[0], last[1] - end[1]), sum(p[0] for p in pieces) - total))
        edits.append((part[0][1].source_line_number - 1, tail.source_line_number, new))
        print("\n".join("    " + c for c in new))
    if "--dry" in sys.argv:
        return
    for i, j, new in sorted(edits, reverse=True):
        note = "#竹圍站前後線形:依正射影像擬合,由 tools/scene_gen/zw_fit.py 產生"
        lines[i:j] = [note, *new]
    open("scene.txt", "w", encoding="utf-8", newline="").write(newline.join(lines))


if __name__ == "__main__":
    main()
