"""scene_淡海1904.txt 的天空圖,白天與日落各三張:以沿線三處為觀景點,山形依 NASA SRTM(公有領域)推算,不畫現代市區。

日落版用於往漁人碼頭的方向,太陽位置 SUNSET 要和 ts.py 寫進 skydome 的一致。
觀音山離路線只有四、五公里,一張圖用在全線會偏十幾度,所以分東、中、西三段,在車站換。
用法: python tools/scene_gen/ts_sky.py [檔名含這個字的才做]          高程存在 horizon6.json;沒有檔案時才向 opentopodata.org 查詢(約三分鐘)
"""
import json
import math
import os
import sys
import time
import urllib.request

import numpy as np

import sky

DATA = os.path.join(sky.HERE, "horizon6.json")
PLACES = {"東": (7840.0, 11480.0), "中": (8650.0, 12030.0), "西": (9600.0, 12500.0)}      # 觀景點的場景座標
DISTANCE = [1000.0, 1400.0, 1900.0, 2500.0, 3100.0, 3700.0, 4300.0, 4900.0, 5600.0, 6500.0, 8000.0, 10000.0, 13000.0, 16500.0]
# 對岸(八里)的方位範圍與距離:這個方向的水面到對岸為止
SUNSET = 295.0, 2.5                              # 夏至(夕陽落進淡江大橋橋塔的時節)日落前約 16 分鐘的方位與仰角
BANK = {"東": (120, 285, 700, 60), "中": (125, 268, 800, 60), "西": (120, 250, 850, 60)}


def fetch(x, z):
    lat, lon = 25.1343073 + (z - 7577.7) / 110800, 121.4965158 + (2177.5 - x) / (111320 * math.cos(math.radians(25.16)))
    azimuth = [1.5 * i for i in range(240)]
    points = []
    for r in DISTANCE:
        for a in azimuth:
            points.append((lat + r * math.cos(math.radians(a)) / 110800, lon + r * math.sin(math.radians(a)) / (111320 * math.cos(math.radians(lat)))))
    heights = []
    for i in range(0, len(points), 100):
        body = json.dumps({"locations": "|".join("%.5f,%.5f" % p for p in points[i:i + 100])}).encode()
        request = urllib.request.Request("https://api.opentopodata.org/v1/srtm30m", body, {"Content-Type": "application/json", "User-Agent": "dem-query-script"})
        for attempt in range(4):
            try:
                heights += [r["elevation"] or 0 for r in json.load(urllib.request.urlopen(request, timeout=60))["results"]]
                break
            except OSError:
                time.sleep(5 * (attempt + 1))
        else:
            raise SystemExit("高程查詢失敗")
        time.sleep(1.1)
    return dict(source="NASA SRTM 1 arc-second, via opentopodata.org", lat=round(lat, 5), lon=round(lon, 5), azimuth=azimuth, distance=DISTANCE,
                h=np.reshape(heights, (len(DISTANCE), 240)).tolist())


def main():
    if not os.path.exists(DATA):
        data = {name: fetch(*place) for name, place in PLACES.items()}
        with open(DATA, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    for name, data in json.load(open(DATA, encoding="utf-8")).items():
        h = np.array(data["h"])
        angle = np.degrees(np.arctan((h - 10) / np.array(data["distance"])[:, None]))
        for low, high, title in ((150, 260, "觀音山"), (30, 110, "大屯山")):
            part = [k for k, a in enumerate(data["azimuth"]) if low <= a <= high]
            i = max(part, key=lambda k: angle[:, k].max())
            print(name, title, "最高處方位 %.0f 仰角 %.1f" % (data["azimuth"][i], angle[:, i].max()))
        for path, sun in (("天空_淡海1904_%s.jpg" % name, None), ("天空_淡海1904_%s_日落.jpg" % name, SUNSET)):
            if (sys.argv[1:] or [""])[0] not in path:
                continue
            sky.rng = np.random.default_rng(61)
            temporary = "_horizon_%s.json" % name
            with open(os.path.join(sky.HERE, temporary), "w") as f:
                json.dump(data, f)
            sky.make(path, temporary, (0, 0), (0, 0), 10.0, BANK[name], sun=sun)
            os.remove(os.path.join(sky.HERE, temporary))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
