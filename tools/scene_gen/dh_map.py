"""dh_map.json、dh_map_2.json、dh_map_3.json:淡海輕軌兩旁的房屋輪廓、淡金路兩側車道位置與樹林範圍;分段見 dh.py 的 SECTIONS。

參數:圖磚暫存資料夾、第幾段(預設 1)。來源是國土測繪中心 WMTS 的電子地圖(EMAP:房屋、道路顏色)與正射影像(PHOTO2:樹林顏色)。
正射影像裡高樓會傾斜,所以房屋位置只用電子地圖。資料改了再跑 dh.py、dh_town.py。
"""
import json
import math
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image
from scipy import ndimage

SP = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [SP, "tools", "."]
import dh
from osm_buildings import latlon_to_en

SECTION = int(sys.argv[2]) if len(sys.argv) > 2 else 1
FIRST, LAST = {1: (560.0, 2250.0), 2: (2150.0, 5180.0), 3: (5080.0, 7346.0)}.get(SECTION, (0.0, dh.LENGTH))
SIDE = 300.0                                     # 里程範圍、離軌道最遠距離
ZOOM = 18
SIZE = 2 ** ZOOM * 256
LAT, LON = 25.1343073, 121.4965158
E_PER, N_PER = (v / 0.01 for v in latlon_to_en(LAT + 0.01, LON + 0.01, LAT, LON))


def pixel(x, z):
    lat, lon = LAT + (np.asarray(z) - 7577.7) / N_PER, LON + (2177.5 - np.asarray(x)) / E_PER
    return (lon + 180) / 360 * SIZE, (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * SIZE


def world(u, v):
    lon = np.asarray(u) / SIZE * 360 - 180
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * np.asarray(v) / SIZE))))
    return 2177.5 - (lon - LON) * E_PER, 7577.7 + (lat - LAT) * N_PER


def mosaic(layer, folder, u0, v0, u1, v1):
    def get(key):
        path = os.path.join(folder, "%s_%d_%d" % (layer, *key))
        if not os.path.exists(path):
            url = "https://wmts.nlsc.gov.tw/wmts/%s/default/GoogleMapsCompatible/%d/%d/%d" % (layer, ZOOM, key[1], key[0])
            request = urllib.request.Request(url, headers={"User-Agent": "map-tile-script"})
            data = urllib.request.urlopen(request, timeout=30).read()
            with open(path, "wb") as f:
                f.write(data)
        return key, np.asarray(Image.open(path).convert("RGB"))
    keys = [(a, b) for a in range(u0, u1) for b in range(v0, v1)]
    result = np.zeros(((v1 - v0) * 256, (u1 - u0) * 256, 3), np.int16)
    with ThreadPoolExecutor(5) as pool:
        for (a, b), tile in pool.map(get, keys):
            result[(b - v0) * 256:(b - v0 + 1) * 256, (a - u0) * 256:(a - u0 + 1) * 256] = tile
    return result


def outline(mask):
    """像素塊的外框,簡化成多邊形(像素座標)"""
    solid = np.pad(mask, 1)
    step = {}                                    # 沿像素邊界走,內側固定在右手邊
    for dj, di, start, end in ((-1, 0, (0, 0), (1, 0)), (0, 1, (1, 0), (1, 1)), (1, 0, (1, 1), (0, 1)), (0, -1, (0, 1), (0, 0))):
        for j, i in np.argwhere(solid & ~np.roll(solid, (-dj, -di), (0, 1))):
            step.setdefault((i + start[0], j + start[1]), []).append((i + end[0], j + end[1]))
    loops = []
    while step:
        first = here = next(iter(step))
        loop = [first]
        while True:
            after = step[here].pop()
            if not step[here]:
                del step[here]
            here = after
            loop.append(here)
            if here == first:
                break
        loops.append(loop)
    line = np.array(max(loops, key=len), float) - 1.5

    def simplify(p):
        if len(p) < 3:
            return p
        d = p[-1] - p[0]
        size = math.hypot(*d)
        off = np.abs(d[0] * (p[:, 1] - p[0, 1]) - d[1] * (p[:, 0] - p[0, 0])) / size if size > 1e-6 else np.hypot(*(p - p[0]).T)
        i = off.argmax()
        return np.vstack([simplify(p[:i + 1])[:-1], simplify(p[i:])]) if off[i] > 1.6 else p[[0, -1]]
    half = len(line) // 2
    return np.vstack([simplify(line[:half + 1])[:-1], simplify(line[half:])])[:-1]


