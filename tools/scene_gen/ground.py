"""紅樹林一帶的山坡高度 G(點),單位公尺,平地為 0。高程來自 hongshulin_dem.json(NASA SRTM)。

軌道、車站旁維持平地,往外漸漸接到實際地勢;淡水站周圍不抬高。
"""
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

_here = os.path.dirname(os.path.abspath(__file__))
STEP = 10.0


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
    x, z = np.arange(dx[0], dx[-1] + 1, STEP), np.arange(dz[0], dz[-1] + 1, STEP)
    rows = np.array([np.interp(x, dx, row) for row in h])
    grid = _smooth(np.array([np.interp(z, dz, column) for column in rows.T]).T, 4.0)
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
    grid = np.maximum(grid - 6.5, 0) * _ease(distance, 13, 75) * _ease(gz, 8550, 8850)
    return x, z, grid * _ease(np.hypot(gx - end[0], gz - end[1]), 500, 850), distance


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
