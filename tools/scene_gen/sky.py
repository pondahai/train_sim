"""北投以北的兩張天空圖:天空_關渡平原.png(北投站到關渡隧道)、天空_淡水河.png(關渡隧道到淡水站)。

遠山輪廓依 NASA SRTM(公有領域,horizon2.json、horizon3.json)由觀景點推算,顏色、水面與市區剪影為示意。
圖寬對應方位:u=0 正南、0.25 正東、0.5 正北、0.75 正西;圖高中央是地平線。
"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 4096, 2048
TOP = np.array((126, 163, 204.))     # 與市區段 sky_dome.png 相同,切換時天空不會變色
HAZE = np.array((196, 214, 226.))
FOREST = np.array((58, 86, 48.))
EYE = 12.0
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


def make(name, data, river, city):
    """river、city:(方位起, 方位訖) 度,由北順時針;city 為遠方市區剪影。"""
    d = json.load(open(os.path.join(HERE, data)))
    azimuth = (180 - 360 * (np.arange(W) + .5) / W) % 360
    rows = np.arange(H)[:, None]
    image = np.zeros((H, W, 3)) + TOP
    glow = np.clip(1 - (H / 2 - rows) / (H * .075), 0, 1) ** 1.6      # 地平線附近較亮
    image += (HAZE - TOP) * (glow * .95)[..., None]
    grain = texture()
    source = np.append(d["azimuth"], 360.0)
    for distance, heights in reversed(list(zip(d["distance"], d["h"]))):
        ridge = np.interp(azimuth, source, np.append(heights, heights[0]))
        ridge = np.maximum(ridge - EYE, 0) * (1 + .035 * fbm(W, 5, 40)) + (ridge > 25) * 4 * fbm(W, 4, 300)
        angle = np.degrees(np.arctan2(ridge - distance ** 2 / 1.5e7, distance))
        crest = H / 2 - angle / 180 * H
        depth = np.clip(rows - crest, 0, None)
        far = 1 - np.exp(-distance / 11000)
        shade = 1 + .13 * grain + .10 * np.clip(1 - depth / 30, 0, 1) - .10 * np.clip(depth / 60, 0, 1)
        color = FOREST * shade[..., None] * (1 - far) + HAZE * np.array((.86, .93, 1.0)) * far
        cover = (np.clip(rows - crest + .5, 0, 1) * (angle > .05))[..., None]
        image = image * (1 - cover) + color * cover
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
            image[top + 2:H // 2:3, x + 1:x + w - 1:2] *= .9
        x += w
    # 地平線以下:平原或水面。畫面只有在遠處沒有地面物件時才會看到
    ground = np.array((132, 150, 112.)) + (HAZE - (132, 150, 112)) * np.clip(1 - (rows - H / 2) / 26, 0, 1)[..., None] * .75
    water = np.array((112, 152, 158.)) + (HAZE - (112, 152, 158)) * np.clip(1 - (rows - H / 2) / 40, 0, 1)[..., None] * .7
    blend = np.convolve(np.r_[[inside(*river)[-1]] * 20, inside(*river), [inside(*river)[0]] * 20].astype(float), np.ones(41) / 41, "valid")[None, :, None]
    below = ground * (1 - blend) + water * blend
    image = np.where((rows >= H / 2)[..., None], below, image)
    image += rng.normal(0, .8, (H, W, 1))
    Image.fromarray(np.clip(image, 0, 255).astype("uint8")).save(os.path.join("textures", name), optimize=True)
    print(name, "山頂仰角", max(np.degrees(np.arctan((max(h) - EYE) / r)) for r, h in zip(d["distance"], d["h"])).round(1))


def bridge(source, name, lat, lon, eye):
    """
    在 source 上加畫淡江大橋的遠景,存成 name;lat、lon、eye(海拔)是觀景點。
    兩端與橋塔座標: © OpenStreetMap contributors (ODbL);主跨 450、背跨 175、塔高 211 公尺依新聞報導,橋面高度為估計。
    """
    south, tower, north = (25.1676, 121.4142), (25.17558, 121.41782), (25.1798, 121.4195)
    metres = lambda p: np.array(((p[1] - lon) * 111320 * np.cos(np.radians(lat)), (p[0] - lat) * 110770))
    a, t, b = map(metres, (south, tower, north))
    zoom, deck, peak = 8, 26.0, 205.0
    left = int(((180 - 316) % 360) / 360 * W)                   # 只放大方位 280 到 316 度這一塊
    wide, high, top = int(36 / 360 * W), 48, H // 2 - 44
    layer = Image.new("L", (wide * zoom, high * zoom), 0)
    draw = ImageDraw.Draw(layer)

    def at(p, height):
        distance = np.hypot(*p)
        u = ((180 - np.degrees(np.arctan2(p[0], p[1]))) % 360) / 360 * W
        v = H / 2 - np.degrees(np.arctan2(height - eye - distance ** 2 / 1.5e7, distance)) / 180 * H
        return (u - left) * zoom, (v - top) * zoom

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
    part = image[top:top + high, left:left + wide]
    part += (np.array((104, 122, 138.)) - part) * mask * .9
    Image.fromarray(image.round().astype("uint8")).save(os.path.join("textures", name), optimize=True)
    print(name, "橋塔方位 %.1f 仰角 %.1f" % (np.degrees(np.arctan2(*t)) % 360, np.degrees(np.arctan2(peak - eye, np.hypot(*t)))))


if __name__ == "__main__":
    make("天空_關渡平原.png", "horizon2.json", (230, 290), (100, 235))
    make("天空_淡水河.png", "horizon3.json", (150, 340), (130, 185))
    bridge("天空_淡水河.png", "天空_紅樹林.png", 25.1554, 121.4589, 17.0)      # 淡海輕軌紅樹林站看出去
