# -*- coding: utf-8 -*-
"""用 OpenStreetMap 原始資料(Overpass)自己畫編輯器底圖 PNG,並輸出 `addmap` 行。

與 osm_basemap.py 的差別:那支拼接現成圖磚,範圍一大就違反圖磚使用政策
(禁止大量下載);這支只查一次向量資料再自行繪製,可以畫很大的範圍,
畫出來的圖標示來源後可以散布。

北投到淡水的底圖是這樣畫的:
    python tools/osm_drawmap.py --bbox 25.117 121.440 25.173 121.506 \\
        --anchor 25.1343073 121.4965158 2177.5 7577.7 --window 1700 5700 7850 11800 \\
        --cut 1700 5700 2400 7700 --out-name map_北投至淡水.png

民權西路到北投的底圖(錨點與比例相同,輸出的行改成 `map` 使用):
    python tools/osm_drawmap.py --bbox 25.0585 121.4925 25.1368 121.5308 \\
        --anchor 25.1343073 121.4965158 2177.5 7577.7 --window -1200 -700 2500 7750 \\
        --out-name map_民權西路至北投.png

新北投支線的底圖(補上面兩張都沒涵蓋的東北角):
    python tools/osm_drawmap.py --bbox 25.134 121.4995 25.152 121.5318 \\
        --anchor 25.1343073 121.4965158 2177.5 7577.7 --window -1200 7740 1710 9300 \\
        --out-name map_新北投.png

淡海輕軌的兩張底圖。這一帶面向開闊海面,要加 --open-coast;南緣和北投至淡水的底圖重疊 6 公尺:
    python tools/osm_drawmap.py --bbox 25.171 121.4235 25.208 121.470 --open-coast \\
        --anchor 25.1343073 121.4965158 2177.5 7577.7 --window 4900 11790 9300 15600 \\
        --out-name map_淡海輕軌.png
    python tools/osm_drawmap.py --bbox 25.171 121.407 25.208 121.4275 --open-coast \\
        --anchor 25.1343073 121.4965158 2177.5 7577.7 --window 9290 11790 11000 15600 \\
        --out-name map_藍海線.png

畫好加進場景後,用 tools/check_minimap.py 檢查沿線有沒有缺塊。

座標慣例與其他工具相同:遊戲世界 +X=西、+Z=北,1 單位 = 1 公尺。
--anchor 把某個經緯度釘在指定的世界座標上;--cut 的範圍畫成透明,
讓原本的底圖露出來。

資料授權: © OpenStreetMap contributors (ODbL)。圖上會印出來源。
"""
import argparse
import os
import sys

from osm_buildings import fetch_overpass, latlon_to_en

DEFAULT_API_URL = "https://overpass-api.de/api/interpreter"
DEFAULT_CACHE_DIR = "osm_cache"
SUPERSAMPLE = 2
FONT_FILES = ("C:/Windows/Fonts/msjh.ttc", "C:/Windows/Fonts/mingliu.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")

LAND = (247, 246, 243)
GREEN = (214, 230, 205)
WETLAND = (205, 224, 210)
WATER = (170, 205, 225)
BUILDING = (214, 208, 202)
BUILDING_EDGE = (140, 132, 126)
ROAD_EDGE = (176, 176, 176)
PATH = (196, 186, 170)
TRACK = (200, 30, 40)
PLATFORM = (240, 190, 120)
TEXT = (60, 60, 60)

# highway 類別 → (路寬公尺, 顏色);依序由下往上疊
ROADS = (
    (("service",), 4.0, (255, 255, 255)),
    (("residential", "unclassified", "living_street", "pedestrian"), 7.0, (255, 255, 255)),
    (("tertiary", "tertiary_link"), 10.0, (255, 250, 215)),
    (("secondary", "secondary_link"), 13.0, (253, 235, 180)),
    (("primary", "primary_link", "trunk", "trunk_link",
      "motorway", "motorway_link"), 16.0, (250, 214, 150)),
)
PATHS = ("footway", "path", "steps", "cycleway")
GREEN_LANDUSE = ("forest", "grass", "meadow", "farmland", "orchard", "cemetery",
                 "recreation_ground", "village_green", "plant_nursery")


def build_query(south, west, north, east, timeout_s):
    box = f"({south},{west},{north},{east})"
    parts = "".join(f"{kind}[{key}]{box};" for kind, key in (
        ("way", '"building"'), ("rel", '"building"'), ("way", '"highway"'),
        ("way", '"railway"'), ("node", '"railway"="station"'),
        ("way", '"waterway"'), ("way", '"natural"'), ("rel", '"natural"~"water|wetland|wood"'),
        ("way", '"landuse"'), ("rel", '"landuse"'), ("way", '"leisure"')))
    return f"[out:json][timeout:{timeout_s}];({parts});out geom;"


def join_rings(segments):
    """把多邊形關係的成員線段首尾相接成封閉環;接不起來的捨棄。"""
    rings, pending = [], [list(s) for s in segments if len(s) > 1]
    while pending:
        ring = pending.pop()
        while ring[0] != ring[-1]:
            for i, seg in enumerate(pending):
                if seg[0] == ring[-1]:
                    ring += seg[1:]
                elif seg[-1] == ring[-1]:
                    ring += seg[-2::-1]
                else:
                    continue
                pending.pop(i)
                break
            else:
                break
        if ring[0] == ring[-1] and len(ring) > 3:
            rings.append(ring)
    return rings


