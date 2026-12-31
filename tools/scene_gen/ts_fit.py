"""ts.json:淡海輕軌二期(淡水站到 V26A)兩個方向的線形,由 ts_points.json 的描點擬合。

用法: python tools/scene_gen/ts_fit.py
V26A 到淡水漁人碼頭站用一個彎道接到藍海線(bc.json)的月台軌道,接法沒有官方圖,是推定。
東段依官方 2020 年定線圖,西段沒有定線圖、走中正路中央(V24 以西的月台位置與軌距是推定)。改了要重跑 ts.py。
"""
import json
import math
import sys

import numpy as np
from scipy.spatial import cKDTree

import dh
import dh_fit

PENALTY = 0.0008
WHARF = 2415.0, 2445.0                           # 漁人碼頭站月台在 bc.json 的里程(同 bc.DETAILED["V26"])
RADIUS = {"out": 35.0, "in": 28.0}               # 往漁人碼頭向左彎:外側、內側軌道


def extend(way, route):
    """在 V26A 端接上直線、圓弧、直線,直到藍海線的軌道終點;in 是由漁人碼頭開來,先反過來算"""
    other = json.load(open(dh.SP + "/bc.json", encoding="utf-8"))[way]
    mine, wharf = dh.trace(route, 0.25), dh.trace(other, 0.25)
    if way == "in":
        flip = lambda line: np.c_[line[-1, 0] - line[::-1, 0], line[::-1, 1:3], line[::-1, 3] + math.pi]
        mine, wharf = flip(mine), flip(wharf)
    p, h = mine[-1, 1:3], mine[-1, 3]
    q, r = wharf[wharf[:, 0] < wharf[-1, 0] - 45][-1, 1:3], wharf[-1, 1:3]
    d, e = np.array((math.cos(h), math.sin(h))), (r - q) / np.hypot(*(r - q))
    turn = math.atan2(d[0] * e[1] - d[1] * e[0], d @ e)
    u, v = np.linalg.solve(np.column_stack([d, -e]), r - p)       # 交點:p + d*u = r + e*v,v 為負
    tangent = RADIUS[way] * math.tan(abs(turn) / 2)
    lead, tail = u - tangent, -v - tangent
    assert lead > 0 and tail > 45, "彎道排不下"
    print(way, "接漁人碼頭:直線 %.1f、轉 %.1f 度、直線 %.1f" % (lead, math.degrees(turn), tail))
    k = math.copysign(1 / RADIUS[way], turn)
    more = [[lead, 0.0], [abs(turn) * RADIUS[way], k], [tail, 0.0]]
    if way == "out":
        return {"start": route["start"], "seg": route["seg"] + more}
    return {"start": [float(r[0]), float(r[1]), math.atan2(-e[1], -e[0])], "seg": [[a, -b] for a, b in more[::-1]] + route["seg"]}


def wharf_station():
    line = dh.trace(json.load(open(dh.SP + "/bc.json", encoding="utf-8"))["out"], 0.25)
    x, z = (float(np.interp(sum(WHARF) / 2, line[:, 0], line[:, i])) for i in (1, 2))
    return ["V26", "淡水漁人碼頭", round(x, 1), round(z, 1), WHARF[1] - WHARF[0]]


def main():
    data = json.load(open(dh.SP + "/ts_points.json", encoding="utf-8"))
    result = {"source": data["source"], "stations": data["stations"] + [wharf_station()]}
    for way in ("out", "in"):
        points = np.array(data[way])
        points = points if way == "out" else points[::-1]
        start, lengths, bends, _, _, _ = dh_fit.fit(points, PENALTY)
        result[way] = {"start": [round(float(v), 8) for v in start], "seg": [[round(float(a), 4), round(float(b), 10)] for a, b in zip(lengths, bends)]}
        line = dh.trace(result[way], 0.5)
        error = cKDTree(line[:, 1:3]).query(points)[0]
        print(way, "段", len(lengths), "長 %.1f" % lengths.sum(), "偏差 中位 %.2f 最大 %.2f" % (np.median(error), error.max()), "最小半徑 %.0f" % (1 / np.abs(bends).max()),
              "半徑小於 60 的里程", [(int(s), int(1 / abs(k))) for s, k in zip(np.r_[0, lengths.cumsum()], bends) if abs(k) > 1 / 60])
        result[way] = extend(way, result[way])
        assert np.hypot(*(dh.trace(result[way])[-1 if way == "out" else 0, 1:3] - dh.trace(json.load(open(dh.SP + "/bc.json", encoding="utf-8"))[way])[-1 if way == "out" else 0, 1:3])) < 0.1
    with open(dh.SP + "/ts.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    a, b = dh.trace(result["out"]), dh.trace(result["in"])
    gap = cKDTree(b[:, 1:3]).query(a[:, 1:3])[0]
    print("兩軌相距", [(int(s), round(float(g), 1)) for s, g in zip(a[::100, 0], gap[::100])], "最小 %.2f" % gap.min())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
