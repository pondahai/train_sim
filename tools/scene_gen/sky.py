"""北投以北的天空圖:天空_關渡平原.png(北投站到關渡隧道)、天空_淡水河.png(關渡隧道到淡水站)、
天空_紅樹林.png(加畫淡江大橋)、天空_淡海.png(淡海輕軌淡水行政中心站到崁頂,觀景點在淡海新市鎮站附近)、
天空_藍海.png(藍海線台北海洋大學站以西,觀景點在藍海橋)。
天空_淡海_日落.jpg、天空_藍海_日落.jpg 是同樣的山與海換成日落;太陽位置 SUNSET 要和 bc.py 寫進 skydome 的一致。
參數:只做檔名含這個字的圖,不給就全部重做。

遠山輪廓依 NASA SRTM(公有領域,horizon2.json 到 horizon5.json)由觀景點推算,顏色、水面與市區剪影為示意。
圖寬對應方位:u=0 正南、0.25 正東、0.5 正北、0.75 正西;圖高中央是地平線。
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 4096, 2048
TOP = np.array((126, 163, 204.))     # 與市區段 sky_dome.png 相同,切換時天空不會變色
HAZE = np.array((196, 214, 226.))
FOREST = np.array((58, 86, 48.))
EYE = 12.0
SUNSET = 256.0, 5.0                 # 太陽方位與仰角:北緯 25 度十月下旬,日落前約 25 分鐘
rng = np.random.default_rng(17)


def fbm(n, octaves, cycles):
    """首尾相接的一維起伏"""
    t = np.arange(n) / n * 2 * np.pi
    return sum(np.sin(t * cycles * 2 ** k + rng.uniform(0, 7)) / 1.7 ** k for k in range(octaves)) / 2


def texture():
    f = np.hypot(np.fft.fftfreq(W)[None, :], np.fft.fftfreq(H)[:, None])
    out = 0
    for size, weight in ((.03, 1), (.12, .8)):
        a = np.fft.ifft2(np.fft.fft2(rng.normal(size=(H, W))) * np.exp(-(f / size) ** 2)).real
        out = out + weight * a / a.std()
    return out


def dusk(image, solid, sea, sun):
    """把白天的圖換成日落。solid:山與市區的遮罩;sea:海面的遮罩;sun:(方位, 仰角)"""
    rows = np.arange(H)[:, None]
    rise = 90 - 180 * (rows + .5) / H                                  # 仰角
    aside = np.abs(((180 - 360 * (np.arange(W) + .5) / W - sun[0]) + 180) % 360 - 180)[None, :]      # 與太陽的方位差
    steps = (0, 4, 12, 26, 50, 90)
    facing = np.array(((255, 158, 78), (255, 178, 98), (246, 180, 128), (192, 162, 160), (112, 126, 166), (74, 96, 148.)))
    behind = np.array(((158, 146, 168), (198, 164, 174), (176, 162, 184), (126, 140, 178), (88, 110, 158), (74, 96, 148.)))
    toward = (.5 + .5 * np.cos(np.radians(aside))) ** 1.6

    def colour(height):
        a, b = (np.stack([np.interp(height, steps, side[:, k]) for k in range(3)], -1) for side in (facing, behind))
        return a * toward[..., None] + b * (1 - toward)[..., None]

    r, s = np.radians(rise), np.radians(sun[1])
    apart = np.degrees(np.arccos(np.clip(np.sin(r) * np.sin(s) + np.cos(r) * np.cos(s) * np.cos(np.radians(aside)), -1, 1)))
    sky = colour(np.clip(rise, 0, 90))
    # 長條薄雲:橫向拉長的雜訊,靠近太陽的雲邊是金色
    f, g = np.fft.fftfreq(W)[None, :] * W, np.fft.fftfreq(H)[:, None] * H
    cloud = 0
    for wide, tall, weight in ((9, 26, 1), (28, 80, .6), (80, 200, .3)):
        a = np.fft.ifft2(np.fft.fft2(rng.normal(size=(H, W))) * np.exp(-(f / wide) ** 2 - (g / tall) ** 2)).real
        cloud = cloud + weight * a / a.std()
    cover = np.clip((cloud - .55) / 1.5, 0, 1) * np.clip((rise - 1.5) / 5, 0, 1) * np.clip((46 - rise) / 26, 0, 1) * .75
    lit = np.array((255, 196, 132.)) * toward[..., None] + np.array((168, 146, 172.)) * (1 - toward)[..., None]
    sky = sky * (1 - cover[..., None]) + lit * (.80 + .24 * np.exp(-apart / 22))[..., None] * cover[..., None]
    for reach, most, tint in ((15, .38, (255, 190, 112.)), (3.2, .80, (255, 226, 168.))):      # 太陽周圍的光暈
        glow = (most * np.exp(-apart / reach))[..., None]
        sky = sky * (1 - glow) + np.array(tint) * glow
    disc = np.clip((.70 - apart) / .09, 0, 1)[..., None]                # 比真實的太陽大約一倍,畫面上才看得出來
    sky = sky * (1 - disc) + np.array((255, 252, 238.)) * disc
    # 逆光的山與平地:變暗,再混進當地地平線的顏色
    edge = colour(np.zeros((1, 1)))
    land = image * (.50, .43, .47) * .8 + edge * .20
    # 海面映出上方的天空,太陽正下方有一道光
    depth = np.clip(-rise, 0, None)
    mirror = colour(np.clip(depth * 2.2, 0, 90)) * (.78, .74, .80) - np.clip(depth, 0, 20)[..., None] * (2.6, 2.0, 2.4)
    ripple = np.fft.ifft2(np.fft.fft2(rng.normal(size=(H, W))) * np.exp(-(f / 330) ** 2 - (g / 900) ** 2)).real
    path = np.exp(-(aside / (2.2 + depth * .5)) ** 2) * np.clip(.55 + .45 * ripple / ripple.std(), 0, 1.6) * np.exp(-depth / 16)
    mirror = mirror + np.array((255, 196, 120.)) * path[..., None] * .62
    out = np.where((rise > 0)[..., None], sky * (1 - solid) + land * solid, mirror * sea + land * (1 - sea))
    return out


def make(name, data, river, city, eye=EYE, coast=None, sun=None):
    """river、city:(方位起, 方位訖) 度,由北順時針;city 為遠方市區剪影。coast=(方位起, 方位訖, 距離):地平線以下依高程資料的海岸距離分成海面與陸地,這個方位範圍是河口;第四個值是沒有陸地的方位(外海)的近岸距離。"""
    d = json.load(open(os.path.join(HERE, data)))
    azimuth = (180 - 360 * (np.arange(W) + .5) / W) % 360
    rows = np.arange(H)[:, None]
    image = np.zeros((H, W, 3)) + TOP
    glow = np.clip(1 - (H / 2 - rows) / (H * .075), 0, 1) ** 1.6      # 地平線附近較亮
    image += (HAZE - TOP) * (glow * .95)[..., None]
    grain = texture()
    solid, open_sea = np.zeros((H, W, 1)), np.zeros((H, W, 1))        # 山與市區、海面的遮罩,只有日落版用到
    source = np.append(d["azimuth"], 360.0)
    for distance, heights in reversed(list(zip(d["distance"], d["h"]))):
        ridge = np.interp(azimuth, source, np.append(heights, heights[0]))
        ridge = np.maximum(ridge - eye, 0) * (1 + .035 * fbm(W, 5, 40)) + (ridge > (50 if coast else 25)) * 4 * fbm(W, 4, 300)
        angle = np.degrees(np.arctan2(ridge - distance ** 2 / 1.5e7, distance))
        crest = H / 2 - angle / 180 * H
        depth = np.clip(rows - crest, 0, None)
        far = 1 - np.exp(-distance / 11000)
        shade = 1 + .13 * grain + .10 * np.clip(1 - depth / 30, 0, 1) - .10 * np.clip(depth / 60, 0, 1)
        color = FOREST * shade[..., None] * (1 - far) + HAZE * np.array((.86, .93, 1.0)) * far
        cover = (np.clip(rows - crest + .5, 0, 1) * (angle > (.12 if coast else .05)))[..., None]
        image = image * (1 - cover) + color * cover
        solid = np.maximum(solid, cover)
    # 遠方市區
    inside = lambda a, b: ((azimuth - a) % 360) < ((b - a) % 360)
    x = 0
    span = np.flatnonzero(inside(*city))
    mask = np.zeros(W, bool)
    mask[span] = True
    while x < W:
        w = int(rng.integers(4, 15))
        if mask[x:x + w].all():
            top = int(H / 2 - rng.gamma(2.2, 4.5) - 2)
            tone = rng.uniform(.8, 1.08) * np.array((170, 178, 186.))
            image[top:H // 2, x:x + w] = tone
            solid[top:H // 2, x:x + w] = 1
            image[top + 2:H // 2:3, x + 1:x + w - 1:2] *= .9
        x += w
    # 地平線以下:平原或水面。畫面只有在遠處沒有地面物件時才會看到
    ground = np.array((132, 150, 112.)) + (HAZE - (132, 150, 112)) * np.clip(1 - (rows - H / 2) / 26, 0, 1)[..., None] * .75
    water = np.array((112, 152, 158.)) + (HAZE - (112, 152, 158)) * np.clip(1 - (rows - H / 2) / 40, 0, 1)[..., None] * .7
    blend = np.convolve(np.r_[[inside(*river)[-1]] * 20, inside(*river), [inside(*river)[0]] * 20].astype(float), np.ones(41) / 41, "valid")[None, :, None]
    below = ground * (1 - blend) + water * blend
    if coast:                                                         # 每個方位的海岸在地平線下幾度,沿方位平滑
        heights, distance = np.array(d["h"], float), np.array(d["distance"])
        shore = []
        for bearing, column in zip(d["azimuth"], heights.T):
            last = np.flatnonzero(column > 1)
            last = distance[last[-1]] * 1.15 if len(last) else (coast[3] if len(coast) > 3 else distance[0] * .8)
            if coast[0] < bearing < coast[1]:                         # 河口:對岸有陸地,近岸距離直接給
                last = coast[2]
            shore.append(np.degrees(np.arctan(eye / last)) if last < 9000 else 0)
        shore = np.interp(azimuth, source, np.append(shore, shore[0]))
        width = W // 90
        shore = np.convolve(np.r_[shore[-width:], shore, shore[:width]], np.hanning(2 * width + 1) / width, "valid")
        shore = shore * (1 + .05 * fbm(W, 5, 25)) / 180 * H
        land = np.clip(rows - H / 2 - shore + .5, 0, 1)[..., None]
        field = np.array((126, 146, 104.)) + (HAZE - (126, 146, 104)) * np.exp(-(rows - H / 2) / 12.0).clip(0, 1)[..., None] * .4
        sea = np.array((98, 142, 158.)) + (HAZE - (98, 142, 158)) * np.exp(-(rows - H / 2) / 9.0).clip(0, 1)[..., None] * .5
        below = field * land + sea * (1 - land)
        open_sea = 1 - land
    image = np.where((rows >= H / 2)[..., None], below, image)
    if sun:
        image = dusk(image, solid, open_sea, sun)
    image += rng.normal(0, .8, (H, W, 1))
    Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save(os.path.join("textures", name), optimize=True, quality=93)
    print(name, "山頂仰角", max(np.degrees(np.arctan((max(h) - eye) / r)) for r, h in zip(d["distance"], d["h"])).round(1))


def bridge(source, name, lat, lon, eye, first=280, last=316, high=48):
    """
    在 source 上加畫淡江大橋的遠景,存成 name;lat、lon、eye(海拔)是觀景點;first、last 是放大繪製的方位範圍。
    兩端與橋塔座標: © OpenStreetMap contributors (ODbL);主跨 450、背跨 175、塔高 211 公尺依新聞報導,橋面高度為估計。
    """
    south, tower, north = (25.1676, 121.4142), (25.17558, 121.41782), (25.1798, 121.4195)
    metres = lambda p: np.array(((p[1] - lon) * 111320 * np.cos(np.radians(lat)), (p[0] - lat) * 110770))
    a, t, b = map(metres, (south, tower, north))
    zoom, deck, peak = 8, 26.0, 205.0
    left = int(((180 - last) % 360) / 360 * W)                  # 只放大橋附近這一塊
    wide, top = int((last - first) / 360 * W), H // 2 - high + 4
    layer = Image.new("L", (wide * zoom, high * zoom), 0)
    draw = ImageDraw.Draw(layer)

    def at(p, height):
        distance = np.hypot(*p)
        u = ((180 - np.degrees(np.arctan2(p[0], p[1]))) % 360) / 360 * W
        v = H / 2 - np.degrees(np.arctan2(height - eye - distance ** 2 / 1.5e7, distance)) / 180 * H
        return ((u - left + W / 2) % W - W / 2) * zoom, (v - top) * zoom

    along = lambda d: t + (a - t) / np.hypot(*(a - t)) * d if d >= 0 else t + (b - t) / np.hypot(*(b - t)) * -d
    for side, count in ((450, 27), (-175, 20)):                 # 鋼纜
        for i in range(1, count + 1, 2):
            draw.line([at(along(side * i / count), deck), at(t, 95 + 100 * i / count)], fill=150, width=3)
    ends = [at(a, deck), at(along(450), deck), at(t, deck), at(along(-175), deck), at(b, deck)]
    draw.line(ends, fill=235, width=9)
    for d in (450, 525, 600, 675, 750, -175, -250):             # 橋墩
        draw.line([at(along(d), deck), at(along(d), 0)], fill=190, width=5)
    (x0, y0), (x1, y1) = at(t, 0), at(t, peak)
    draw.polygon([(x0 - 9, y0), (x0 + 9, y0), (x1 + 4, y1), (x1 - 4, y1)], fill=255)
    mask = np.asarray(layer.resize((wide, high), Image.BOX), float)[..., None] / 255
    image = np.asarray(Image.open(os.path.join("textures", source)).convert("RGB"), float).copy()
    image = np.roll(image, -left, 1)                             # 範圍可以跨過圖的左右接縫(正南)
    part = image[top:top + high, :wide]
    part += (np.array((104, 122, 138.)) - part) * mask * .9
    image = np.roll(image, left, 1)
    Image.fromarray(image.round().astype("uint8")).save(os.path.join("textures", name), optimize=True)
    print(name, "橋塔方位 %.1f 仰角 %.1f" % (np.degrees(np.arctan2(*t)) % 360, np.degrees(np.arctan2(peak - eye, np.hypot(*t)))))


if __name__ == "__main__":
    wanted = sys.argv[1] if len(sys.argv) > 1 else ""
    if not wanted:
        make("天空_關渡平原.png", "horizon2.json", (230, 290), (100, 235))
        make("天空_淡水河.png", "horizon3.json", (150, 340), (130, 185))
        bridge("天空_淡水河.png", "天空_紅樹林.png", 25.1554, 121.4589, 17.0)      # 淡海輕軌紅樹林站看出去
    for seed, place, options in ((41, "淡海", ("horizon4.json", (200, 20), (150, 196), 38.0, (198, 238, 2300))),
                                 (43, "藍海", ("horizon5.json", (182, 15), (140, 176), 14.0, (180, 244, 900, 60)))):
        for name, sun in (("天空_%s.png" % place, None), ("天空_%s_日落.jpg" % place, SUNSET)):
            if wanted in name:
                rng = np.random.default_rng(seed)
                make(name, *options, sun=sun)
