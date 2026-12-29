"""bc.json:藍海線(濱海沙崙到淡水漁人碼頭)兩個方向的線形。

用法: python tools/scene_gen/bc_fit.py 藍海線走廊的Overpass.json
正線的 OSM 折線由 dh_fit.fit 擬合;濱海沙崙站月台段直接沿用綠山線(dh.json)的線形,離站後用兩段大半徑圓弧接上,兩線的鋼軌才會重合。
里程 0 = 綠山線里程 6000。改了要重跑 bc.py 與其後的程式。資料: © OpenStreetMap contributors (ODbL)
"""
import json
import math
import sys

import numpy as np
from scipy.optimize import fsolve
from scipy.spatial import cKDTree

import dh
import dh_fit

WAYS = {"out": (398740462, 605463615, 605463616), "in": (605463612, 605463617, 605463618)}   # 都由濱海沙崙往漁人碼頭排
BEGIN, SPLIT = 6000.0, 6060.0                    # 沿用綠山線的里程範圍
JOIN = 80.0                                      # 接合圓弧的長度


def polyline(ways, ids):
    points = []
    for number in ids:
        part = [dh_fit.world(p["lat"], p["lon"]) for p in ways[number]["geometry"]]
        if points and math.dist(points[-1], part[-1]) < math.dist(points[-1], part[0]):
            part.reverse()
        points += part
    points = np.array(points)
    return points[np.r_[True, np.hypot(*np.diff(points, axis=0).T) > 0.05]]


def cut(route, first, last):
    """取路線里程 first 到 last 的一段"""
    line, s, seg = dh.trace(route, 0.25), 0.0, []
    for length, k in route["seg"]:
        a, b = max(s, first), min(s + length, last)
        s += length
        if b - a > 0.01:
            seg.append([b - a, k])
    return [float(np.interp(first, line[:, 0], line[:, i])) for i in (1, 2, 3)], seg


def link(a, b):
    """姿態 a 到 b(x, z, 航向)的兩段圓弧"""
    size = math.dist(a[:2], b[:2])

    def miss(v):
        x, z, h = a
        for k in v[:2] / 1e4:
            x, z = dh_fit.pos(x, z, h, k, v[2])
            h += k * v[2]
        return x - b[0], z - b[1], (h - b[2]) * 100
    k1, k2, length = fsolve(miss, (0.1, 0.1, size / 2), xtol=1e-12)
    assert max(map(abs, miss(np.array((k1, k2, length))))) < 1e-6, "接合不收斂"
    print("接合圓弧半徑", [round(1e4 / k) for k in (k1, k2)])
    return [[length, k1 / 1e4], [length, k2 / 1e4]]


def main():
    ways = {e["id"]: e for e in json.load(open(sys.argv[1], encoding="utf-8"))["elements"] if e["type"] == "way" and "geometry" in e}
    result = {"source": "© OpenStreetMap contributors (ODbL);out=濱海沙崙往淡水漁人碼頭、in=淡水漁人碼頭往濱海沙崙,[長度, 曲率],由 bc_fit.py 產生"}
    lead = np.arange(5990.0, 6056.0, 4.0)
    for way in ("out", "in"):
        head = np.array([dh.at(s)[0] if way == "out" else dh.off(s, dh.gap(s)) for s in lead])
        points = np.vstack([head, polyline(ways, WAYS[way])])
        points = points if way == "out" else points[::-1]
        start, lengths, bends, error, _, _ = dh_fit.fit(points, dh_fit.PENALTY)
        print(way, "段", len(lengths), "長 %.1f" % lengths.sum(), "偏差 中位 %.2f 最大 %.2f" % (np.median(error), error.max()))
        raw = {"start": [float(v) for v in start], "seg": [[float(a), float(b)] for a, b in zip(lengths, bends)]}
        line, green = dh.trace(raw, 0.25), dh.trace(dh.D[way], 0.25)
        tree = cKDTree(green[:, 1:3])
        near = lambda s: green[tree.query(dh.at(s)[0] if way == "out" else dh.off(s, dh.gap(s)))[1]]
        a, b = near(BEGIN), near(SPLIT)
        turn = lambda pose, ref: [pose[0], pose[1], pose[2] + 2 * math.pi * round((ref - pose[2]) / (2 * math.pi))]
        if way == "out":
            _, first = cut(dh.D[way], a[0], b[0])
            mine = cKDTree(line[:, 1:3]).query(b[1:3])[1]
            middle, rest = cut(raw, line[mine, 0] + JOIN, line[-1, 0])
            seg = first + link(list(b[1:4]), turn(middle, b[3])) + rest
            begin = list(a[1:4])
        else:
            mine = cKDTree(line[:, 1:3]).query(b[1:3])[1]
            begin, first = cut(raw, 0, line[mine, 0] - JOIN)
            end = line[np.argmin(np.abs(line[:, 0] - line[mine, 0] + JOIN)), 1:4]
            end = [float(np.interp(line[mine, 0] - JOIN, line[:, 0], line[:, i])) for i in (1, 2, 3)]
            _, last = cut(dh.D[way], b[0], a[0])
            seg = first + link(end, turn(b[1:4], end[2])) + last
        result[way] = {"start": [round(float(begin[0]), 4), round(float(begin[1]), 4), round(float(begin[2]), 8)],
                       "seg": [[round(float(u), 4), round(float(v), 10)] for u, v in seg]}
        final = dh.trace(result[way])
        print("  全長 %.1f" % final[-1, 0], "與綠山線月台段最大差 %.3f" % max(cKDTree(final[:, 1:3]).query(near(s)[1:3])[0] for s in np.arange(6002, 6059, 0.5)))
    with open(dh.SP + "/bc.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
