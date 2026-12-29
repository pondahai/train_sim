"""bc_osm.json、bc_map.json:藍海線兩旁的道路、自行車道、房屋、溪流(OSM)與房屋輪廓、樹林範圍(國土測繪中心)。

用法: python tools/scene_gen/bc_data.py 圖磚暫存資料夾 藍海線走廊的Overpass.json
Overpass 範圍 25.162,121.410 到 25.200,121.440 的道路、建物、水域與海岸線。先跑 bc_fit.py;跑完再跑 bc.py。
"""
import json
import sys

import numpy as np

import bc
import dh_fit

KINDS = ("primary", "secondary", "tertiary", "residential", "unclassified", "service", "trunk", "primary_link", "tertiary_link", "cycleway")


def main():
    folder, source = sys.argv[1:3]
    line, reach = bc.line, 330
    roads, houses, water = [], [], []
    for e in json.load(open(source, encoding="utf-8"))["elements"]:
        t = e.get("tags", {})
        shapes = [e["geometry"]] if e.get("geometry") else [m["geometry"] for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
        for shape in shapes:
            shape = [[round(float(v), 1) for v in dh_fit.world(p["lat"], p["lon"])] for p in shape if p]
            if len(shape) < 2:
                continue
            points = np.array(shape)
            fine = np.vstack([a + (b - a) * np.linspace(0, 1, 12)[:, None] for a, b in zip(points, points[1:])])
            if line.OUT_TREE.query(fine)[0].min() > reach or points[:, 0].max() < bc.GREEN_X - 30:
                continue
            item = {"id": e["id"], "name": t.get("name", "")}
            if t.get("highway") in KINDS and not t.get("tunnel"):
                roads.append({**item, "kind": t["highway"], "oneway": t.get("oneway") == "yes", "bridge": bool(t.get("bridge")), "line": shape})
            elif t.get("building") and t["building"] not in ("train_station", "transportation", "construction", "roof"):
                houses.append({**item, "kind": t["building"], "levels": t.get("building:levels", ""), "ring": shape})
            elif t.get("waterway") in ("river", "stream"):
                water.append({**item, "line": shape})
    with open(bc.SP + "/bc_osm.json", "w", encoding="utf-8") as f:
        json.dump({"source": "© OpenStreetMap contributors (ODbL)", "roads": roads, "houses": houses, "water": water}, f, ensure_ascii=False, separators=(",", ":"))
    print("道路", len(roads), "房屋", len(houses), "溪流", len(water))
    digitiser = bc.load("dh_map", line)
    sys.argv = ["dh_map", folder]
    digitiser.SECTION, digitiser.SIDE = 4, 300.0
    digitiser.FIRST, digitiser.LAST = 150.0, line.LENGTH
    digitiser.main()


if __name__ == "__main__":
    main()
