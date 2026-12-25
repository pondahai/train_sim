# static_batching.py
"""把不會移動的場景物件合併成少量 draw call。

每個物件的頂點先轉成世界座標（貼圖變換也一併算進 UV），再把材質相同的物件排在一起，
整類物件共用一個 VBO，每個批次只需一次 glDrawArrays。
"""
import bisect
import ctypes

import numpy as np
from OpenGL.GL import *

# 包圍盒相距小於此值即視為重疊（世界單位）
OVERLAP_MARGIN = 0.01
# 找重疊物件時的平面分格邊長（世界單位）
GRID_CELL = 64.0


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


class StaticBatches:
    """一類物件合併後的 VAO/VBO 與繪製清單。"""

    def __init__(self, materials, vertex_arrays, attribute_sizes):
        """
        materials: 每個物件的 (紋理 ID 或 None, 是否有 alpha)。
        vertex_arrays: 每個物件的世界座標頂點，形狀 (n, sum(attribute_sizes))，前三欄為位置。
        attribute_sizes: 依 location 順序的各屬性分量數，例如 (3, 3, 2)。
        """
        plan = plan_batches(materials,
                            [v[:, :3].min(axis=0) for v in vertex_arrays],
                            [v[:, :3].max(axis=0) for v in vertex_arrays])
        self.draws = []  # [(texture_id, has_alpha, first, count), ...]
        ordered = []
        first = 0
        for (texture_id, has_alpha), indices in plan:
            count = sum(len(vertex_arrays[i]) for i in indices)
            ordered.extend(vertex_arrays[i] for i in indices)
            self.draws.append((texture_id, has_alpha, first, count))
            first += count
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

    def draw(self, use_texture_loc, has_alpha_loc):
        """繪製所有批次。著色器、共用 uniform 與後備顏色須由呼叫者先設好。"""
        glActiveTexture(GL_TEXTURE0)
        glBindVertexArray(self.vao)
        for texture_id, has_alpha, first, count in self.draws:
            glUniform1i(use_texture_loc, 1 if texture_id else 0)
            glUniform1i(has_alpha_loc, 1 if has_alpha else 0)
            if texture_id:
                glBindTexture(GL_TEXTURE_2D, texture_id)
            glDrawArrays(GL_TRIANGLES, first, count)
        glBindVertexArray(0)

    def delete(self):
        glDeleteVertexArrays(1, [self.vao])
        glDeleteBuffers(1, [self.vbo])
