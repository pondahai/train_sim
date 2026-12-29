# static_batching.py
"""把不會移動的場景物件合併成少量 draw call。

每個物件的頂點先轉成世界座標（貼圖變換也一併算進 UV），再把材質相同的物件排在一起，
整類物件共用一個 VBO，每個批次只需一次 glDrawArrays。
"""
import bisect
import ctypes
import itertools

import numpy as np
from OpenGL.GL import *

# 包圍盒相距小於此值即視為重疊（世界單位）
OVERLAP_MARGIN = 0.01
# 找重疊物件時的平面分格邊長（世界單位）
GRID_CELL = 64.0
# 視野剔除的平面分區邊長（世界單位）
CULL_CELL = 250.0


def _earlier_overlaps(low, high):
    """
    找出每個物件與哪些較早的物件包圍盒重疊，返回 (起點陣列, 較早物件索引)：
    物件 i 的對象是 索引[起點[i]:起點[i + 1]]，可能重複。只比對落在同一平面格子的物件。
    """
    n = len(low)
    first = np.floor(low[:, [0, 2]] / GRID_CELL).astype(np.int64)
    span = np.floor(high[:, [0, 2]] / GRID_CELL).astype(np.int64) - first + 1
    counts = span[:, 0] * span[:, 1]
    owner = np.repeat(np.arange(n), counts)
    k = np.arange(len(owner)) - np.repeat(np.cumsum(counts) - counts, counts)
    cell_x = first[owner, 0] + k // span[owner, 1]
    cell_z = first[owner, 1] + k % span[owner, 1]
    order = np.lexsort((owner, cell_z, cell_x))
    owner, cell_x, cell_z = owner[order], cell_x[order], cell_z[order]
    edges = np.flatnonzero((np.diff(cell_x) != 0) | (np.diff(cell_z) != 0)) + 1
    later, earlier = [], []
    for members in np.split(owner, edges):
        if len(members) < 2:
            continue
        lo, hi = low[members], high[members]
        hit = np.ones((len(members), len(members)), dtype=bool)
        for axis in range(3):
            hit &= lo[None, :, axis] <= hi[:, None, axis]
            hit &= hi[None, :, axis] >= lo[:, None, axis]
        a, b = np.nonzero(np.tril(hit, -1))  # 同格成員依索引遞增，下三角即「較早」
        later.append(members[a])
        earlier.append(members[b])
    if not later:
        return np.zeros(n + 1, dtype=np.int64), np.zeros(0, dtype=np.int64)
    later, earlier = np.concatenate(later), np.concatenate(earlier)
    starts = np.concatenate([[0], np.cumsum(np.bincount(later, minlength=n))])
    return starts, earlier[np.argsort(later, kind="stable")]


def plan_batches(materials, bounds_min, bounds_max):
    """
    決定每個物件屬於哪個批次，返回 [(material, [物件索引...]), ...]，依此順序繪製。

    深度測試為 GL_LESS，兩個面完全重疊時先畫的會勝出，因此不能任意重排。
    物件只有在不與「較晚批次」中的任何物件重疊時，才會併入較早的同材質批次；
    互相重疊的物件因此保持原本的先後順序。
    """
    batches = []
    batches_by_material = {}
    batch_of = np.empty(len(materials), dtype=np.int64)
    low = np.asarray(bounds_min) - OVERLAP_MARGIN
    high = np.asarray(bounds_max) + OVERLAP_MARGIN
    if not len(materials):
        return batches
    starts, earlier = _earlier_overlaps(low, high)
    starts = starts.tolist()

    for i, material in enumerate(materials):
        overlaps = earlier[starts[i]:starts[i + 1]]
        earliest_allowed = batch_of[overlaps].max() if len(overlaps) else 0
        same_material = batches_by_material.setdefault(material, [])
        position = bisect.bisect_left(same_material, earliest_allowed)  # 批次編號只會遞增
        if position < len(same_material):
            batch_index = same_material[position]
        else:
            batch_index = len(batches)
            batches.append((material, []))
            same_material.append(batch_index)
        batches[batch_index][1].append(i)
        batch_of[i] = batch_index
    return batches


def cull_cells(bounds_min, bounds_max, size=CULL_CELL):
    """依中心位置把每個物件分到平面上的一格，返回 [(格 x, 格 z), ...]。"""
    center = (np.asarray(bounds_min) + np.asarray(bounds_max)) / 2
    return [tuple(cell) for cell in np.floor(center[:, [0, 2]] / size).astype(int).tolist()]


