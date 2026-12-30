"""檢查小地圖底圖有沒有蓋滿沿線,列出會露出深色底的路段。

用法: python tools/check_minimap.py [場景.txt ...] [--range 公尺]
不寫場景就檢查 publish_web.py 會發佈的每一條路線。--range 是小地圖顯示的寬度,
預設 400(網頁版剛開啟時的寬度);想檢查縮小後的樣子就填大一點,例如 1500。
沿軌道每 20 公尺看一次以列車為中心的範圍,底圖沒蓋到或透明的地方都算缺塊。
有缺塊時結束代碼是 1。publish_web.py 匯出每一頁時也會自動檢查,只提醒,不會中斷匯出。
補底圖用 tools/osm_drawmap.py。
"""
import argparse
import contextlib
import io
import math
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import scene_parser
import web_export

DEFAULT_RANGE = 400.0  # 與 web/viewer.js 小地圖的初始 range 相同
STEP = 20.0            # 沿軌道的取樣間隔(公尺)
CELL = 2.0             # 涵蓋範圍的格子大小(公尺);比這更細的縫可能漏掉


def _uncovered(scene, low, shape):
    """每格是否沒有底圖;格子 [i, j] 的中心在 low + ((i, j) + 0.5) * CELL,i 沿 X、j 沿 Z。"""
    xs, zs = (low[k] + (np.arange(shape[k]) + 0.5) * CELL for k in (0, 1))
    bare = np.ones(shape, dtype=bool)
    entries = list(scene.extra_maps)
    if scene.map_filename:
        entries.insert(0, (scene.map_filename, scene.map_world_center_x, scene.map_world_center_z, scene.map_world_scale))
    for filename, center_x, center_z, scale in entries:
        path = os.path.join(web_export.TEXTURE_DIR, filename)
        if not os.path.isfile(path) or scale <= 1e-6:
            print(f"警告: 底圖 '{path}' 不存在或比例不對")
            continue
        with Image.open(path) as image:
            opaque = np.asarray(image.convert("RGBA").getchannel("A")) > 127
        height, width = opaque.shape
        columns = np.floor((center_x - xs) / scale + width / 2).astype(int)  # +X 向左、+Z 向上
        rows = np.floor((center_z - zs) / scale + height / 2).astype(int)
        i, j = np.flatnonzero((columns >= 0) & (columns < width)), np.flatnonzero((rows >= 0) & (rows < height))
        if len(i) and len(j):
            bare[i[0]:i[-1] + 1, j[0]:j[-1] + 1] &= ~opaque[np.ix_(rows[j], columns[i])].T
    return bare


def find_gaps(scene, width=DEFAULT_RANGE):
    """返回缺塊路段 [{"from", "to", "worst", "share"}]:起訖與缺最多處的世界座標 (x, z)、該處缺的面積比例。"""
    points = []
    for segment in scene.track.segments:
        for offset in np.arange(0.0, segment.length, STEP):
            position, _forward = segment.get_position_orientation(offset)
            points.append((position[0], position[2]))
    if not points:
        return []
    points = np.array(points)
    low = points.min(axis=0) - width / 2 - CELL
    shape = tuple(int(math.ceil(v)) for v in (points.max(axis=0) + width / 2 + CELL - low) / CELL)
    total = np.zeros((shape[0] + 1, shape[1] + 1), dtype=np.int32)
    total[1:, 1:] = _uncovered(scene, low, shape).cumsum(axis=0, dtype=np.int32).cumsum(axis=1, dtype=np.int32)
    a = np.floor((points - width / 2 - low) / CELL).astype(int)
    b = np.minimum(np.ceil((points + width / 2 - low) / CELL).astype(int), shape)
    share = (total[b[:, 0], b[:, 1]] - total[a[:, 0], b[:, 1]] - total[b[:, 0], a[:, 1]] + total[a[:, 0], a[:, 1]]) / np.prod(b - a, axis=1)
    gaps, last = [], None
    for index in np.flatnonzero(share > 0):
        if last is not None and index == last + 1 and np.hypot(*(points[index] - points[last])) < STEP * 3:
            gaps[-1]["to"] = tuple(points[index])
            if share[index] > gaps[-1]["share"]:
                gaps[-1]["worst"], gaps[-1]["share"] = tuple(points[index]), share[index]
        else:
            gaps.append({"from": tuple(points[index]), "to": tuple(points[index]), "worst": tuple(points[index]), "share": share[index]})
        last = index
    return gaps


def report(scene, name, width=DEFAULT_RANGE):
    """印出檢查結果;返回是否完整。"""
    gaps = find_gaps(scene, width)
    if not gaps:
        print(f"{name}小地圖底圖完整(寬 {width:g} 公尺)")
        return True
    print(f"警告: {name}小地圖底圖有 {len(gaps)} 段缺塊(寬 {width:g} 公尺),座標是世界座標 (X, Z):")
    for gap in gaps:
        (x0, z0), (x1, z1), (x, z) = gap["from"], gap["to"], gap["worst"]
        print(f"  ({x0:.0f}, {z0:.0f}) 到 ({x1:.0f}, {z1:.0f}),在 ({x:.0f}, {z:.0f}) 附近缺最多,約 {max(gap['share'] * 100, 0.1):.1f}%")
    return False


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scenes", nargs="*", metavar="場景.txt")
    parser.add_argument("--range", type=float, default=DEFAULT_RANGE, help="小地圖顯示的寬度(公尺,預設 400)")
    args = parser.parse_args()
    if not args.range > 0:
        parser.error("--range 要大於 0")
    paths = [os.path.abspath(path) for path in args.scenes]
    os.chdir(ROOT)  # 貼圖與子場景以專案根目錄為準
    if not paths:
        from publish_web import PAGES
        paths = [page["scene"] for page in PAGES.values()]
    complete = True
    for path in paths:
        with contextlib.redirect_stdout(io.StringIO()):  # 解析訊息很長;解析警告用 scene_cli.py check 看
            scene = scene_parser.parse_scene_file(path, load_textures=False)
        if scene is None:
            print(f"錯誤: 無法讀取場景 '{path}'")
            complete = False
        else:
            complete &= report(scene, os.path.basename(path) + " ", args.range)
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