def main():
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    track = dh.OUT[(dh.OUT[:, 0] >= FIRST) & (dh.OUT[:, 0] <= LAST)]
    u, v = pixel(track[:, 1], track[:, 2])
    pad = SIDE / 0.53
    box = [int((u.min() - pad) // 256), int((v.min() - pad) // 256), int((u.max() + pad) // 256) + 1, int((v.max() + pad) // 256) + 1]
    plan, photo = mosaic("EMAP", folder, *box), mosaic("PHOTO2", folder, *box)
    vv, uu = np.mgrid[0:plan.shape[0], 0:plan.shape[1]]
    from scipy.spatial import cKDTree
    if SECTION == 1:
        x, z = world(uu + box[0] * 256 + 0.5, vv + box[1] * 256 + 0.5)
        near = cKDTree(track[:, 1:3]).query(np.c_[x.ravel(), z.ravel()])[0].reshape(x.shape)
    else:                                        # 範圍大,每 4 像素算一點就夠
        x, z = world(uu[::4, ::4] + box[0] * 256 + 2, vv[::4, ::4] + box[1] * 256 + 2)
        near = cKDTree(track[:, 1:3]).query(np.c_[x.ravel(), z.ravel()])[0].reshape(x.shape).repeat(4, 0).repeat(4, 1)
    r, g, b = plan[..., 0], plan[..., 1], plan[..., 2]
    # 房屋:淡紫灰色;文字與圖示造成的小洞補起來
    house = (np.abs(r - 233) < 7) & (np.abs(g - 227) < 7) & (np.abs(b - 233) < 7)
    house = ndimage.binary_fill_holes(ndimage.binary_closing(house, iterations=2))
    house = ndimage.binary_opening(house, iterations=2)
    labels, count = ndimage.label(house)
    houses = []
    for i, part in enumerate(ndimage.find_objects(labels), 1):
        mask = labels[part] == i
        if mask.sum() * 0.288 < 28 or near[part][mask].min() > SIDE - 20:
            continue
        p = outline(mask) + (part[1].start + box[0] * 256 + 0.5, part[0].start + box[1] * 256 + 0.5)
        houses.append([[round(float(c), 1) for c in q] for q in np.c_[world(p[:, 0], p[:, 1])]])
    # 淡金路:黃色帶,每 10 公尺量兩側車道中心離往崁頂軌道的側移
    yellow = (r > 240) & (g > 215) & (g < 245) & (b > 150) & (b < 205)
    roads = {"east": [], "west": []}
    for s in np.arange(700.0, LAST, 10.0) if SECTION == 1 else ():   # 第 2 段的車道在 dh.py 的 LANES
        side = np.arange(-22, 30, 0.25)
        q = np.array([dh.off(s, a) for a in side])
        a, c = pixel(q[:, 0], q[:, 1])
        hit = yellow[(c - box[1] * 256).astype(int), (a - box[0] * 256).astype(int)]
        middle = dh.gap(s) / 2
        for name, want in (("east", side < middle - 3), ("west", side > middle + 3)):
            found = side[hit & want]
            if len(found) > 12 and np.ptp(found) < 14:
                roads[name].append([float(s), round(float(np.median(found)), 2)])
    # 樹林:10 公尺格,正射影像偏綠偏暗
    grid = dh.SECTIONS[SECTION].get("grid") or (np.arange(4980.0, 9181.0, 10.0), np.arange(*{1: (10300.0, 11901.0), 2: (11300.0, 14301.0), 3: (12900.0, 15481.0)}[SECTION], 10.0))
    smooth = [ndimage.uniform_filter(photo[..., i].astype(float), 19) for i in range(3)]
    gx, gz = np.meshgrid(*grid)
    a, c = pixel(gx, gz)
    a, c = (a - box[0] * 256).astype(int), (c - box[1] * 256).astype(int)
    inside = (a >= 0) & (c >= 0) & (a < plan.shape[1]) & (c < plan.shape[0])
    a, c = np.where(inside, a, 0), np.where(inside, c, 0)
    red, green, blue = (m[c, a] for m in smooth)
    wood = inside & (green > red + 2) & (green > blue - 2) & (green < 112)
    result = {"source": "內政部國土測繪中心 通用版電子地圖、正射影像(WMTS)", "houses": houses, "roads": roads,
              "wood": {"x": int(grid[0][0]), "z": int(grid[1][0]), "cell": 10, "rows": ["".join("1" if q else "0" for q in row) for row in wood]}}
    with open(SP + "/" + dh.SECTIONS[SECTION]["map"], "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print("房屋", len(houses), "車道點", {k: len(q) for k, q in roads.items()},
          "樹林比例 %.2f" % (wood.sum() / inside.sum()))


if __name__ == "__main__":
    main()
