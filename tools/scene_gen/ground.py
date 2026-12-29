"""紅樹林一帶的山坡高度 G(點),單位公尺,平地為 0。高程來自 hongshulin_dem.json(NASA SRTM)
與 tamsui_dem.json(國土測繪中心等高線)。

軌道、車站旁維持平地,往外漸漸接到實際地勢。淡水站周圍樓房密集,SRTM 會把樓高算進地面
(站東約 400 公尺處高出近 30 公尺),所以離終點 500 公尺內改用等高線,到 850 公尺漸漸換回 SRTM。
"""
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

_here = os.path.dirname(os.path.abspath(__file__))
STEP = 10.0
ZERO = 6.5                                       # 場景地面 0 對應的標高
# 保持平地的範圍:(x, z, 平地半徑, 恢復原坡的半徑)
FLAT = [(7150, 11050, 80, 130)]                  # 淡水殼牌倉庫(獨立場景,物件都在平地高度)


def _smooth(a, sigma):
    r = int(3 * sigma) + 1
    k = np.exp(-(np.arange(-r, r + 1) / sigma) ** 2 / 2)
    k /= k.sum()
    for axis in (0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, "edge"), k, "valid"), axis, a)
    return a


def _ease(v, low, high):
    t = np.clip((v - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def _build():
    dem = json.load(open(os.path.join(_here, "hongshulin_dem.json")))
    dx, dz, h = np.array(dem["x"]), np.array(dem["z"]), np.maximum(np.array(dem["h"]), 0)
    near = json.load(open(os.path.join(_here, "tamsui_dem.json"), encoding="utf-8"))
    nx, nz, nh = np.array(near["x"]), np.array(near["z"]), np.array(near["h"])

    def resample(x, z, sx, sz, values):
        rows = np.array([np.interp(x, sx, row) for row in values])
        return np.array([np.interp(z, sz, column) for column in rows.T]).T

    x, z = np.arange(dx[0], dx[-1] + 1, STEP), np.arange(dz[0], dz[-1] + 1, STEP)
    srtm = _smooth(resample(x, z, dx, dz, h), 4.0)
    columns, lines = len(x), len(z)
    x, z = np.arange(dx[0], nx[-1] + 1, STEP), np.arange(dz[0], nz[-1] + 1, STEP)
    srtm = np.pad(srtm, ((0, len(z) - lines), (0, len(x) - columns)), "edge")
    contour = _smooth(resample(x, z, nx, nz, nh), 2.0)
    sys.path[:0] = ["tools", "."]
    space = {}
    keep, sys.argv = sys.argv, ["x", _here]
    source = open(os.path.join(_here, "lay.py"), encoding="utf-8").read().split("if __name__")[0]
    exec(source, space)
    sys.argv = keep
    track = np.vstack([space["trace"](w, 5.0)[:, [0, 2]] for w in space["CMD"]])
    gx, gz = np.meshgrid(x, z)
    distance = cKDTree(track).query(np.c_[gx.ravel(), gz.ravel()])[0].reshape(gx.shape)
    end = track[np.argmax(track[:, 1])]
    # SRTM 的比重:只在它有資料的範圍內,離終點越遠越高
    weight = _ease(np.hypot(gx - end[0], gz - end[1]), 500, 850)
    weight = np.where(gz > 11300, weight * (1 - _ease(gz, 11500, 11700)), weight)
    grid = np.maximum(srtm - ZERO, 0) * weight + np.maximum(contour - ZERO, 0) * (1 - weight)
    grid *= _ease(distance, 13, 75) * _ease(gz, 8550, 8850)
    for fx, fz, r0, r1 in FLAT:
        grid *= _ease(np.hypot(gx - fx, gz - fz), r0, r1)
    return x, z, grid, distance


X, Z, GRID, TRACK = _build()


def G(points):
    p = np.atleast_2d(np.asarray(points, float))
    i, j = (p[:, 0] - X[0]) / STEP, (p[:, 1] - Z[0]) / STEP
    inside = (i >= 0) & (j >= 0) & (i <= len(X) - 1) & (j <= len(Z) - 1)
    i, j = np.clip(i, 0, len(X) - 1.001), np.clip(j, 0, len(Z) - 1.001)
    a, b = i.astype(int), j.astype(int)
    u, v = i - a, j - b
    height = ((GRID[b, a] * (1 - u) + GRID[b, a + 1] * u) * (1 - v) + (GRID[b + 1, a] * (1 - u) + GRID[b + 1, a + 1] * u) * v)
    return np.where(inside, height, 0.0)