def element_polygons(element):
    """返回 (外環清單, 內環清單),座標為 (lat, lon)。"""
    def points(geometry):
        return [(p["lat"], p["lon"]) for p in geometry or [] if p]
    if element["type"] == "way":
        ring = points(element.get("geometry"))
        return ([ring] if len(ring) > 3 and ring[0] == ring[-1] else []), []
    groups = {"outer": [], "inner": []}
    for member in element.get("members", []):
        if member.get("type") == "way":
            groups["inner" if member.get("role") == "inner" else "outer"].append(
                points(member.get("geometry")))
    return join_rings(groups["outer"]), join_rings(groups["inner"])


def join_coastlines(lines):
    """把頭尾相接的海岸線接成長線;方向不變(OSM 規定水在前進方向的右側)。"""
    chains = [list(line) for line in lines if len(line) > 1]
    joined = True
    while joined:
        joined = False
        for a in chains:
            b = next((c for c in chains if c is not a and c[0] == a[-1]), None)
            if b:
                a += b[1:]
                chains = [c for c in chains if c is not b]
                joined = True
                break
    return chains


def sea_polygon(chain, width, height):
    """海岸線(像素座標,y 向下)右側的海面:從線尾沿外框順時針走回線頭。"""
    if chain[0] == chain[-1]:
        return chain
    xs, ys = [p[0] for p in chain] + [0, width], [p[1] for p in chain] + [0, height]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0, y1 - y0

    def along(point):  # 外框上最近的點,以左上角起順時針的距離表示
        x, y = point[0] - x0, point[1] - y0
        return min((y, x), (w - x, w + y), (h - y, w + h + w - x), (x, 2 * w + h + h - y))[1]

    start, end = along(chain[-1]), along(chain[0])
    end += 0 if end >= start else 2 * (w + h)
    corners = [(0, (x0, y0)), (w, (x1, y0)), (w + h, (x1, y1)), (2 * w + h, (x0, y1))]
    corners += [(s + 2 * (w + h), p) for s, p in corners]
    return chain + [p for s, p in corners if start < s < end]


