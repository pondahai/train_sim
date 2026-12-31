"""1904 場景裡的捷運淡水站:站體直接匯入 淡水站.txt,站外的高架與軌道從淡水線既有子場景擷取(原檔不改)。

由 ts.py 呼叫。軌道只供觀看,不能行駛。1904 年還沒有捷運,和輕軌、大橋一樣是現代元素。
"""
import functools
import math
import re

import numpy as np
from scipy.spatial import cKDTree

import scene_cli

GROUND = -0.45                                   # 站區與軌道旁整平的場景高度(站前廣場面 -0.33、站體底 -0.40)
PAD = (-41.0, 41.0, 4.0, 285.0)                  # 站體與站前廣場的範圍:站內座標,x 往左為正、z 為行進方向
SOURCES = {                                      # 從哪個檔擷取哪些貼圖
    "路基_北投至淡水.txt": ("道碴", "混凝土長面", None),
    "道岔橋面.txt": ("混凝土長面", "素面", "高架護欄"),
    "軌旁_北投至淡水.txt": ("道碴枕木",),
    "近軌_民權西路至淡水_校正.txt": ("道碴", "直結道床", "第三軌護蓋", "護蓋支腳", "電纜架", "電纜溝蓋"),
    "紅樹林淡水_軌旁.txt": ("隔音牆_藍黃",),
}


class Station:
    def __init__(self, green, tram, reach):
        """tram:輕軌中線的 cKDTree;離輕軌超過 reach 的軌道不畫"""
        self.green = green
        self.lines = []
        for path in green.metro_lines():
            near = np.flatnonzero(tram.query(path[:, [0, 2]])[0] < reach)
            self.lines.append(path[near[0]:near[-1] + 1])
        self.tree = cKDTree(np.vstack([p[:, [0, 2]] for p in self.lines]))
        text = open("scene.txt", encoding="utf-8").read().splitlines()
        stop = next(i for i, l in enumerate(text) if l.startswith("import 淡水站.txt"))
        number = 1 + max(i for i in range(stop) if re.match(r"(straight|curve)\s", text[i]))
        with green.quiet():
            scene, _ = scene_cli.parse("scene.txt")
        segment = next(s for s in scene.track.segments if s.source_line_number == number)
        heading = segment.start_angle_rad
        self.start, self.turn = np.array(segment.start_pos), math.degrees(heading) - 90
        self.origin = self.start[[0, 2]]
        self.front = np.array((math.cos(heading), math.sin(heading)))
        self.left = np.array((self.front[1], -self.front[0]))
        self.branches = [np.array(b["points"]) for s in scene.track.segments for b in s.visual_branches
                         if self.tree.query(np.array(b["points"])[:, [0, 2]])[0].max() < 6]

    def pad(self, points):
        """離站區(含廣場)多遠,在裡面為 0"""
        q = np.atleast_2d(points) - self.origin
        x, z = q @ self.left, q @ self.front
        return np.hypot(np.maximum(np.maximum(PAD[0] - x, x - PAD[1]), 0), np.maximum(np.maximum(PAD[2] - z, z - PAD[3]), 0))

    def away(self, points):
        """離捷運軌道中線或站區多遠"""
        return np.minimum(self.tree.query(np.atleast_2d(points))[0], self.pad(points))

    def grade(self, points, height, ease):
        """軌道旁與站區整平;原本較高的往外挖成坡,較低的填成路堤"""
        d = np.minimum(self.tree.query(points)[0], self.pad(points) + 8)
        cut = np.minimum(height, GROUND + 0.5 * np.maximum(d - 14, 0))
        weight = 1 - ease(d, 14, 32)
        return np.where(height > GROUND, cut, height * (1 - weight) + GROUND * weight)

    def import_line(self):
        return "import 淡水站.txt %.4f %.4f %.4f %.5f" % (*self.start, self.turn)

    @functools.lru_cache(1)
    def rows(self, level):
        """level:查地面高度的函式;1904 年地面較低處把橋墩往下接長"""
        parts = {}
        for name, wanted in SOURCES.items():
            for row in open(name, encoding="utf-8"):
                t = row.split()
                if not t or t[0] not in ("building", "cylinder"):
                    continue
                texture = next((v for v in t if v.endswith((".png", ".jpg"))), None)
                if (texture and re.split(r"[/.]", texture)[-2]) not in wanted:
                    continue
                if self.tree.query((float(t[1]), float(t[3])))[0] < 6.5:
                    if t[0] == "cylinder":
                        low = min(float(t[2]), float(level((float(t[1]), float(t[3])))[0]) - 0.8)
                        t[2], t[8] = "%.2f" % low, "%.2f" % (float(t[8]) + float(t[2]) - low)
                    parts.setdefault((t[0], texture or ""), []).append(" ".join(t))
        rail = []
        for path in [p[::4] for p in self.lines] + self.branches:
            path = path[:, :3]
            for p, q in zip(path, path[1:]):
                d = (q - p)[[0, 2]]
                size = math.hypot(*d)
                if size < 1e-3:
                    continue
                side, middle = np.array((d[1], -d[0])) / size, (p + q) / 2
                for u in (-0.75, 0.75):
                    x, z = middle[[0, 2]] + side * u
                    rail.append("building %.2f %.2f %.2f %.2f %.2f 0 0.16 %.2f 0.15 %s %s" % (
                        x, middle[1] + 0.1, z, math.degrees(math.atan2(q[1] - p[1], size)), math.degrees(math.atan2(*d)), size + 0.05,
                        self.green.BRIGHT, self.green.PLAIN))
        out = ["#高架、路基與道床(擷取自淡水線的子場景)"]
        for key in sorted(parts):
            out += parts[key]
        return out + ["#鋼軌(含站前剪式交叉軌)"] + rail

    def footing(self):
        """站前廣場鋪面下的基座:1904 年河邊地勢較低,鋪面下補實"""
        rows = ["#站前廣場基座"]
        for row in open("淡水站.txt", encoding="utf-8"):
            t = row.split()
            if len(t) > 10 and t[0] == "building" and t[10].endswith("廣場磚.png") and float(t[2]) < -7:
                x, z = self.origin + self.left * float(t[1]) + self.front * float(t[3])
                rows.append("building %.2f %.2f %.2f 0 %.2f 0 %s %s 3.0 沿線/混凝土長面.jpg 0 0 0 2 %.1f 3" % (
                    x, self.start[1] + float(t[2]) - 2.9, z, -self.turn, t[7], t[8], float(t[7]) / 2))
        return rows