def view_planes(view, projection):
    """由 glGetFloatv 讀回的矩陣算出視錐的六個平面 (6, 4)；點在內側時 平面·(x, y, z, 1) >= 0。"""
    view = np.asarray(view, dtype=np.float64).reshape(4, 4)
    projection = np.asarray(projection, dtype=np.float64).reshape(4, 4)
    clip = view @ projection  # OpenGL 以行優先讀回，故為列向量相乘
    return np.concatenate([(clip[:, 3:] + clip[:, :3]).T, (clip[:, 3:] - clip[:, :3]).T])


def vertex_bounds(vertices):
    """返回頂點的 (最小, 最大) 座標。"""
    position = vertices[:, :3]
    return position.min(axis=0), position.max(axis=0)


class StaticBatches:
    """一類物件合併後的 VAO/VBO 與繪製清單。"""

    def __init__(self, materials, vertex_arrays, attribute_sizes, bounds=None):
        """
        materials: 每個物件的 (紋理 ID 或 None, 是否有 alpha)。
        vertex_arrays: 每個物件的世界座標頂點，形狀 (n, sum(attribute_sizes))，前三欄為位置。
        attribute_sizes: 依 location 順序的各屬性分量數，例如 (3, 3, 2)。
        bounds: 每個物件的 vertex_bounds；省略時在此計算。
        """
        low, high = np.array(bounds or [vertex_bounds(v) for v in vertex_arrays]).swapaxes(0, 1)
        plan = plan_batches(materials, low, high)
        cells = cull_cells(low, high)
        self.draws = []  # [(texture_id, has_alpha), ...]
        zone_starts = []  # 每個批次的第一個分區；下一個批次的起點即為結尾
        firsts, counts, zone_low, zone_high = [], [], [], []
        ordered = []
        first = 0
        for (texture_id, has_alpha), indices in plan:
            zone_starts.append(len(firsts))
            # 同批次材質相同，依分區重排（同區內維持原順序）
            for _cell, zone in itertools.groupby(sorted(indices, key=cells.__getitem__), key=cells.__getitem__):
                zone = list(zone)
                count = sum(len(vertex_arrays[i]) for i in zone)
                ordered.extend(vertex_arrays[i] for i in zone)
                firsts.append(first)
                counts.append(count)
                zone_low.append(low[zone].min(axis=0))
                zone_high.append(high[zone].max(axis=0))
                first += count
            self.draws.append((texture_id, has_alpha))
        self.zone_bounds = np.array(zone_starts + [len(firsts)])
        self.firsts = np.array(firsts, dtype=np.int32)
        self.counts = np.array(counts, dtype=np.int32)
        self.zone_center = (np.array(zone_low) + np.array(zone_high)) / 2
        self.zone_half = (np.array(zone_high) - np.array(zone_low)) / 2
        data = np.concatenate(ordered).astype(np.float32)

        self.vbo = glGenBuffers(1)
        self.vao = glGenVertexArrays(1)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
        glBufferData(GL_ARRAY_BUFFER, data.nbytes, data, GL_STATIC_DRAW)
        stride = sum(attribute_sizes) * 4
        offset = 0
        for location, size in enumerate(attribute_sizes):
            glVertexAttribPointer(location, size, GL_FLOAT, GL_FALSE, stride, ctypes.c_void_p(offset))
            glEnableVertexAttribArray(location)
            offset += size * 4
        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    def draw(self, planes, use_texture_loc, has_alpha_loc):
        """繪製視野內的批次。planes 取自 view_planes；著色器、共用 uniform 與後備顏色須由呼叫者先設好。"""
        reach = self.zone_center @ planes[:, :3].T + planes[:, 3] + self.zone_half @ np.abs(planes[:, :3]).T
        visible = np.flatnonzero((reach >= 0).all(axis=1))
        # 各批次的可見分區是 visible 中連續的一段；一次算完，看不到的批次完全不必進迴圈
        bounds = np.searchsorted(visible, self.zone_bounds)
        shown = np.flatnonzero(bounds[1:] > bounds[:-1])
        glActiveTexture(GL_TEXTURE0)
        glBindVertexArray(self.vao)
        for batch, start, end in zip(shown.tolist(), bounds[shown].tolist(), bounds[shown + 1].tolist()):
            texture_id, has_alpha = self.draws[batch]
            zones = visible[start:end]
            glUniform1i(use_texture_loc, 1 if texture_id else 0)
            glUniform1i(has_alpha_loc, 1 if has_alpha else 0)
            if texture_id:
                glBindTexture(GL_TEXTURE_2D, texture_id)
            if len(zones) == 1:
                glDrawArrays(GL_TRIANGLES, int(self.firsts[zones[0]]), int(self.counts[zones[0]]))
            else:
                glMultiDrawArrays(GL_TRIANGLES, self.firsts[zones], self.counts[zones], len(zones))
        glBindVertexArray(0)

    def delete(self):
        glDeleteVertexArrays(1, [self.vao])
        glDeleteBuffers(1, [self.vbo])
