# -*- coding: utf-8 -*-
"""Duchess Mining Co. 微縮礦場,Claude 版:與 duchess_mining.py 用同樣兩張參考照片,幾何與貼圖都重新製作。

用法: python tools/scene_gen/duchess_claude.py [scene | 貼圖代號 ...]
      不寫參數時全部重做;scene 只重寫場景檔;貼圖代號見 STAGES,例如 ground spruces。場景檔每次都會重寫。
產出: scene_duchess_claude.txt、duchess_claude_tipple.txt、duchess_claude_terrain.txt、
      textures/沿線/dc_*.png、textures/沿線/室內_*dc_*.png、textures/map_duchess_claude.png
座標: +X 西(由正面看在左邊)、+Z 北(山的方向),1 單位 1 公尺;整座模型的正面朝 -Z。
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, zoom

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "textures", "沿線")

# --- 平面配置(公尺) ---
RT, HS = 26.0, 15.0          # 軌道半圓半徑、直線半長
RB = 32.5                    # 底座半徑
Y0 = 0.35                    # 軌道高度(道碴頂再高 0.1)
PHI_E, PHI_W = 12.0, 176.0   # 隧道東口、西口在北半圓上的角度(0 度在正東、90 度在正北)
COVER = 8.7                  # 隧道上方的覆土高度
BASE_Y, BAND_Y = -9.3, -7.5  # 底座底面、木板牆底
TIPPLE = (18.5, -1.0)        # 選煤廠中心;軌道穿過它西側的門洞
CREEK = [(-35, -2, 3.0), (-26, -2, 2.8), (-21.5, 2.5, 1.7), (-19.0, 8, 1.1), (-17.0, 12.5, 0.5)]  # x, z, 半寬
ROAD = [(3.5, -48), (3.5, -41), (4.2, -33), (6.5, -25), (9.5, -18), (11.0, -12), (11.0, -4)]
CABIN = (-2.5, -21.5)
SIZE = 97.0                  # 地表貼圖涵蓋的邊長


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(h, w, cells, seed, octaves=4):
    """0~1 的平滑雜訊,cells 是最粗一層的格數"""
    if h > 1024:  # 大圖先算一半大小再放大,看不出差別而快得多
        return np.clip(zoom(noise(h // 2, w // 2, cells, seed, octaves), 2, order=1), 0, 1)
    rng, out, amp, total = np.random.default_rng(seed), np.zeros((h, w)), 1.0, 0.0
    for _ in range(octaves):
        grid = rng.random((cells + 3, cells + 3))
        big = zoom(grid, (h / cells, w / cells), order=3)[:h, :w]
        out += amp * big
        total, amp, cells = total + amp, amp * 0.55, cells * 2
    out /= total
    return np.clip((out - 0.5) * 1.5 + 0.5, 0, 1)


NOISE = noise(400, 400, 14, 5)


def sample_noise(x, z, scale=1.0):
    i = (np.asarray(z) * 4 * scale + 200).astype(int) % 400
    return NOISE[i, (np.asarray(x) * 4 * scale + 200).astype(int) % 400]


def polyline(x, z, points):
    """到折線的距離,以及最近點內插的第三個數值(沒有則為 0)"""
    best, value = np.full(np.shape(x), 1e9), np.zeros(np.shape(x))
    for a, b in zip(points, points[1:]):
        dx, dz = b[0] - a[0], b[1] - a[1]
        t = np.clip(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz), 0, 1)
        d = np.hypot(x - a[0] - t * dx, z - a[1] - t * dz)
        v = a[2] + t * (b[2] - a[2]) if len(a) > 2 else 0 * t
        value, best = np.where(d < best, v, value), np.minimum(best, d)
    return best, value


def ring_radius(x, z):
    return np.hypot(x, z - np.clip(z, -HS, HS))


def phi_of(x, z):
    return np.degrees(np.arctan2(np.asarray(z) - HS, -np.asarray(x)))


def height(x, z):
    """地表高度"""
    x, z = np.asarray(x, float), np.asarray(z, float)
    sr, phi = ring_radius(x, z), phi_of(x, z)
    bumps = sample_noise(x, z) - 0.5
    d = np.hypot((x - 1) / 25, (z - 27) / np.where(z < 27, 37, 17))
    hill = 30 * np.clip(1 - d, 0, 1) ** 1.12 + 2.2 * bumps * smooth(1.0, 0.6, d)
    hill = np.where(hill > 25, 25 + (hill - 25) * 0.35, hill)
    # 選煤廠與卡車場整平
    gap = np.hypot(np.maximum(np.maximum(6.8 - x, x - 40), 0), np.maximum(np.maximum(-16 - z, z - 6.5), 0))
    hill = hill * smooth(0, 9.5, gap)
    tunnel = (z > HS) & (phi > PHI_E) & (phi < PHI_W)
    hill = hill * np.where(tunnel, 1, np.where(sr > RT, 0, smooth(2.7, 8.5, RT - sr)))
    cover = (COVER + 1.1 * bumps) * smooth(16.5, 20, sr)
    hill = np.where(tunnel, np.maximum(hill, cover), hill)
    creek, half = polyline(x, z, CREEK)
    hill = hill * np.where(tunnel, 1, smooth(0.6, 5, creek - half))
    rough = 0.35 * bumps * smooth(2.0, 4.5, np.abs(sr - RT)) * smooth(2.0, 4.0, polyline(x, z, ROAD)[0])
    return 0.28 + rough + hill - np.where(tunnel, 0, 3.12 * smooth(half + 1.6, half, creek) + 0.5 * smooth(half * 0.75, 0, creek + bumps))


# ---------------------------------------------------------------- 貼圖
# 檔名含「枕木」「道碴」「地面」的物件不會畫在小地圖上(web_export.MINIMAP_SKIP_TEXTURES)
PALETTE = {
    "white": (226, 222, 211), "trim": (176, 172, 162), "dark": (34, 32, 31), "black": (18, 17, 17), "timber": (92, 64, 44),
    "rust": (128, 52, 36), "rustdark": (88, 36, 27), "concrete": (186, 182, 170), "brass": (205, 160, 72), "ridge": (112, 62, 46),
    "orange": (226, 126, 30), "green": (40, 66, 48), "glass": (52, 62, 66), "chrome": (190, 192, 192), "blue": (52, 84, 148),
    "skin": (222, 176, 142), "tank": (138, 136, 130), "barrel": (122, 62, 40), "pole": (98, 78, 58), "post": (228, 226, 218),
    "coal": (30, 30, 32), "wire": (40, 38, 36), "red": (160, 44, 36), "yellow": (236, 200, 80),
}


def save(array, name):
    image = array if isinstance(array, Image.Image) else Image.fromarray(np.clip(array, 0, 255).astype(np.uint8))
    image.save(os.path.join(TEX, name), quality=93)


def swatch(name):
    i = list(PALETTE).index(name)
    return (i % 8 + 0.5) / 8, 1 - (i // 8 + 0.5) / 8


def tint(base, *layers):
    """base 顏色乘上各層明暗(每層以 1 為中性)"""
    shade = np.ones_like(layers[0])
    for layer in layers:
        shade = shade * layer
    return np.array(base, float)[None, None] * shade[..., None]


def make_siding():
    """直條灰白木板:2.4 公尺見方、8 片板"""
    n = 512
    x = np.arange(n) % 64
    board = np.random.default_rng(1).uniform(0.93, 1.05, 8)[np.arange(n) // 64]
    groove = np.where(x < 5, 0.62, np.where(x < 9, 1.08, 1.0))
    streak = 0.86 + 0.28 * zoom(np.random.default_rng(2).random((10, 128)), (n / 10, 4), order=1)
    stain = 0.88 + 0.24 * noise(n, n, 4, 3)
    save(tint((196, 193, 184), np.tile(board * groove, (n, 1)), streak, stain), "dc_siding.png")


def make_metal(name, base, seed, along):
    """浪板屋面;along=0 時接縫沿圖的橫向"""
    n = 512
    line = np.arange(n) % 32
    seam = np.where(line < 3, 1.18, np.where(line < 6, 0.68, 1.0))
    shade = np.tile(seam[:, None], (1, n)) if along == 0 else np.tile(seam, (n, 1))
    return tint(base, shade, 0.82 + 0.36 * noise(n, n, 5, seed), 0.94 + 0.12 * np.random.default_rng(seed).random((n, n)))


def make_roof_atlas():
    """gableroof 圖集:左 3/4 兩個斜面(屋脊在 u=0.375),右 1/4 上下兩格是山牆"""
    siding = np.asarray(Image.open(os.path.join(TEX, "dc_siding.png")).convert("RGB"), float)
    image = np.zeros((1024, 1024, 3))
    roof = make_metal("", (146, 66, 58), 11, 0)
    image[:, :768] = np.tile(roof, (2, 2, 1))[:, :768]
    u = np.abs(np.arange(768) / 1024 - 0.375) / 0.375  # 屋脊 0、屋簷 1
    image[:, :768] *= (1.06 - 0.20 * u ** 3)[None, :, None]
    wall = np.tile(np.asarray(Image.fromarray(siding.astype(np.uint8)).resize((128, 256)), float), (4, 2, 1))
    image[:, 768:] = wall
    save(image, "dc_roof.png")
    tile = np.zeros((1024, 1024, 3))
    yy, xx = np.mgrid[0:1024, 0:768]
    row = xx // 32
    brick = (yy + (row % 2) * 24) // 48
    tone = np.random.default_rng(4).uniform(0.82, 1.12, (64, 64))[row % 64, brick % 64]
    edge = np.where((xx % 32 < 4) | ((yy + (row % 2) * 24) % 48 < 4), 0.66, 1.0)
    tile[:, :768] = tint((204, 112, 92), tone, edge)
    tile[:, 768:] = np.array((222, 216, 202)) * (0.9 + 0.2 * noise(1024, 256, 6, 9))[..., None]
    save(tile, "dc_tile.png")


def make_shed_roof():
    save(make_metal("", (142, 112, 96), 21, 1), "dc_shedroof.png")


def make_windows():
    for lit in (False, True):
        im = Image.new("RGB", (192, 288), (196, 193, 184))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 191, 287], fill=(30, 36, 32))
        for i in range(3):
            for j in range(4):
                x, y = 18 + i * 54, 20 + j * 64
                color = ((196, 226, 160) if (i + j) % 3 else (170, 206, 134)) if lit else ((62, 74, 78) if (i + j) % 2 else (48, 58, 62))
                d.rectangle([x, y, x + 46, y + 56], fill=color)
        save(im, "室內_燈_dc_window.png" if lit else "dc_window.png")
    im = Image.new("RGB", (128, 128), (60, 44, 30))
    d = ImageDraw.Draw(im)
    for i in range(2):
        for j in range(2):
            d.rectangle([10 + i * 56, 10 + j * 56, 60 + i * 56, 60 + j * 56], fill=(255, 214, 92))
    save(im, "室內_燈_dc_cabin.png")
    save(Image.new("RGB", (16, 16), (255, 206, 120)), "室內_燈_dc_lamp.png")


def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", size)


def ornament(d, x, y, s, color):
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        d.polygon([(x, y), (x + dx * s - dy * s * .3, y + dy * s + dx * s * .3), (x + dx * s * 1.35, y + dy * s * 1.35),
                   (x + dx * s + dy * s * .3, y + dy * s - dx * s * .3)], fill=color)


def make_signs():
    im = Image.new("RGB", (1024, 128), (28, 27, 26))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, 1017, 121], outline=(206, 200, 184), width=4)
    d.text((512, 62), "DUCHESS MINING Co.", font=font(68), fill=(228, 222, 206), anchor="mm")
    for x in (50, 974):
        ornament(d, x, 62, 18, (228, 222, 206))
    save(im, "dc_sign.png")
    im = Image.new("RGB", (2048, 340), (198, 160, 88))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, 2033, 325], fill=(238, 222, 170), outline=(40, 32, 22), width=8)
    d.text((1024, 130), "DUCHESS MINING Co.", font=font(138), fill=(34, 28, 22), anchor="mm")
    d.text((1024, 264), "after the model built by J & M, 2018", font=font(58), fill=(54, 44, 32), anchor="mm")
    for x in (110, 1938):
        ornament(d, x, 130, 36, (34, 28, 22))
    save(im, "dc_plaque.png")
    im = Image.new("RGBA", (512, 512), (150, 36, 32, 0))  # 自繪的圓徽,不用真實鐵路公司的商標
    d = ImageDraw.Draw(im)
    d.ellipse([6, 6, 505, 505], fill=(206, 200, 186, 255))
    d.ellipse([22, 22, 489, 489], fill=(158, 38, 34, 255))
    d.ellipse([112, 112, 399, 399], fill=(240, 234, 220, 255))
    d.polygon([(132, 320), (214, 190), (252, 246), (300, 166), (380, 320)], fill=(64, 76, 74, 255))
    d.polygon([(300, 166), (276, 206), (296, 220), (312, 204), (322, 210)], fill=(250, 250, 246, 255))
    d.polygon([(214, 190), (194, 222), (212, 232), (232, 218)], fill=(250, 250, 246, 255))
    for text, start in (("DUCHESS MINE", -90), ("RAILWAY", 90)):
        step = 15 if start < 0 else -17
        for i, letter in enumerate(text):
            a = start + (i - (len(text) - 1) / 2) * step
            glyph = Image.new("RGBA", (80, 80), (240, 234, 220, 0))
            ImageDraw.Draw(glyph).text((40, 40), letter, font=font(48), fill=(240, 234, 220, 255), anchor="mm")
            glyph = glyph.rotate(-(a + 90) if start < 0 else -(a - 90), resample=Image.BICUBIC)
            x, y = 256 + 190 * math.cos(math.radians(a)), 256 + 190 * math.sin(math.radians(a))
            im.alpha_composite(glyph, (int(x - 40), int(y - 40)))
    save(im, "dc_badge.png")


def make_planks():
    n = 512
    grain = 0.8 + 0.4 * zoom(np.random.default_rng(6).random((8, 128)), (64, 4), order=1)
    x = np.arange(n) % 128
    gap = np.tile(np.where(x < 5, 0.35, np.where(x < 9, 1.25, 1.0)), (n, 1))
    board = np.tile(np.random.default_rng(7).uniform(0.85, 1.15, 4)[np.arange(n) // 128], (n, 1))
    save(tint((58, 52, 49), grain, gap, board, 0.85 + 0.3 * noise(n, n, 5, 8)), "dc_fascia.png")
    wood = zoom(np.random.default_rng(9).random((96, 8)), (n / 96, 64), order=1)
    save(tint((74, 44, 30), 0.68 + 0.6 * wood, 0.85 + 0.3 * noise(n, n, 4, 10)), "dc_rim.png")
    save(tint((84, 62, 48), 0.66 + 0.6 * wood, 0.8 + 0.4 * noise(n, n, 6, 12)), "dc_枕木.png")
    steel = tint((122, 74, 52), 0.72 + 0.5 * noise(n, n, 6, 13), 0.94 + 0.12 * np.random.default_rng(14).random((n, n)))
    save(steel, "dc_steel.png")
    rng = np.random.default_rng(15)
    yy, xx = np.mgrid[0:n, 0:n]
    row = yy // 32
    shift = (row % 2) * 32
    edge = np.where((yy % 32 < 3) | ((xx + shift) % 64 < 3), 0.55, 1.0)
    tone = rng.uniform(0.72, 1.18, (16, 8))[row, ((xx + shift) // 64) % 8]
    save(tint((92, 58, 46), edge, tone, 0.85 + 0.3 * noise(n, n, 6, 16)), "室內_dc_brick.png")


def make_gravel(name, base, seed, count=5200, spread=0.35):
    """碎石:大量小石塊疊畫,四邊可接續"""
    n, rng = 512, np.random.default_rng(seed)
    im = Image.new("RGB", (n, n), tuple(int(c * 0.5) for c in base))
    d = ImageDraw.Draw(im)
    for _ in range(count):
        x, y, r = rng.random() * n, rng.random() * n, rng.uniform(3, 9)
        k = rng.uniform(1 - spread, 1 + spread)
        shape = [(r * rng.uniform(.7, 1.1) * math.cos(a), r * rng.uniform(.6, 1) * math.sin(a)) for a in np.linspace(0, 5.3, 6)]
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                if -12 < x + ox < n + 12 and -12 < y + oy < n + 12:
                    d.polygon([(x + ox + a + 1, y + oy + b + 2) for a, b in shape], fill=tuple(int(c * k * 0.55) for c in base))
                    d.polygon([(x + ox + a, y + oy + b) for a, b in shape], fill=tuple(min(255, int(c * k)) for c in base))
    save(im, name)


def rock_array(n, seed):
    """岩石:分層雜訊加裂縫"""
    a, b = noise(n, n, 5, seed, 6), noise(n, n, 9, seed + 1, 5)
    crack = np.minimum(np.abs(a - 0.5), np.abs(b - 0.5)) * 14
    gy, gx = np.gradient(gaussian_filter(a * 0.7 + b * 0.5, 1.2))
    relief = np.clip(1 + (gy * 1.0 + gx * 0.7) * 26, 0.55, 1.5)
    warm = noise(n, n, 3, seed + 2)[..., None]
    color = np.array((188, 168, 140.)) * warm + np.array((146, 142, 134.)) * (1 - warm)
    return color * (relief * (0.5 + 0.5 * np.clip(crack, 0, 1)) * (0.8 + 0.4 * b))[..., None]


def make_rock_water():
    save(rock_array(1024, 31), "dc_rock.png")
    n = 512
    a = noise(n, n, 6, 41, 5)
    ripple = np.clip(1 - np.abs(a - 0.5) * 16, 0, 1)
    save(np.array((62, 78, 70.)) * (0.8 + 0.4 * a)[..., None] + ripple[..., None] * np.array((74, 84, 82.)), "dc_water.png")


def foliage(size, strokes, palette, seed, needle):
    """把 (x, y, 深淺 0~1) 的枝葉點由暗到亮畫成一簇簇針葉,返回去背圖"""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", size, (*palette[0], 0))
    d = ImageDraw.Draw(im)
    for x, y, light in strokes:
        k = np.clip(light + rng.uniform(-0.16, 0.16), 0, 1) * (len(palette) - 1)
        i = min(int(k), len(palette) - 2)
        color = tuple(int(a + (b - a) * (k - i)) for a, b in zip(palette[i], palette[i + 1]))
        for _ in range(4):
            a, r = rng.uniform(0, 2 * math.pi), needle * rng.uniform(0.5, 1.2)
            d.line([x, y, x + r * math.cos(a), y + r * math.sin(a) * 0.7], fill=(*color, 255), width=3)
    im = im.resize((size[0] // 2, size[1] // 2), Image.LANCZOS)
    data = np.asarray(im).copy()
    data[..., 3] = np.where(data[..., 3] > 110, 255, 0)
    data[:3, :, 3] = 0  # 上緣留空,貼圖重複時樹頂才不會出現細線
    return Image.fromarray(data)


def make_spruces():
    """高瘦、枝葉成團的雲杉;貼圖寬高比 0.6,樹只占中間一條"""
    W, H = 1228, 2048
    greens = [(22, 26, 19), (46, 52, 36), (76, 82, 56), (110, 114, 80), (140, 140, 104)]
    blues = [(24, 34, 32), (52, 72, 66), (88, 112, 102), (128, 152, 138), (166, 184, 168)]
    for index, (palette, wide, seed) in enumerate(((greens, 0.34, 1), (greens, 0.29, 2), (greens, 0.38, 3), (blues, 0.44, 4))):
        rng, strokes = np.random.default_rng(seed), []
        phase = rng.uniform(0, 6, 3)
        for _ in range(620):  # 每根枝條
            t = rng.random() ** 1.12 * 0.97
            reach = W * wide * ((1 - t) ** 0.8 * (0.93 if t > 0.05 else 0.6) + 0.05) * rng.uniform(0.66, 1.06)
            reach *= 1 + 0.16 * math.sin(t * 34 + phase[0]) + 0.10 * math.sin(t * 71 + phase[1])
            a = rng.uniform(0, 2 * math.pi)
            base_y = H * (0.955 - t * 0.93)
            for s in np.linspace(0.15, 1, 15):
                x = W / 2 + reach * s * math.cos(a) + rng.normal(0, 7)
                y = base_y + reach * s * (0.30 - 0.14 * s) + rng.normal(0, 7) + reach * s * math.sin(a) * 0.16
                light = 0.30 + 0.26 * s + 0.20 * math.sin(a) * s + 0.14 * math.cos(a + math.pi) * s - 0.10 * (1 - t)
                strokes.append((x, min(y, H * 0.965), light, math.sin(a) * s))
        strokes.sort(key=lambda p: p[3])
        im = foliage((W, H), [p[:3] for p in strokes], palette, seed + 50, 17)
        trunk = Image.new("RGBA", im.size, (*palette[0], 0))
        d = ImageDraw.Draw(trunk)
        cx, h = im.width / 2, im.height
        d.polygon([(cx - 9, h - 4), (cx + 9, h - 4), (cx + 2, h * 0.2), (cx - 2, h * 0.2)], fill=(64, 48, 36, 255))
        trunk.alpha_composite(im)
        save(trunk, f"dc_spruce{index + 1}.png")


def make_bushes():
    W, H = 768, 1280
    sets = [[(34, 38, 16), (68, 74, 30), (106, 110, 46), (144, 142, 66)], [(30, 40, 18), (58, 74, 34), (88, 104, 50), (122, 134, 74)]]
    for index, palette in enumerate(sets):
        rng, strokes = np.random.default_rng(70 + index), []
        for _ in range(34):  # 葉團
            a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random())
            cx, cy = W / 2 + r * math.cos(a) * W * 0.33, H * 0.70 + r * math.sin(a) * H * 0.19
            size = rng.uniform(50, 96)
            for _ in range(70):
                b, q = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random())
                strokes.append((cx + q * size * math.cos(b), min(cy + q * size * 0.8 * math.sin(b), H * 0.985),
                                0.5 - 0.36 * q * math.sin(b) - 0.22 * (cy - H * 0.7) / (H * 0.19), cy))
        strokes.sort(key=lambda p: p[3] * 0.4 + p[2] * 90)
        save(foliage((W, H), [p[:3] for p in strokes], palette, 80 + index, 13), f"dc_bush{index + 1}.png")


def make_tufts():
    """軌旁的草叢:一把細葉"""
    for index, tones in enumerate((((74, 82, 36), (150, 146, 76)), ((96, 84, 46), (186, 164, 100)))):
        rng = np.random.default_rng(60 + index)
        im = Image.new("RGBA", (384, 640), (*tones[0], 0))
        d = ImageDraw.Draw(im)
        for _ in range(150):
            x, lean, top = 192 + rng.normal(0, 48), rng.normal(0, 70), rng.uniform(140, 470)
            k = rng.random()
            color = tuple(int(a + (b - a) * k) for a, b in zip(*tones))
            d.polygon([(x - 5, 639), (x + 5, 639), (x + lean * 0.4 + 3, 639 - top * 0.6), (x + lean, 639 - top)], fill=(*color, 255))
        data = np.asarray(im.resize((192, 320), Image.LANCZOS)).copy()
        data[..., 3] = np.where(data[..., 3] > 100, 255, 0)
        save(Image.fromarray(data), f"dc_tuft{index + 1}.png")


def make_ground():
    """整片地表一張圖:依高度、坡度、到軌道/路/溪的距離混色,並畫進樹與建物的接觸陰影"""
    n = 2048
    axis = (np.arange(n) + 0.5) / n * SIZE - SIZE / 2
    x, z = np.meshgrid(axis, axis)
    h = height(x, z)
    gz, gx = np.gradient(gaussian_filter(h, 3), SIZE / n)
    slope = np.hypot(gx, gz)
    rng = np.random.default_rng(90)
    fine, coarse, mid = rng.random((n, n)), noise(n, n, 9, 91, 5), noise(n, n, 60, 92, 4)
    fuzz = gaussian_filter(rng.random((n, n)), 0.8)
    fuzz = np.clip((fuzz - 0.5) * 3.6 + 0.5, 0, 1)

    def mix(a, b, k):
        return a + (np.asarray(b, float) - a) * k[..., None]

    grass = mix(np.broadcast_to(np.array((100, 100, 50.)), (n, n, 3)), (134, 122, 68), coarse)
    grass = mix(grass, (78, 86, 42), smooth(0.5, 0.85, mid) * 0.7)
    grass = mix(grass, (136, 108, 72), smooth(0.66, 0.9, noise(n, n, 26, 93, 4)) * 0.75)  # 露土
    color = grass * (0.72 + 0.56 * fuzz)[..., None]
    rock = np.tile(rock_array(1024, 31), (2, 2, 1)) * 1.1
    color = mix(color, rock, smooth(1.9, 2.8, slope + 0.5 * (coarse - 0.5)))
    creek, half = polyline(x, z, CREEK)
    stones = np.tile(np.asarray(Image.open(os.path.join(TEX, "dc_pebble.png")).convert("RGB").resize((256, 256)), float), (8, 8, 1))
    color = mix(color, stones, smooth(half + 1.5, half + 0.4, creek + mid - 0.5) * (h < 0))
    road, _ = polyline(x, z, ROAD)
    yard = np.hypot((x - 11.5) / 6.5, (z + 14) / 5.5) + (mid - 0.5) * 0.5
    dirt = np.array((168, 144, 114.)) * (0.78 + 0.28 * mid + 0.16 * fine)[..., None]
    dirt *= (1 - 0.24 * np.exp(-((road - 0.85) / 0.3) ** 2))[..., None]
    color = mix(color, dirt, np.maximum(smooth(2.5, 1.6, road + (mid - 0.5) * 1.6), smooth(1.05, 0.8, yard)))
    gravel = np.tile(np.asarray(Image.open(os.path.join(TEX, "dc_道碴.png")).convert("RGB").resize((256, 256)), float), (8, 8, 1)) * 1.25
    track = np.abs(ring_radius(x, z) - RT)
    color = mix(color, gravel, smooth(3.0, 2.0, track + (mid - 0.5) * 1.8))
    shade = np.ones((n, n))
    for tx, tz, size, kind in trees():
        reach = size * (0.13 if kind < 5 else 0.24)
        near = tuple(slice(max(0, int((c - 3 * reach + SIZE / 2) / SIZE * n)), int((c + 3 * reach + SIZE / 2) / SIZE * n) + 1) for c in (tz, tx))
        shade[near] *= 1 - 0.42 * np.exp(-((x[near] - tx) ** 2 + (z[near] - tz) ** 2) / reach ** 2)
    for bx, bz, w, l in ((TIPPLE[0], 0, 22, 13), (CABIN[0], CABIN[1], 4.6, 3.8)):
        out = np.hypot(np.maximum(np.abs(x - bx) - w / 2, 0), np.maximum(np.abs(z - bz) - l / 2, 0))
        shade *= 1 - 0.4 * np.exp(-out / 1.1)
    color = color * shade[..., None] * 1.22  # 網頁版地形的環境光較低,先調亮
    picture = Image.fromarray(np.clip(color, 0, 255).astype(np.uint8)[::-1])
    save(picture, "dc_ground.jpg")
    # 小地圖:+X 在左
    small = picture.transpose(Image.FLIP_LEFT_RIGHT).resize((970, 970), Image.LANCZOS)
    a = (np.arange(970) + 0.5) / 10 - SIZE / 2
    mx, mz = np.meshgrid(-a, -a)
    data = np.dstack([np.asarray(small), np.full((970, 970), 255, np.uint8)])
    edge = ring_radius(mx, mz)
    data[edge > RB] = (74, 50, 36, 255)
    data[edge > RB + 2.4] = (222, 214, 200, 255)
    Image.fromarray(data).convert("RGB").save(os.path.join(ROOT, "textures", "map_duchess_claude.png"))


def make_sky():
    """攝影棚布幕:暖白漸層加柔和直褶,地平線以下是桌布"""
    w, h = 2048, 1024
    y = np.linspace(0, 1, h)[:, None]
    color = np.array((206, 200, 196.)) + smooth(0, 0.5, y)[..., None] * np.array((26, 20, 12.))
    u = np.arange(w) / w * 2 * math.pi  # 用整數倍頻率,左右邊才接得起來
    fold = sum(a * np.sin(k * u + p + 0.7 * np.sin(2 * u + k)) for k, a, p in ((7, 1.0, 0.4), (17, 0.7, 2.1), (31, 0.4, 4.0)))
    color = np.broadcast_to(color, (h, w, 3)) * (1 + 0.016 * fold[None, :] * smooth(0.52, 0.30, y))[..., None]
    save(Image.fromarray(np.clip(color, 0, 255).astype(np.uint8)), "dc_sky.png")
    cloth = tint((234, 226, 214), 0.95 + 0.08 * noise(512, 512, 4, 95))
    save(cloth, "dc_桌面地面.png")


def make_palette():
    im = Image.new("RGB", (256, 256), (128, 128, 128))
    for i, color in enumerate(PALETTE.values()):
        im.paste(color, (i % 8 * 32, i // 8 * 32, i % 8 * 32 + 32, i // 8 * 32 + 32))
    save(im, "dc_palette.png")
    save(Image.new("RGB", (64, 64), PALETTE["orange"]), "dc_orange.png")


def make_gravels():
    make_gravel("dc_道碴.png", (112, 106, 102), 17)
    make_gravel("dc_pebble.png", (172, 146, 112), 18, 2600, 0.45)


# 第二批要用到第一批畫好的圖
STAGES = [["spruces", "palette", "siding", "shed_roof", "windows", "signs", "planks", "gravels", "rock_water", "bushes", "tufts", "sky"],
          ["roof_atlas", "ground"]]


def run_texture(name):
    globals()["make_" + name]()


def make_textures(only):
    for stage in STAGES:
        names = [name for name in stage if not only or name in only]
        if names:
            with ProcessPoolExecutor(min(4, len(names))) as pool:
                list(pool.map(run_texture, names))


# ---------------------------------------------------------------- 場景檔
class Scene:
    def __init__(self, seed=1):
        self.groups, self.rng = [], np.random.default_rng(seed)

    def group(self, title):
        self.groups.append((title, []))

    def add(self, line):
        self.groups[-1][1].append(line)

    def text(self):
        """同一組內依指令與貼圖排序,同貼圖的物件才能合併繪製"""
        out = []
        for title, lines in self.groups:
            key = lambda s: (s.split()[0], next((t for t in s.split() if t.endswith((".png", ".jpg"))), ""))
            out += ["", f"# --- {title} ---"] + sorted(lines, key=key)
        return out

    def box(self, x, y, z, w, d, h, tex, tu=None, tv=None, rx=0, ry=0, rz=0, u=None, v=None):
        """角度以世界座標為準(引擎在航向 90 度時會把物件轉 180 度,這裡先抵銷);tex 是色票名稱或貼圖檔名;tu、tv 是貼圖一張涵蓋的公尺數,None 表示每面剛好一張"""
        if tex in PALETTE:
            pu, pv = swatch(tex)
            tail = f"dc_palette.png {pu:.4f} {pv:.4f} 0 2 0.001 0.001"
        else:
            us = 4 if tu is None else 4 * w / tu
            vs = 3 if tv is None else 3 * h / tv
            u = (0 if tu is None else self.rng.random()) if u is None else u
            v = (0.01 if tv is None else self.rng.random()) if v is None else v
            tail = f"{tex} {u:.3f} {v:.3f} 0 2 {us:.3f} {vs:.3f}"
        self.add(f"building {x:.3f} {y:.3f} {z:.3f} {rx:.2f} {ry + 180:.2f} {rz:.2f} {w:.3f} {d:.3f} {h:.3f} 沿線/{tail}")

    def wall(self, x, y, z, w, d, h, tex="dc_siding.png", t=2.4):
        """大塊量體:正背面與兩側各用一個方塊,直條才會一樣寬"""
        self.box(x, y, z, w - 0.03, d, h, tex, t, t, v=0)
        self.add(f"building {x:.3f} {y:.3f} {z:.3f} 0 0 0 {w:.3f} {d - 0.03:.3f} {h:.3f} 沿線/{tex} 0.1 0 0 2 {4 * d / t:.3f} {3 * h / t:.3f}")

    def beam(self, a, b, size, tex, depth=None):
        """連接兩點的方形桿件"""
        dx, dy, dz = (b[i] - a[i] for i in range(3))
        flat = math.hypot(dx, dz)
        ry, rx = math.degrees(math.atan2(dx, dz)), math.degrees(math.atan2(flat, dy))
        self.add_box_along(a, rx, ry, size, depth or size, math.sqrt(flat * flat + dy * dy), tex)

    def add_box_along(self, a, rx, ry, w, d, length, tex):
        if tex in PALETTE:
            self.box(a[0], a[1], a[2], w, d, length, tex, rx=rx, ry=ry)
        else:
            self.box(a[0], a[1], a[2], w, d, length, tex, 1.0, 3.0, rx=rx, ry=ry)

    def cylinder(self, x, y, z, r, h, color, rx=0, ry=0, rz=0):
        u, v = swatch(color)
        self.add(f"cylinder {x:.3f} {y:.3f} {z:.3f} {rx} {ry + 180} {rz} {r} {h} 沿線/dc_palette.png {u:.4f} {v:.4f} 0 0 1000 1000")

    def sphere(self, x, y, z, r, color):
        u, v = swatch(color)
        self.add(f"sphere {x:.3f} {y:.3f} {z:.3f} 0 0 0 {r} 沿線/dc_palette.png {u:.4f} {v:.4f} 0 0 1000 1000")

    def gable(self, x, y, z, w, l, ridge, tex="dc_roof.png", ry=0, eave=0.5, ends=0.45):
        self.add(f"gableroof {x:.3f} {y:.3f} {z:.3f} 0 {ry} 0 {w} {l} {ridge} 0 {eave} {ends} 沿線/{tex}")

    def rock(self, x, y, z, w, l, h, lean=10):
        r = self.rng
        k = r.uniform(0.55, 0.85, 2)
        self.add(f"flexroof {x:.2f} {y:.2f} {z:.2f} {r.uniform(-lean, lean):.1f} {r.uniform(0, 360):.1f} {r.uniform(-lean, lean):.1f} "
                 f"{w:.2f} {l:.2f} {w * k[0]:.2f} {l * k[1]:.2f} {h:.2f} {r.uniform(-.12, .12) * w:.2f} {r.uniform(-.12, .12) * l:.2f} 沿線/dc_rock.png")

    def window(self, x, y, z, side, lit=False, w=1.05, h=1.6):
        """貼在牆面上的窗;side 是牆面朝向:-z、-x、+x"""
        tex = "室內_燈_dc_window.png" if lit else "dc_window.png"
        if side == "-z":
            self.box(x, y - 0.12, z, w + 0.34, 0.16, h + 0.24, "trim")
            self.box(x, y, z - 0.06, w, 0.16, h, tex)
        else:
            s = -1 if side == "-x" else 1
            self.box(x, y - 0.12, z, 0.16, w + 0.34, h + 0.24, "trim")
            self.box(x + s * 0.06, y, z, 0.16, w, h, tex)


def ring(r, phi):
    """北半圓上角度 phi(度)、半徑 r 的點"""
    a = math.radians(phi)
    return -r * math.cos(a), HS + r * math.sin(a)


def oval(step, r):
    """沿跑道形一圈,返回 [(x, z, 向外法線角 ry, 該段長)];ry 使物件的 -z 朝外"""
    out = []
    count = max(1, round(math.radians(180) * r / step))
    for side in (0, 1):
        for i in range(count):
            a = math.pi * (i + 0.5) / count + side * math.pi
            x, z = -r * math.cos(a), (HS if side == 0 else -HS) + r * math.sin(a)
            nx, nz = -math.cos(a), math.sin(a)
            out.append((x, z, math.degrees(math.atan2(-nx, -nz)), 2 * r * math.tan(math.pi / count / 2)))
    n = round(2 * HS / step)
    for s in (-1, 1):
        for i in range(n):
            out.append((s * r, -HS + 2 * HS * (i + 0.5) / n, 90 if s < 0 else -90, 2 * HS / n))
    return out


def track_points(step):
    """沿軌道等距取點 [(x, z, ry)],ry 使物件的 z 軸順著軌道"""
    arc, straight = math.pi * RT, 2 * HS
    total, out = 2 * (arc + straight), []
    n = round(total / step)
    for i in range(n):
        s = (i + 0.5) * total / n
        if s < straight:
            out.append((-RT, -HS + s, 0.0))
        elif s < straight + arc:
            phi = math.degrees((s - straight) / RT)
            out.append((*ring(RT, phi), phi))
        elif s < 2 * straight + arc:
            out.append((RT, HS - (s - straight - arc), 180.0))
        else:
            a = (s - 2 * straight - arc) / RT
            out.append((RT * math.cos(a), -HS - RT * math.sin(a), 180 + math.degrees(a)))
    return out, total / n


def trees():
    """[(x, z, 高, 種類)];種類 1~3 雲杉、4 藍雲杉、5~6 灌木"""
    out = [(19.5, 19, 19, 1), (16, 22, 21, 2), (12.5, 20.5, 20, 1), (14.5, 27, 23, 3), (10, 25.5, 23, 2), (20, 27, 21, 1),
           (11, 33, 24, 1), (6.5, 31, 23, 2), (1.5, 32, 24, 1), (24, 23, 16, 3), (17, 34, 19, 2), (5, 39, 20, 3),
           (-7, 30, 21, 1), (-10, 33, 23, 2), (-13, 28, 19, 3), (-16.5, 31, 22, 1), (-20, 26.5, 18, 2), (-14, 36, 20, 1),
           (-6, 38, 20, 2), (-22, 30.5, 17, 3), (-10, 24.5, 16, 2), (-26, 26, 14, 1), (-1, 43, 17, 1), (-18, 38, 17, 2),
           (4.3, 16.5, 11, 2), (0.6, 15, 13, 1), (-3.2, 10.5, 15, 2), (-3.8, 6, 10, 1),
           (-15.5, -11.5, 13.5, 4), (-30.9, -20, 14.5, 1)]
    bushes = [(-8.5, 3, 5.0, 6), (-13, 8, 4, 5), (-15.5, 11, 4.4, 6), (-12.5, 13, 3.6, 5), (-16, 3, 3.4, 5), (-20.5, -3.6, 2.6, 6),
              (-14, 18, 4.4, 5), (-17, 21, 4, 6), (-9, 17, 3.4, 5), (5.5, -6, 3.2, 6), (4.6, -9.5, 2.6, 5), (19.5, -14.5, 3.2, 5),
              (21.6, -13, 2.6, 6), (13.5, -43.5, 3.4, 5), (16, -42.3, 3.0, 6), (18.5, -41, 2.4, 5), (-6, -45, 2.2, 5), (-12.5, -43.2, 2.6, 6),
              (-15, -42, 2.0, 5), (-20.3, -38.2, 2.2, 6), (-29.8, -13, 2.2, 5), (-30.6, -24.5, 2.4, 6), (30.2, -26, 2.2, 5), (-5.8, -22.6, 2.0, 6),
              (-4.6, -19.2, 1.8, 5), (-12, -8, 2.0, 5), (-18, -14, 1.7, 6), (-30.8, 10.5, 1.9, 5), (-10.5, -1, 2.4, 5), (3.2, 3, 3.2, 6)]
    rng = np.random.default_rng(3)  # 隧道東口上方與山腰的灌叢帶
    for _ in range(46):
        x, z = ring(rng.uniform(19, 31.5), rng.uniform(PHI_E + 3, 50))
        bushes.append((x, z, rng.uniform(1.8, 3.4), int(rng.integers(5, 7))))
    for _ in range(50):
        x, z = ring(rng.uniform(20, 31.5), rng.uniform(50, 172))
        bushes.append((x, z, rng.uniform(1.6, 3.2), int(rng.integers(5, 7))))
    return out + bushes


def build_base(s):
    s.group("底座:深色直板圍邊隨地形起伏,下緣一圈黃銅條與木底座")
    for x, z, ry, length in oval(0.85, RB):
        k = (RB - 0.35) / RB
        edge = [(x * k + t * length * math.cos(math.radians(ry)), (z if abs(z) < HS else math.copysign(HS, z) + (z - math.copysign(HS, z)) * k)
                 - t * length * math.sin(math.radians(ry))) for t in (-0.5, 0, 0.5)]
        ground = [float(height(*p)) for p in edge]
        # 跨在洞門平面上的那片取低的一側,高起的部分由洞門擋住
        top = (min(ground) if max(ground) - min(ground) > 4 else max(ground)) + 0.14
        s.box(x, BAND_Y, z, length + 0.03, 0.9, top - BAND_Y, "dc_fascia.png", 3.4, 6.0, ry=ry)
    rings = [(RB + 0.55, 0.5, BAND_Y - 0.05, 0.75, "brass", 2.5), (RB - 0.4, 4.6, BASE_Y + 0.35, 1.5, "dc_rim.png", 2.5),
             (RB + 0.1, 5.0, BASE_Y, 1.1, "dc_rim.png", 2.5)]
    for r, thick, y, h, tex, step in rings:
        for i, (x, z, ry, length) in enumerate(oval(step, r)):
            # 以外緣長度當段長,外側才不會露縫
            s.box(x, y, z, length * (1 + thick / 2 / r) + 0.02, thick, h, tex, *(() if tex in PALETTE else (4.0, 2.0)), ry=ry)
            if tex == "brass" and i % 3 == 0:
                s.sphere(*(x + 0.27 * -math.sin(math.radians(ry)), y + h / 2, z + 0.27 * -math.cos(math.radians(ry))), 0.16, "ridge")
    s.box(0, BASE_Y - 0.25, 0, 420, 420, 0.25, "dc_桌面地面.png", 30, 30)
    count, width = 14, 19.0  # 銘牌沿正面弧線分段
    for i in range(count):
        a = -((i + 0.5) / count - 0.5) * width / (RB + 0.5)
        x, z = -(RB + 0.5) * math.sin(-a) + 1.5, -HS - (RB + 0.5) * math.cos(a)
        out = math.hypot(x, z + HS)
        x, z = x * (RB + 0.5) / out, -HS + (z + HS) * (RB + 0.5) / out
        ry = math.degrees(math.atan2(-x, -(z + HS)))
        s.add(f"building {x:.3f} -5.9 {z:.3f} 0 {ry + 180:.2f} 0 {width / count + 0.02:.3f} 0.3 3.1 沿線/dc_plaque.png {i / count - 0.75 * 4 / count:.4f} 0.01 0 2 {4 / count:.4f} 3")
    a = -12.5 / RB
    s.box((RB + 0.62) * math.sin(a), -5.9, -HS - (RB + 0.62) * math.cos(a), 3.3, 0.06, 3.3, "dc_badge.png", ry=math.degrees(-a))


def on_bridge(x, z):
    return x < 0 and -8.6 < z < 4.6


def build_track_bed(s):
    s.group("道碴與枕木(鋼軌由軌道指令產生)")
    points, length = track_points(1.3)
    for x, z, ry in points:
        if not on_bridge(x, z):
            s.box(x, 0.05, z, 3.1, length * 1.07, 0.42, "dc_道碴.png", 2.2, 2.2, ry=ry)
    points, _ = track_points(0.62)
    for x, z, ry in points:
        bridge = on_bridge(x, z)
        s.box(x, 0.30, z, 3.3 if bridge else 2.35, 0.3 if bridge else 0.26, 0.215, "dc_枕木.png", 2.4, 2.4, ry=ry)


def build_bridge(s):
    s.group("東側鈑梁橋、橋台與溪谷")
    for side in (-1, 1):
        x = -RT + side * 1.35
        s.box(x, -1.75, -2, 0.16, 13.4, 2.0, "red")
        for y in (-1.8, 0.16):
            s.box(x, y, -2, 0.62, 13.4, 0.14, "rust")
        for i in range(15):
            s.box(x, -1.72, -8.5 + i * 13 / 14, 0.5, 0.11, 1.9, "rust")
        # 橋面外側的矮欄板
        s.box(-RT + side * 1.95, 0.30, -2, 0.10, 13.4, 0.42, "rust")
    s.box(-RT, 0.18, -2, 2.45, 13.2, 0.29, "dark")  # 蓋住引擎畫的道床
    for z, face in ((-9.3, 1), (5.3, -1)):
        s.box(-RT, -4.2, z, 5.4, 1.7, 4.45, "concrete")
        s.box(-RT, -4.2, z + face * 1.1, 4.4, 1.0, 2.35, "concrete")
        for side in (-1, 1):
            s.box(-RT + side * 2.5, 0.2, z, 0.5, 1.9, 0.55, "concrete")
            s.box(-RT + side * 3.1, -4.2, z - face * 0.9, 0.9, 2.6, 4.3, "concrete", ry=side * face * 24)
    s.box(-25.3, -3.1, 2, 14.2, 20, 0.12, "dc_water.png", 9, 9)
    rng = np.random.default_rng(8)
    for _ in range(46):
        t = rng.random()
        x, z = -31.5 + 12 * t, -2 + 7.5 * max(0, t - 0.45) + rng.normal(0, 1.9)
        size = rng.uniform(0.35, 1.0)
        s.rock(x, float(height(x, z)) - 0.15, z, size, size * 0.9, size * 0.7)


def build_tunnel(s):
    s.group("隧道:鋼板洞門、磚砌內襯與燈")
    for phi, face in ((PHI_E, -1), (PHI_W, 1)):
        def at(r, along=0.0):
            x, z = ring(r, phi)
            a = math.radians(phi)
            return x + along * face * math.sin(a), z + along * face * math.cos(a)
        inner, outer = (17.6, 33.0)
        for r0, r1, y, h in ((inner, 23.2, -0.6, 9.9), (28.8, outer, -0.6, 9.9), (23.2, 28.8, 6.3, 3.0)):
            x, z = at((r0 + r1) / 2)
            s.box(x, y, z, r1 - r0, 1.7, h, "dc_steel.png", 3, 3, ry=phi)
            panels = max(1, round((r1 - r0) / 1.9))
            for i in range(panels + 1):
                x, z = at(r0 + (r1 - r0) * i / panels, 0.95)
                s.box(x, y, z, 0.24, 0.3, h, "timber", ry=phi)
        for y, r0, r1 in ((9.15, inner, outer), (6.2, inner, outer), (3.1, inner, 23.2), (3.1, 28.8, outer)):
            x, z = at((r0 + r1) / 2, 0.95)
            s.box(x, y, z, r1 - r0 + 0.2, 0.34, 0.28, "timber", ry=phi)
        x, z = at((inner + outer) / 2)
        s.box(x, 9.25, z, outer - inner + 0.3, 2.3, 0.22, "ridge", ry=phi)
    count = 46
    step = (PHI_W - PHI_E) / count
    for i in range(count):
        phi = PHI_E + (i + 0.5) * step
        for r, y, w, h, tex, tu in ((22.9, 0, 0.5, 6.3, "室內_dc_brick.png", None), (29.1, 0, 0.5, 6.3, "室內_dc_brick.png", None),
                                    (RT, 6.2, 6.7, 0.4, "室內_dc_brick.png", None), (RT, 0.02, 6.2, 0.3, "dc_道碴.png", 2.2)):
            x, z = ring(r, phi)
            length = math.radians(step) * (r + w / 2) + 0.04
            if tu:
                s.box(x, y, z, w, length, h, tex, tu, tu, ry=phi)
            else:
                # 磚面一張 3.2 公尺見方;頂板看到的是底面,直向要改依段長換算
                s.box(x, y, z, w, length, h, tex, 3.2 if w > 1 else 3.2 * w / length, 3.2 * h / length if w > 1 else 3.2, ry=phi, u=0, v=0)
        if i % 4 == 1:
            for r, w in ((23.35, 0.32), (28.65, 0.32)):
                x, z = ring(r, phi)
                s.box(x, 0.3, z, w, 0.36, 5.7, "timber", ry=phi)
            x, z = ring(RT, phi)
            s.box(x, 5.75, z, 5.6, 0.36, 0.4, "timber", ry=phi)
            x, z = ring(28.4, phi)
            s.box(x, 3.6, z, 0.22, 0.3, 0.42, "室內_燈_dc_lamp.png", ry=phi)


def build_rocks(s):
    s.group("岩石:洞口旁的岩壁、山頂岩塊與散石")
    rng = np.random.default_rng(21)
    for _ in range(34):  # 東洞口內側的直立岩壁
        x, z = ring(rng.uniform(15.8, 21.8), rng.uniform(3, 13.5))
        y = float(height(x, z))
        tall = rng.uniform(3.5, 8.6) * (0.55 + 0.45 * smooth(22.5, 18, ring_radius(x, z)))
        if math.hypot(x, z - HS) + 1.6 > 23.0:
            continue
        s.rock(x, y - 1.2, z, rng.uniform(1.6, 3.0), rng.uniform(1.6, 2.8), tall, 6)
    for _ in range(38):  # 山頂正面的岩塊
        x, z = rng.normal(1.8, 4.2), rng.uniform(17.5, 24)
        y = float(height(x, z))
        s.rock(x, y - 2.2, z, rng.uniform(2.6, 5.4), rng.uniform(2.4, 4.6), rng.uniform(3.6, 7.0) * (1 - 0.06 * abs(x - 1.8)), 9)
    for _ in range(34):
        x, z = rng.uniform(-20, 5), rng.uniform(-24, 16)
        size = rng.uniform(0.35, 1.25)
        if polyline(x, z, ROAD)[0] < 3 or ring_radius(x, z) > 22.5 or math.hypot(x - CABIN[0], z - CABIN[1]) < 4:
            continue
        s.rock(x, float(height(x, z)) - size * 0.25, z, size * 1.3, size, size * 0.8, 14)
    placed = 0
    while placed < 95:  # 坡度太陡、草長不住的地方露出岩塊,也遮住地表貼圖被拉長的部分
        x, z = rng.uniform(-22, 8), rng.uniform(-4, 24)
        gx, gz = float(height(x + 1, z) - height(x - 1, z)) / 2, float(height(x, z + 1) - height(x, z - 1)) / 2
        if math.hypot(gx, gz) < 1.75 or ring_radius(x, z) > 21 or height(x, z) < -1.5:
            continue
        placed += 1
        size = rng.uniform(1.6, 3.2)
        s.rock(x, float(height(x, z)) - size * 0.75, z, size, size * 0.9, size * 1.15, 16)
    for _ in range(12):  # 倒木
        x, z = rng.uniform(-12, 4), rng.uniform(4, 17)
        a, length = rng.uniform(0, math.pi), rng.uniform(1.5, 3.2)
        x2, z2 = x + length * math.cos(a), z + length * math.sin(a)
        s.beam((x, float(height(x, z)) + 0.1, z), (x2, float(height(x2, z2)) + 0.12, z2), 0.17, "pole")


def build_cabin(s):
    s.group("草地小屋")
    x, z = CABIN
    y = float(height(x, z)) - 0.25
    s.box(x, y, z, 4.6, 3.6, 3.0, "white")
    s.gable(x, y + 3.0, z, 3.6, 4.6, 1.75, "dc_tile.png", ry=90, eave=0.4, ends=0.35)
    s.box(x - 0.3, y + 1.15, z - 1.82, 1.5, 0.12, 1.3, "timber")
    s.box(x - 0.3, y + 1.25, z - 1.88, 1.25, 0.12, 1.1, "室內_燈_dc_cabin.png")
    s.box(x - 2.32, y + 0.2, z + 0.2, 0.1, 1.05, 2.1, "timber")
    s.cylinder(x + 1.9, y + 0.95, z - 2.5, 0.55, 2.2, "tank", rz=90)
    for dx, dz in ((-1.5, -2.5), (-2.2, -2.3), (-1.9, -2.9)):
        s.cylinder(x + dx, y + 0.2, z + dz, 0.32, 0.85, "barrel")


def build_props(s):
    s.group("平交道、電線桿、工人、卡車與料堆")
    cz = -HS - math.sqrt(RT ** 2 - 3.5 ** 2)
    ry = math.degrees(math.atan2(3.5, 25.8))  # 平交道鋪板順著軌道
    for off, w in ((-1.35, 0.9), (-0.32, 0.5), (0.32, 0.5), (1.35, 0.9)):
        s.box(3.5, 0.30, cz + off, 4.6, w, 0.25, "dc_枕木.png", 2.4, 2.4, ry=-ry)
    for x, z in ((6.6, cz - 2.9), (0.4, cz + 3.6)):
        y = float(height(x, z))
        s.cylinder(x, y, z, 0.09, 3.6, "post")
        for rz in (45, -45):
            a = math.radians(rz)
            s.box(x + 0.95 * math.sin(a), y + 3.0 - 0.95 * math.cos(a), z - 0.13 + (0.02 if rz > 0 else 0), 0.26, 0.05, 1.9, "post", rz=rz)
    poles = [(30.3, -23.0), (5.4, -13.5)]
    tops = []
    for x, z in poles:
        y = float(height(x, z))
        s.cylinder(x, y - 0.3, z, 0.15, 8.8, "pole")
        s.box(x, y + 7.7, z, 0.18, 2.2, 0.18, "pole", ry=-20)
        tops.append((x, y + 7.95, z))
    s.cylinder(5.4, tops[1][1] - 1.9, -13.95, 0.3, 0.9, "tank")
    for off in (-0.85, 0.85):
        ends = [(x, y, z + off) for x, y, z in tops] + [(TIPPLE[0] - 4.5, 12.6, TIPPLE[1] - 9.1)]
        for a, b in zip(ends, ends[1:]):
            line = [tuple(a[i] + (b[i] - a[i]) * t - (4 * t * (1 - t) * 1.0 if i == 1 else 0) for i in range(3)) for t in np.linspace(0, 1, 9)]
            for p, q in zip(line, line[1:]):
                s.beam(p, q, 0.05, "wire")
    # 工人
    x, z = 14.3, -16.5
    y = float(height(x, z))
    s.box(x, y, z, 0.42, 0.3, 0.85, "blue")
    s.box(x, y + 0.85, z, 0.55, 0.32, 0.62, "post")
    s.sphere(x, y + 1.66, z, 0.18, "skin")
    s.cylinder(x, y + 1.74, z, 0.2, 0.12, "blue")
    # 卡車:車頭朝正面,車斗在門洞裡
    x, z, y = 11.0, -14.5, 0.28
    for dz in (-2.2, 2.4, 3.9):
        for dx in (-1.15, 0.85):
            s.cylinder(x + dx + 0.3, y + 0.55, z + dz, 0.55, 0.34, "black", rz=90)
    s.box(x, y + 0.6, z + 1.0, 1.1, 8.0, 0.35, "dark")
    s.add(f"flexroof {x} {y + 0.85:.2f} {z - 2.2:.2f} 0 0 0 1.5 2.3 1.25 2.1 1.15 沿線/dc_orange.png")
    s.box(x, y + 0.75, z - 3.45, 1.9, 0.2, 0.32, "chrome")
    s.box(x, y + 1.0, z - 3.33, 1.0, 0.1, 0.85, "chrome")
    for dx in (-0.85, 0.85):
        s.add(f"flexroof {x + dx} {y + 0.95:.2f} {z - 2.3:.2f} 0 0 0 0.6 1.7 0.45 1.0 0.45 沿線/dc_orange.png")
        s.sphere(x + dx, y + 1.45, z - 3.1, 0.17, "post")
    s.box(x, y + 0.85, z - 0.35, 2.1, 1.5, 1.35, "orange")
    s.add(f"flexroof {x} {y + 2.2:.2f} {z - 0.35:.2f} 0 0 0 2.05 1.5 1.75 1.15 0.8 沿線/dc_orange.png")
    s.box(x, y + 2.3, z - 1.06, 1.5, 0.12, 0.5, "glass", rx=14)
    s.box(x, y + 1.0, z + 2.9, 2.5, 4.6, 1.2, "orange")
    s.box(x, y + 2.2, z + 2.9, 2.56, 4.66, 1.15, "green")
    s.box(x, y + 3.35, z + 2.9, 2.2, 4.3, 0.1, "coal")
    # 左側軌道旁的木料堆
    for i in range(9):
        s.box(29.4 + (i % 3) * 0.42, 0.3 + i // 3 * 0.3, -13.0, 0.36, 5.2, 0.26, "timber", ry=(i * 7 % 5) - 2)
    for dx, dz in ((16.6, -14.2), (17.3, -14.5), (16.9, -15.0)):
        s.cylinder(dx, 0.2, dz, 0.33, 0.9, "barrel")


def build_trees(s):
    s.group("樹木與灌叢")
    names = {1: "dc_spruce1", 2: "dc_spruce2", 3: "dc_spruce3", 4: "dc_spruce4", 5: "dc_bush1", 6: "dc_bush2"}
    for x, z, size, kind in trees():
        y = float(height(x, z))
        s.add(f"tree {x:.2f} {y - 0.02 * size - 0.1:.2f} {z:.2f} {size * (1 if kind < 5 else 1.55):.2f} 沿線/{names[kind]}.png")


def build_tufts(s):
    s.group("草叢:集中在軌道兩側看得清楚的地方")
    rng, left = np.random.default_rng(33), 620
    while left:
        x, z = rng.uniform(-32, 32), rng.uniform(-47, 20)
        r, h = float(ring_radius(x, z)), float(height(x, z))
        off = abs(r - RT)
        if r > RB - 0.7 or off < 2.3 or rng.random() > math.exp(-(off - 2.3) / 5) or not 0 < h < 6 or polyline(x, z, ROAD)[0] < 2:
            continue
        if (6 < x < 30 and -11 < z < 6) or math.hypot(x - CABIN[0], z - CABIN[1]) < 3 or (z > HS and phi_of(x, z) > PHI_E - 4):
            continue
        left -= 1
        s.add(f"tree {x:.2f} {h - 0.04:.2f} {z:.2f} {rng.uniform(0.45, 1.05):.2f} 沿線/dc_tuft{1 + int(rng.random() < 0.3)}.png")


def build_tipple():
    """選煤廠子場景:原點在建物中心的地面,正面朝 -z;軌道從 x=+7.5 穿過,卡車洞在 x=-7.5"""
    s = Scene(4)
    s.group("中央量體:懸出的上半部、退縮的煤倉牆")
    s.wall(0, 0, -0.4, 10.0, 15.0, 9.6)
    s.wall(0, 9.5, -1.0, 10.5, 16.2, 5.0)
    s.gable(0, 14.5, -1.0, 10.5, 16.2, 4.9)
    s.box(0, 9.3, -1.0, 10.8, 16.5, 0.3, "trim")
    s.group("左右橫翼(屋脊東西向)")
    for side in (-1, 1):
        s.wall(side * 8.1, 8.8, 1.2, 6.0, 9.6, 5.1)
        s.box(side * 8.1, 8.6, 1.2, 6.2, 9.9, 0.28, "trim")
        s.wall(side * 10.75, 0, 1.2, 0.4, 9.2, 8.7)          # 外牆
        s.wall(side * 7.9, 5.9, 1.2, 5.6, 9.2, 2.8)          # 門洞上方
        s.box(side * 7.9, 5.75, 1.2, 5.6, 9.2, 0.15, "dark")
    s.gable(0, 13.9, 1.2, 9.6, 22.2, 4.5, ry=90)
    s.box(-7.9, 0, 3.0, 5.4, 5.6, 5.8, "black")               # 卡車洞深處
    s.wall(5.1, 0, 1.2, 0.3, 9.2, 5.9)
    s.group("側棚:直板牆、斜屋面")
    for side in (-1, 1):
        for i in range(12):
            x = 5.25 + i * 0.46
            top = 9.0 - (x - 5.0) * 0.72
            low = 0 if x < 5.5 or x > 10.0 else 5.3 - 0.9 * max(0, abs(x - 7.75) - 1.3)
            s.box(side * x, low, -8.0, 0.44, 0.22, top - low, "dc_siding.png", 0.3 * 8, 2.4)
        s.wall(side * 10.55, 0, -5.7, 0.3, 4.6, 4.9)
        length, angle = 7.4, math.degrees(math.atan(0.72))
        cx = 5.0 + length / 2 * math.cos(math.radians(angle))
        s.box(side * cx, 9.05 - (cx - 5.0) * 0.72, -6.3, length, 4.9, 0.16, "dc_shedroof.png", 2.4, 5, rz=-side * angle, u=0)
        s.beam((side * 5.0, 9.0, -8.75), (side * 11.0, 4.68, -8.75), 0.26, "trim")
        s.box(side * 7.3, 5.5, -5.6, 4.2, 4.4, 0.1, "dark")
        for a, b in (((5.45, 4.35), (6.5, 5.3)), ((6.4, 5.3), (9.1, 5.3)), ((9.0, 5.3), (10.05, 4.35))):  # 門洞邊框
            s.beam((side * a[0], a[1], -8.15), (side * b[0], b[1], -8.15), 0.3, "trim")
    s.group("屋頂氣窗塔")
    s.wall(0, 16.2, -0.6, 4.8, 12.4, 4.6)
    s.gable(0, 20.8, -0.6, 4.8, 12.4, 2.3, eave=0.45)
    for side in (-1, 1):
        for i in range(6):
            s.window(side * 2.42, 18.95, -5.5 + i * 1.95, "+x" if side > 0 else "-x", i == 0 and side < 0, 0.95, 1.45)
    s.group("屋脊木蓋")
    s.box(0, 22.98, -0.6, 0.5, 13.4, 0.24, "ridge")
    s.box(0, 19.2, -7.9, 0.45, 3.4, 0.24, "ridge")
    for side in (-1, 1):
        s.box(side * 7.1, 18.25, 1.2, 9.2, 0.5, 0.24, "ridge")
        for i in range(4):
            s.box(side * (4.4 + i * 2.2), 18.1, 1.2, 0.2, 0.9, 0.3, "timber")
    s.group("正面:招牌與窗")
    z = -9.12
    s.box(0, 13.05, z, 8.6, 0.16, 1.05, "dc_sign.png")
    for i in range(4):
        s.window(3.45 - i * 2.3, 10.45, z, "-z", i >= 2, 1.25, 1.95)
    s.window(1.0, 15.0, z, "-z", False, 1.05, 1.6)
    s.window(-1.2, 15.0, z, "-z", True, 1.05, 1.6)
    s.window(4.1, 7.6, -7.92, "-z", True, 0.95, 1.4)
    s.window(-4.1, 7.6, -7.92, "-z", False, 0.95, 1.4)
    s.group("側面窗")
    for i in range(2):
        s.window(-5.27, 10.9, -7.4 + i * 1.9, "-x", False)
        s.window(5.27, 10.9, -7.4 + i * 1.9, "+x", False)
        for y, lit in ((14.5, False), (10.4, i == 1)):
            s.window(-11.12, y, 0.1 + i * 2.2, "-x", lit)
        s.window(-10.97, 5.0, 0.1 + i * 2.2, "-x", False)
        s.window(11.12, 14.5, 0.1 + i * 2.2, "+x", False)
    s.group("煤倉木肋與三角桁架")
    z = -7.98
    for i in range(9):
        x = -3.0 + i * 0.75
        s.box(x, 2.6, z, 0.26, 0.34, 6.7, "trim")
    for x in (-4.85, 4.85):
        s.box(x, 0, z, 0.34, 0.4, 9.4, "trim")
    z = -8.35
    for side in (-1, 1):
        s.beam((side * 4.75, 2.5, z), (0, 7.3, z), 0.38, "white")
        s.beam((side * 2.5, 2.7, z), (0, 4.9, z), 0.30, "white")
        s.beam((side * 1.9, 2.7, z), (side * 2.55, 4.7, z), 0.26, "white")
        s.beam((side * 5.0, 9.2, -8.1), (side * 5.0, 7.9, -9.0), 0.24, "trim")
    s.box(0, 2.7, z, 0.34, 0.34, 4.6, "white")
    s.box(0, 2.35, z, 10.0, 0.4, 0.36, "white")
    s.group("正面小辦公室")
    s.wall(-2.4, 0, -9.4, 4.4, 2.8, 2.5)
    s.box(-2.4, 2.72, -9.75, 5.0, 3.9, 0.14, "dc_shedroof.png", 2.4, 5, rx=-17, u=0)
    for i in range(2):
        s.box(-1.6 - i * 1.55, 0.95, -10.84, 1.0, 0.1, 1.2, "室內_燈_dc_window.png")
    s.box(-0.55, 0.05, -10.84, 0.8, 0.1, 1.95, "timber")
    s.group("西側平台")
    s.box(12.15, 8.6, -1.2, 2.3, 3.2, 0.22, "timber")
    for dx, dz in ((1.1, -1.5), (1.1, 0), (1.1, 1.5), (-1.0, -1.5), (-1.0, 1.5)):
        s.box(12.15 + dx, 8.8, -1.2 + dz, 0.12, 0.12, 1.2, "timber")
    for y in (9.35, 9.9):
        s.box(13.25, y, -1.2, 0.1, 3.1, 0.1, "timber")
        for dz in (-1.5, 1.5):
            s.box(12.15, y, -1.2 + dz, 2.2, 0.1, 0.1, "timber")
    for dz in (-1.3, 1.3):
        s.beam((11.0, 6.9, -1.2 + dz), (13.1, 8.6, -1.2 + dz), 0.18, "timber")
    s.group("門洞內的燈與煤槽")
    for z in (-6.5, -1.5, 3.5):
        s.box(7.5, 5.45, z, 0.5, 0.5, 0.12, "室內_燈_dc_lamp.png")
        s.box(-7.5, 5.45, z - 1, 0.5, 0.5, 0.12, "室內_燈_dc_lamp.png")
    head = ['#EDITOR_SCENE_SETTINGS_JSON: {"minimap": {"center_x": 0.0, "center_z": 0.0, "range": 45.0}, "preview_camera": {"position": [-14.0, 16.0, -34.0], "yaw": 22.0, "pitch": -10.0}}',
            "# Duchess Mining Co. 選煤廠(Claude 版);由 tools/scene_gen/duchess_claude.py 產生,可單獨開啟"]
    write("duchess_claude_tipple.txt", head + s.text())


def write(name, lines):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"已寫入 {name}({len(lines)} 行)")


def make_terrain():
    cell = 0.5
    axis = np.arange(0, SIZE + 1e-6, cell) - SIZE / 2
    x, z = np.meshgrid(axis, axis)
    h = height(x, z)
    hide = ring_radius(x, z) > RB + 0.35
    for phi in (PHI_E, PHI_W):  # 洞口平面:地形由低跳到高的那一格挖空,由洞門補上
        a = math.radians(phi)
        along = x * math.sin(a) + (z - HS) * math.cos(a)
        radial = -x * math.cos(a) + (z - HS) * math.sin(a)
        hide |= (np.abs(along) < 0.45) & (np.abs(radial - RT) < 3.3)
    rows = [" ".join("-" if gone else f"{v:.2f}" for v, gone in zip(row, off)) for row, off in zip(h, hide)]
    write("duchess_claude_terrain.txt", ["# Duchess Mining Co.(Claude 版)地表高度格", f"{cell}"] + rows)


def make_scene():
    s = Scene()
    build_base(s); build_track_bed(s); build_bridge(s); build_tunnel(s)
    build_rocks(s); build_cabin(s); build_props(s); build_trees(s); build_tufts(s)
    head = ['#EDITOR_SCENE_SETTINGS_JSON: {"minimap": {"center_x": 0.0, "center_z": 0.0, "range": 110.0}, "preview_camera": {"position": [0.0, 52.0, -104.0], "yaw": 0.0, "pitch": -24.0}}',
            "# Duchess Mining Co. 微縮礦場(Claude 版);由 tools/scene_gen/duchess_claude.py 產生,要修改請改程式",
            f"map map_duchess_claude.png 0 0 0.1", "skydome 沿線/dc_sky.png 215 50",
            "vehicle 11.0 2.9 1.0 0.85 2.0 5.5 2.4 0.75", "vehiclesound roll 行駛_滾動.wav 0.85", "vehiclesound motor 行駛_馬達.wav 0.55 150",
            "vehiclesound brake 行駛_煞車.wav 0.8", "vvvfnotes 4.0 -7 -5 -3 -1", "vvvfmodes off",
            f"terrain duchess_claude_terrain.txt {-SIZE / 2} 0 {-SIZE / 2} 沿線/dc_ground.jpg {SIZE:.0f}",
            f"import duchess_claude_tipple.txt {TIPPLE[0]} 0.2 {TIPPLE[1]} 0"]
    tail = ["", "# --- 聲音 ---", "sound 鳥鳴.wav 0 18 18 70 0.45 loop", "sound 河水.wav -25 -2 0 28 0.6 loop", "sound 隧道.wav 0 3 41 30 0.7 loop",
            "", "# --- 閉合環線:正面往東,過橋、進隧道、穿過選煤廠回到正面 ---", f"start 0 {Y0} {-(HS + RT)} 180"]
    tail += [f"curve {RT} -45"] * 2 + [f"straight {2 * HS}"] + [f"curve {RT} -45"] * 4 + [f"straight {2 * HS}"] + [f"curve {RT} -45"] * 2
    write("scene_duchess_claude.txt", head + s.text() + tail)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    only = sys.argv[1:]
    if "scene" not in only:
        make_textures(only)
    make_terrain(); build_tipple(); make_scene()


if __name__ == "__main__":
    main()
