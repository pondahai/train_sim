"""docs/淡海二期1904全線復原平面圖.png:由描線資料與 ts.py 的線形畫出淡水站到漁人碼頭的 1904 年復原平面圖。

用法: venv/Scripts/python.exe tools/scene_gen/ts_plan.py(描線資料或線形改了再跑)
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import ts

SCALE = 1.1                                      # 一公尺幾個像素,上北左西
X0, X1, Z0, Z1 = 6900.0, 10950.0, 11080.0, 13900.0
TOP = 130
FONT = "C:/Windows/Fonts/msjh.ttc"


def main():
    image = Image.new("RGB", (int((X1 - X0) * SCALE), int((Z1 - Z0) * SCALE) + TOP), (232, 227, 202))
    draw = ImageDraw.Draw(image)
    pixel = lambda points: [((X1 - p[0]) * SCALE, (Z1 - p[1]) * SCALE + TOP) for p in points]
    font = lambda size: ImageFont.truetype(FONT, size)

    def label(p, text, size, color, dy=0):
        x, y = pixel([p])[0]
        draw.text((x, y + dy), text, font=font(size), fill=color, anchor="mm", stroke_width=5, stroke_fill=(250, 248, 238))
    draw.polygon(pixel(ts.RING), fill=(169, 202, 222), outline=(60, 110, 146), width=4)
    for name, color in (("水田", (202, 219, 160)), ("沙丘", (241, 221, 161)), ("街區", (200, 143, 106)), ("領事館稅關學校用地", (184, 196, 164)), ("農家", (219, 180, 146))):
        for ring in ts.paths(name):
            draw.polygon(pixel(ring), fill=color)
    draw.line(pixel(ts.SHORE), fill=(60, 110, 146), width=4)
    for path in ts.streams():
        draw.line(pixel(path), fill=(88, 150, 196), width=9, joint="curve")
    cliff = pixel(ts.SCARP)                      # 沙丘崖:短線朝低的一側
    draw.line(cliff, fill=(140, 96, 48), width=4)
    fine = ts.bc.dense(ts.SCARP[:, :2], 16.0)
    turn = np.gradient(fine, axis=0)
    turn /= np.hypot(*turn.T)[:, None]
    side = np.c_[-turn[:, 1], turn[:, 0]]
    side *= np.where(ts.scarp(fine + side * 8)[0] < 0, 1, -1)[:, None]
    for p, n in zip(fine, side):
        draw.line(pixel([p, p + n * 11]), fill=(140, 96, 48), width=3)
    for key in ("淡水驛一帶道路", "滬尾街道路", "西段道路"):
        for path in ts.paths(key):
            draw.line(pixel(path), fill=(142, 118, 80), width=9, joint="curve")
            draw.line(pixel(path), fill=(252, 247, 226), width=5, joint="curve")
    for path in ts.paths("淡水驛鐵路"):
        draw.line(pixel(path), fill=(20, 20, 20), width=7)
    for _, a, b, wide in ts.JETTIES:
        draw.line(pixel([a, b]), fill=(112, 78, 46), width=max(5, round(wide * SCALE)))
    way = ts.line.OUT
    draw.line(pixel(way[:, 1:3]), fill="white", width=15, joint="curve")
    draw.line(pixel(way[:, 1:3]), fill=(217, 26, 26), width=9, joint="curve")
    for a, b in ts.line.BRIDGES:
        part = way[(way[:, 0] >= a) & (way[:, 0] <= b), 1:3]
        if len(part) > 1:
            draw.line(pixel(part), fill=(16, 16, 16), width=19)
            draw.line(pixel(part), fill=(255, 178, 0), width=11)
    for model in ts.MODELS:
        x, y = pixel([model[1:3]])[0]
        draw.polygon([(x, y - 15), (x - 13, y + 9), (x + 13, y + 9)], fill=(122, 30, 160), outline="white")
        label(model[1:3], model[0], 25, (92, 40, 130), -30 if model[0] == "紅毛城" else 28)
    for ref, name, s in ts.line.STATIONS:
        p = ts.line.off(s, ts.line.gap(s) / 2)
        x, y = pixel([p])[0]
        draw.ellipse((x - 17, y - 17, x + 17, y + 17), fill="white", outline=(10, 70, 200), width=8)
        label(p, ref if name == ref else "%s %s" % (ref, name), 32, (10, 70, 200), 44 if ref == "V26" else -44)
    for p, text in (((8950, 11600), "淡水港"), ((7870, 11660), "滬尾街"), ((9150, 12300), "油車口"), ((9330, 12620), "水田"), ((10550, 13350), "沙崙沙嘴")):
        label(p, text, 44, (40, 40, 40))
    draw.rectangle((0, 0, image.width, TOP), fill="white")
    draw.text((40, 14), "淡海輕軌二期走在 1904 年的淡水:全線復原平面圖", font=font(48), fill=(20, 20, 20))
    draw.text((40, 78), "紅線:二期路線(今日位置)  黃色粗線:架橋  短線:沙丘崖(朝低的一側)  三角形:有模型的建築  地貌依 1904 年臺灣堡圖  道路 © OpenStreetMap contributors", font=font(26), fill=(60, 60, 60))
    x, y = 90, image.height - 80
    draw.line((x, y, x + 500 * SCALE, y), fill=(0, 0, 0), width=9)
    draw.text((x + 250 * SCALE, y - 30), "500 公尺", font=font(34), fill=(0, 0, 0), anchor="mm")
    x = image.width - 90
    draw.line((x, TOP + 50, x, TOP + 170), fill=(0, 0, 0), width=7)
    draw.polygon([(x, TOP + 25), (x - 15, TOP + 62), (x + 15, TOP + 62)], fill=(0, 0, 0))
    draw.text((x, TOP + 200), "北", font=font(40), fill=(0, 0, 0), anchor="mm")
    image.quantize(96).save("docs/淡海二期1904全線復原平面圖.png")
    print(image.size, "架橋", [(round(a), round(b)) for a, b in ts.line.BRIDGES])


if __name__ == "__main__":
    main()
