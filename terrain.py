# terrain.py
"""地形面(terrain 指令):讀取高度格檔,產生可剔除的分塊三角網。

高度格檔是文字檔:第一行為「格距」,之後每行一列高度(沿 x 遞增),列與列之間沿 z 遞增。
高度寫成 - 的點不畫,該點周圍的格子會留空。以 # 開頭的行是註解。
"""
import os
from functools import lru_cache

import numpy as np

TILE = 32  # 每塊的格數;分塊後看不到的部分才能略過不畫


def load_grid(path):
    """返回 (格距, 高度陣列[列, 行]);缺少的點為 NaN。"""
    with open(path, encoding="utf-8") as f:
        lines = [line.split() for line in f if line.strip() and not line.startswith("#")]
    cell = float(lines[0][0])
    heights = np.array([[np.nan if value == "-" else float(value) for value in row] for row in lines[1:]])
    if cell <= 0 or heights.ndim != 2 or min(heights.shape) < 2:
        raise ValueError("高度格至少要 2x2,格距必須為正")
    return cell, heights


def build_tiles(cell, heights, origin, angle, texture_size):
    """
    返回 [(中心 x, 底 y, 中心 z, 半徑, 高, 頂點 bytes), ...]。
    頂點為獨立三角形,格式 [x, y, z, nx, ny, nz, u, v](float32)。origin 為格子左下角的世界座標。
    """
    rows, columns = heights.shape
    local_x, local_z = np.meshgrid(np.arange(columns) * cell, np.arange(rows) * cell)
    cos_a, sin_a = np.cos(angle), np.sin(angle)
    x = origin[0] + local_z * cos_a + local_x * sin_a
    z = origin[2] + local_z * sin_a - local_x * cos_a
    # 缺點以 0 補上只為了算斜率,不會畫出來
    slope_z, slope_x = np.gradient(np.nan_to_num(heights), cell)
    normal = np.stack([-(slope_z * cos_a + slope_x * sin_a), np.ones_like(heights),
                       -(slope_z * sin_a - slope_x * cos_a)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    # 貼圖座標從每塊的整數倍開始,離原點遠時才不會失去精度
    vertices = np.concatenate([np.stack([x, origin[1] + heights, z], axis=-1), normal,
                               np.stack([local_x, local_z], axis=-1) / texture_size], axis=-1)
    tiles = []
    for r in range(0, rows - 1, TILE):
        for c in range(0, columns - 1, TILE):
            block = vertices[r:r + TILE + 1, c:c + TILE + 1].copy()
            block[..., 6:8] -= np.floor(block[0, 0, 6:8])
            a, b, d, e = block[:-1, :-1], block[:-1, 1:], block[1:, :-1], block[1:, 1:]
            triangles = np.stack([a, d, b, b, d, e], axis=2).reshape(-1, 6, 8)
            triangles = triangles[np.isfinite(triangles[:, :, 1]).all(axis=1)]
            if not len(triangles):
                continue
            low, high = triangles[..., :3].min(axis=(0, 1)), triangles[..., :3].max(axis=(0, 1))
            center = (low + high) / 2
            tiles.append((float(center[0]), float(low[1]), float(center[2]),
                          float(np.hypot(high[0] - low[0], high[2] - low[2]) / 2), float(max(high[1] - low[1], 0.01)),
                          triangles.astype(np.float32).tobytes()))
    return tiles


@lru_cache(maxsize=32)
def _cached_tiles(path, _version, origin, angle, texture_size):
    return build_tiles(*load_grid(path), origin, angle, texture_size)


def load_tiles(path, origin, angle, texture_size):
    """讀檔並返回 build_tiles 的結果；檔案與擺放位置都沒變時沿用上次的（編輯器每次修改都會重新解析）。"""
    info = os.stat(path)
    return _cached_tiles(os.path.abspath(path), (info.st_mtime_ns, info.st_size),
                         tuple(map(float, origin)), float(angle), texture_size)


def tile_vertices(data):
    """由 scene.hills 內的 terrain 資料取回頂點陣列。"""
    return np.frombuffer(data[17], dtype=np.float32).reshape(-1, 8)