def load_font(size):
    from PIL import ImageFont
    for path in FONT_FILES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_map(elements, anchor, window, scale, cut, open_coast=False):
    from PIL import Image, ImageDraw

    lat0, lon0, anchor_x, anchor_z = anchor
    x_min, z_min, x_max, z_max = window
    width = round((x_max - x_min) / scale)
    height = round((z_max - z_min) / scale)
    k = SUPERSAMPLE / scale

    def pixel(point):
        east, north = latlon_to_en(point[0], point[1], lat0, lon0)
        return ((x_max - (anchor_x - east)) * k, (z_max - (anchor_z + north)) * k)

    image = Image.new("RGB", (width * SUPERSAMPLE, height * SUPERSAMPLE), LAND)
    draw = ImageDraw.Draw(image)

    def fill(items, color, outline=None):
        for element in items:
            outers, inners = element_polygons(element)
            if inners:  # 有洞的面要用遮罩,不然洞會蓋掉底下的東西
                mask = Image.new("1", image.size, 0)
                mask_draw = ImageDraw.Draw(mask)
                for ring in outers:
                    mask_draw.polygon([pixel(p) for p in ring], fill=1)
                for ring in inners:
                    mask_draw.polygon([pixel(p) for p in ring], fill=0)
                image.paste(color, (0, 0), mask)
            else:
                for ring in outers:
                    draw.polygon([pixel(p) for p in ring], fill=color)
            if outline:
                for ring in outers + inners:
                    draw.line([pixel(p) for p in ring], fill=outline, width=SUPERSAMPLE)

    def line(element, color, metres):
        points = [pixel((p["lat"], p["lon"])) for p in element.get("geometry", []) if p]
        if len(points) > 1:
            line_width = max(1, round(metres * k))
            draw.line(points, fill=color, width=line_width, joint="curve")

    def select(test):
        return [e for e in elements if test(e.get("tags", {}))]

    fill(select(lambda t: t.get("landuse") in GREEN_LANDUSE or t.get("natural") in ("wood", "scrub", "grassland")
                or t.get("leisure") in ("park", "garden", "golf_course", "nature_reserve", "pitch")), GREEN)
    fill(select(lambda t: t.get("natural") == "water"), WATER)
    # 感潮河段(如淡水河下游)在 OSM 是一條繞過兩岸的海岸線;頭尾在河口相連就是河面。
    # 只適用於河口兩岸在同一條線上的情況,一般開闊海岸要用 open_coast。
    coastlines = [[(p["lat"], p["lon"]) for p in e["geometry"] if p]
                  for e in select(lambda t: t.get("natural") == "coastline")]
    for line_points in join_coastlines(coastlines) if open_coast else coastlines:
        points = [pixel(p) for p in line_points]
        draw.polygon(sea_polygon(points, *image.size) if open_coast else points, fill=WATER)
    fill(select(lambda t: t.get("natural") == "wetland"), WETLAND)
    for element in select(lambda t: "waterway" in t and t.get("tunnel") is None):
        line(element, WATER, 8.0 if element["tags"]["waterway"] in ("river", "canal") else 3.0)

    ways = [e for e in elements if e["type"] == "way"]
    for element in ways:
        if element.get("tags", {}).get("highway") in PATHS:
            line(element, PATH, 1.5)
    for border in (True, False):  # 先畫全部路緣再畫路面,路口才會相通
        for kinds, metres, color in ROADS:
            for element in ways:
                tags = element.get("tags", {})
                if tags.get("highway") in kinds and tags.get("tunnel") != "yes":
                    line(element, ROAD_EDGE if border else color, metres + (2.0 if border else 0.0))

    buildings = select(lambda t: "building" in t)
    fill(buildings, BUILDING, BUILDING_EDGE)
    fill(select(lambda t: t.get("railway") == "platform"), PLATFORM, BUILDING_EDGE)
    for element in ways:
        if element.get("tags", {}).get("railway") in ("subway", "light_rail", "rail"):
            line(element, TRACK, 1.5)

    small, large = load_font(round(7 * k)), load_font(round(40 * k))
    for element in buildings:
        levels = element["tags"].get("building:levels")
        outers, _ = element_polygons(element)
        if levels and outers:
            points = [pixel(p) for p in outers[0]]
            centre = (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
            draw.text(centre, levels, fill=TEXT, font=small, anchor="mm")
    labelled = set()
    for element in elements:
        name = element.get("tags", {}).get("name")
        if element["type"] == "node" and name and name not in labelled:
            labelled.add(name)
            x, y = pixel((element["lat"], element["lon"]))
            draw.text((x + 30 * k, y), name, fill=TRACK, font=large, anchor="lm",
                      stroke_width=round(2 * k), stroke_fill=(255, 255, 255))
    for corner in ((width * SUPERSAMPLE - 20 * k, height * SUPERSAMPLE - 20 * k),
                   (width * SUPERSAMPLE - 20 * k, 40 * k)):
        draw.text(corner, "© OpenStreetMap contributors (ODbL)", fill=TEXT, font=large, anchor="rs",
                  stroke_width=round(2 * k), stroke_fill=(255, 255, 255))

    image = image.resize((width, height), Image.BOX)
    # 調色盤圖檔案小很多;0 號色保留給透明
    image = image.quantize(255, dither=Image.Dither.NONE).convert("RGBA")
    if cut:
        cx0, cz0, cx1, cz1 = cut
        box = (round((x_max - cx1) / scale), round((z_max - cz1) / scale),
               round((x_max - cx0) / scale), round((z_max - cz0) / scale))
        image.paste((0, 0, 0, 0), box)
    return image


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="用 OSM 向量資料畫編輯器底圖")
    ap.add_argument("--bbox", type=float, nargs=4, required=True, metavar=("南", "西", "北", "東"),
                    help="查詢範圍(緯經度)")
    ap.add_argument("--anchor", type=float, nargs=4, required=True, metavar=("緯度", "經度", "X", "Z"),
                    help="這個經緯度要落在哪個世界座標")
    ap.add_argument("--window", type=float, nargs=4, required=True,
                    metavar=("X小", "Z小", "X大", "Z大"), help="底圖涵蓋的世界範圍")
    ap.add_argument("--cut", type=float, nargs=4, metavar=("X小", "Z小", "X大", "Z大"),
                    help="這個世界範圍留透明,露出原本的底圖")
    ap.add_argument("--open-coast", action="store_true", help="範圍內是開闊海岸:海岸線靠海的一側到圖邊都畫成海面")
    ap.add_argument("--scale", type=float, default=1.0, help="公尺/像素(預設 1)")
    ap.add_argument("--out-name", required=True, help="輸出檔名(存到 textures/)")
    ap.add_argument("--api-url", default=DEFAULT_API_URL)
    ap.add_argument("--cache-dir", default=DEFAULT_CACHE_DIR)
    ap.add_argument("--no-cache", action="store_true", help="忽略快取重新查詢")
    args = ap.parse_args()

    data = fetch_overpass(build_query(*args.bbox, 120), args.api_url, args.cache_dir,
                          not args.no_cache, 150)
    print(f"# OSM 物件 {len(data['elements'])} 個", file=sys.stderr)
    image = draw_map(data["elements"], args.anchor, args.window, args.scale, args.cut, args.open_coast)
    path = os.path.join("textures", args.out_name)
    image.save(path, optimize=True)
    print(f"# 已存 {path}({image.width}x{image.height} px,{os.path.getsize(path) / 1e6:.1f} MB)",
          file=sys.stderr)
    x_min, z_min, x_max, z_max = args.window
    print("# 底圖 © OpenStreetMap contributors (ODbL)")
    print(f"addmap {args.out_name} {(x_min + x_max) / 2:g} {(z_min + z_max) / 2:g} {args.scale:g}")


if __name__ == "__main__":
    main()
