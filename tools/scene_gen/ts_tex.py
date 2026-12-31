"""1904 年淡水街屋與農家的貼圖(由 ts.py 呼叫):磚牆、灰泥牆、木門窗、瓦頂與屋脊。全部自行繪製,造型是示意。

牆是 building 的展開圖,中間一排四格依序是左山牆、背面(+Z)、右山牆、臨街面(-Z)。
瓦頂是 gableroof 的貼圖:左四分之三是兩個斜面(u 由屋簷到屋脊再到屋簷),右四分之一上下兩半是兩面山牆。
"""
import numpy as np
from PIL import Image, ImageDraw

W, H, TOP = 512, 340, 342                         # 一格的寬、高,中間一排的上緣
VARIANTS = 2
WALLS = {"磚_平房": (1, 6.0, 3.4), "灰泥_平房": (1, 6.0, 3.4), "磚_樓房": (2, 6.0, 5.8), "灰泥_樓房": (2, 6.0, 5.8)}      # 樓層、臨街寬、牆高(公尺)
MANOR = "沿線/洋樓1904.png"                       # 近河處的白牆洋樓,四面開窗
SHED = "沿線/棚頂1904.png"                        # 河岸長棚的淺色屋頂
HIP = "沿線/洋樓瓦頂1904.png"
ROCK = "沿線/亂石1904.png"
SIDE = 11.0                                       # 山牆側的深度(公尺)


def wall_names(kind):
    return ["沿線/街屋1904_%s_%d.png" % (kind, k + 1) for k in range(VARIANTS)]


def roof_name(plaster, k):
    return "沿線/街屋1904_瓦頂_%s_%d.png" % ("灰泥" if plaster else "磚", k + 1)


FARM_WALLS = ["沿線/農家1904_%d.png" % (k + 1) for k in range(VARIANTS)]
RIDGE = "沿線/街屋1904_屋脊.png"
EARTH = "沿線/泥地_1904.png"                      # 街區的地面,四邊可以相接


def cloud(rng, w, h, cells):
    """0 到 1 的平滑雜訊"""
    small = rng.integers(0, 256, (max(2, round(h / w * cells) + 1), cells + 1), dtype="uint8")
    return np.asarray(Image.fromarray(small).resize((w, h), Image.BICUBIC), float) / 255


def bricks(rng, w, h, brick_w, row_h, tone=(146, 78, 56)):
    y, x = np.mgrid[0:h, 0:w]
    row = (y / row_h).astype(int)
    shifted = x + (row % 2) * brick_w / 2
    column = (shifted / brick_w).astype(int)
    shade = rng.normal(0, 13, (row.max() + 1, column.max() + 1))
    burnt = rng.random(shade.shape) < 0.07        # 少數燒得較黑的磚
    image = np.array(tone, float) + shade[row, column][..., None] * (1, 0.8, 0.7)
    image[burnt[row, column]] *= (0.66, 0.68, 0.74)
    joint = (y % row_h < 1.2) | (shifted % brick_w < 1.5)
    image[joint] = np.array((142, 124, 104)) + rng.normal(0, 7, (joint.sum(), 1))
    return image


def plaster(rng, w, h, under):
    base = np.array((208, 200, 180), float) + (cloud(rng, w, h, 7)[..., None] - 0.5) * 34 + (cloud(rng, w, h, 40)[..., None] - 0.5) * 14
    height = np.linspace(0, 1, h)[:, None]
    peel = cloud(rng, w, h, 9) * 0.75 + cloud(rng, w, h, 28) * 0.25 + 0.16 * height ** 3      # 剝落處露出磚,牆腳較多
    base = np.where((peel > 0.865)[..., None], base * 0.72, base)                              # 剝落邊緣的陰影
    return np.where((peel > 0.89)[..., None], under, base)


def stones(rng, w, h, size):
    image = Image.new("RGB", (w, h), (92, 88, 80))
    draw = ImageDraw.Draw(image)
    rows = max(1, round(h / size))
    for r in range(rows):
        x = -int(rng.integers(0, size))
        while x < w:
            wide, k = int(size * rng.uniform(1.0, 2.0)), int(rng.integers(-18, 19))
            draw.rounded_rectangle((x + 1, r * h // rows + 1, x + wide - 2, (r + 1) * h // rows - 2), 4, fill=(140 + k, 135 + k, 123 + k))
            x += wide
    return np.asarray(image, float) + rng.normal(0, 5, (h, w, 1))


def planks(draw, rng, box, count, tone=(96, 68, 46)):
    x0, y0, x1, y1 = box
    for k in range(count):
        a, b = x0 + (x1 - x0) * k / count, x0 + (x1 - x0) * (k + 1) / count
        t = int(rng.integers(-11, 12))
        draw.rectangle((a, y0, b, y1), fill=tuple(c + t for c in tone))
        draw.line((a, y0, a, y1), fill=(44, 32, 24), width=2)


def opening(draw, rng, box, kind):
    """門窗:外框、上緣陰影、門扇或窗櫺;box 是開口"""
    x0, y0, x1, y1 = box
    frame, dark = (74, 50, 34), (34, 28, 26)
    draw.rectangle((x0 - 7, y0 - 11, x1 + 7, y0 - 1), fill=(166, 156, 138))                    # 石楣
    draw.rectangle((x0 - 4, y0, x1 + 4, y1 + 3), fill=frame)
    if kind == "window":
        draw.rectangle(box, fill=dark)
        for x in np.arange(x0 + 5, x1 - 1, 9):
            draw.rectangle((x, y0, x + 3, y1), fill=(118, 86, 58))
        draw.rectangle((x0, (y0 + y1) / 2 - 2, x1, (y0 + y1) / 2 + 2), fill=(104, 74, 50))
        draw.rectangle((x0 - 9, y1 + 3, x1 + 9, y1 + 10), fill=(160, 150, 132))                # 窗台
    elif kind == "shutter":                                                                    # 百葉窗扇
        planks(draw, rng, box, 2, (92, 84, 62))
        for y in np.arange(y0 + 4, y1, 6):
            draw.line((x0 + 4, y, x1 - 4, y), fill=(58, 52, 38), width=2)
        draw.rectangle((x0 - 9, y1 + 3, x1 + 9, y1 + 10), fill=(160, 150, 132))
    elif kind == "shop":                                                                       # 店面的活動門板,中間開著
        planks(draw, rng, box, 9)
        a, b = x0 + (x1 - x0) * 3 / 9, x0 + (x1 - x0) * 5 / 9
        draw.rectangle((a, y0, b, y1), fill=dark)
        draw.rectangle((x0, y0 + (y1 - y0) * 0.16, x1, y0 + (y1 - y0) * 0.16 + 6), fill=frame)
    else:
        planks(draw, rng, box, 6, (104, 58, 40))
        m = (x0 + x1) / 2
        draw.rectangle((m - 2, y0, m + 2, y1), fill=dark)
        for s in (-1, 1):
            draw.ellipse((m + s * 11 - 4, y0 + (y1 - y0) * 0.55 - 4, m + s * 11 + 4, y0 + (y1 - y0) * 0.55 + 4), outline=(176, 150, 84), width=2)
        # 門聯
        for x in (x0 - 22, x1 + 9):
            draw.rectangle((x, y0 + 16, x + 13, y0 + (y1 - y0) * 0.72), fill=(150, 52, 42))
    draw.rectangle((x0, y0, x1, y0 + 9), fill=(26, 21, 20))                                    # 開口上緣的陰影


def face(rng, kind, floors, wide, high, layout):
    """一面牆;layout 是各層由左到右的 (中心比例, 寬公尺, 種類)"""
    ppx, ppy = W / wide, H / high
    row = max(5.0, 0.075 * ppy)
    under = bricks(rng, W, H, max(9.0, 0.25 * ppx), row)
    if kind == "磚":
        image = under
    elif kind == "土角":
        image = np.array((176, 146, 104), float) + (cloud(rng, W, H, 9)[..., None] - 0.5) * 40 + (cloud(rng, W, H, 60)[..., None] - 0.5) * 26
    else:
        image = plaster(rng, W, H, under)
    story = H / floors
    picture = Image.fromarray(np.clip(image, 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(picture)
    for floor, items in enumerate(layout):
        base = H - floor * story
        if floor:
            draw.rectangle((0, base - 5, W, base + 5), fill=(150, 134, 112))                   # 樓板線腳
            draw.line((0, base + 7, W, base + 7), fill=(84, 60, 48), width=3)
        for centre, size, what in items:
            x, half = centre * W, size * ppx / 2
            tall = what in ("door", "shop")
            top = base - min(2.35, high / floors * 0.78) * ppy
            low = base - (0.12 * ppy if tall else 1.0 * ppy)
            opening(draw, rng, (x - half, top, x + half, low), what)
    image = np.array(picture, float)
    foot = int(0.42 * ppy)                                                                     # 石砌牆腳
    keep = np.zeros((foot, W), bool)
    for centre, size, what in layout[0] if layout else ():
        if what in ("door", "shop"):
            keep[:, max(0, int((centre * wide - size / 2) * ppx) - 4):int((centre * wide + size / 2) * ppx) + 4] = True
    image[H - foot:] = np.where(keep[..., None], image[H - foot:], stones(rng, W, foot, max(14, 0.24 * ppy)))
    y = np.linspace(0, 1, H)[:, None]
    light = 1 - 0.42 * np.exp(-y * high / 0.22) - 0.20 * np.exp(-(1 - y) * high / 0.35)         # 簷下陰影、牆腳潮濕
    streak = np.repeat(cloud(rng, W, 4, 60)[1:2], H, 0)
    light = light * (1 - 0.16 * np.clip(streak - 0.55, 0, 1) * 2.2 * (1 - y)) * (0.93 + 0.14 * cloud(rng, W, H, 6))        # 雨痕與大塊深淺
    return image * light[..., None]


def wall(path, kind, floors, wide, high, front, back, rng, side=()):
    image = np.zeros((1024, W * 4, 3)) + (130, 110, 92)
    for cell, (size, layout) in enumerate(((SIDE, side), (wide, back), (SIDE, side), (wide, front))):
        image[TOP:TOP + H, cell * W:(cell + 1) * W] = face(rng, kind, floors, size, high, layout)
    image[TOP + H:TOP + H + 2] = image[TOP + H - 1]
    image[TOP - 2:TOP] = image[TOP]
    save(image, path)


def save(image, path):
    Image.fromarray(np.clip(image, 0, 255).astype("uint8")).quantize(200, dither=Image.Dither.NONE).save("textures/" + path)


def roof(path, plastered, rng):
    size, slope = 1024, 384
    groove = 1024 / 30.0                           # 沿屋脊 30 壟,6 公尺寬的房子約 20 公分一壟
    y, x = np.mgrid[0:size, 0:slope]
    phase = (y / groove) % 1
    row = (y / groove).astype(int)
    course = ((x + rng.integers(0, 14, 40)[row]) / 15.0).astype(int)
    tone = rng.normal(0, 11, (40, 40))[row, course]
    shape = 0.52 + 0.55 * np.sin(np.pi * phase) ** 0.7                                          # 圓凸的瓦壟與凹溝
    lap = ((x + rng.integers(0, 3)) % 15.0 < 2)
    parts = []
    for flip in (False, True):
        image = (np.array((138, 84, 66), float) + tone[..., None] * (1, .8, .7)) * shape[..., None]
        image[lap] *= 0.80
        dirt = cloud(rng, slope, size, 6) * 0.6 + cloud(rng, slope, size, 24) * 0.4
        image = image * (1 - 0.42 * np.clip(dirt - 0.5, 0, 1) * 2)[..., None]
        moss = np.clip(cloud(rng, slope, size, 14) - 0.70, 0, 1)[..., None] * 2.2
        image = image * (1 - moss) + np.array((92, 94, 66)) * moss
        lime = np.array((206, 197, 176)) * (0.78 + 0.34 * cloud(rng, slope, size, 30))[..., None]      # 山牆頂的白灰壓邊,連棟時也是各戶的分界
        band = (y < 40) | (y > size - 41)
        image[band] = lime[band]
        image[:, :6] *= 0.7                                                                     # 屋簷
        parts.append(image[:, ::-1] if flip else image)
    gables = []
    for _ in range(2):
        w, h = 256, 512
        under = bricks(rng, w, h, 256 / (SIDE / 0.25), 512 / (2.6 / 0.075))
        g = plaster(rng, w, h, under) if plastered else under
        edge = np.abs(np.linspace(-1, 1, w))[None, :] + np.linspace(1, 0, h)[:, None]            # 離山牆斜邊
        g = np.where((edge > 0.84)[..., None], np.array((214, 206, 186)) * (0.8 + 0.3 * cloud(rng, w, h, 12))[..., None], g)
        gables.append(g)
    save(np.hstack((parts[0], parts[1], np.vstack(gables))), path)


def earth(rng, size=512):
    """踩實的泥土地;雜訊在頻率域裡濾波,四邊自然相接"""
    f = np.hypot(np.fft.fftfreq(size)[:, None], np.fft.fftfreq(size)[None]) * size

    def noise(low, high):
        wave = np.fft.ifft2(np.fft.fft2(rng.normal(size=(size, size))) * ((f >= low) & (f < high))).real
        return wave / wave.std()
    image = np.array((140, 121, 94), float) + noise(1, 7)[..., None] * 7 + noise(7, 40)[..., None] * (6, 6, 5) + noise(40, 200)[..., None] * 7
    grit = noise(60, 120) > 2.3                    # 小石子
    image[grit] = (172, 164, 146)
    weed = np.clip(noise(3, 14) - 1.5, 0, 1)[..., None]
    save(image * (1 - 0.6 * weed) + np.array((96, 106, 62)) * 0.6 * weed, EARTH)


def build():
    rng = np.random.default_rng(1870)
    for name, (floors, wide, high) in WALLS.items():
        kind = name.split("_")[0]
        for k, path in enumerate(wall_names(name)):
            front = [[(0.5, 1.3, "door"), (0.17, 1.0, "window"), (0.83, 1.0, "window")], [(0.40, 3.6, "shop"), (0.86, 0.9, "door")]][k]
            back = [[(0.3, 0.9, "door"), (0.72, 0.9, "window")], [(0.68, 0.9, "door"), (0.28, 0.8, "shutter")]][k]
            upper = [[(0.2, 0.9, "shutter"), (0.5, 0.9, "shutter"), (0.8, 0.9, "shutter")], [(0.28, 1.2, "window"), (0.72, 1.2, "window")]][k]
            wall(path, kind, floors, wide, high, [front] + [upper] * (floors - 1), [back] + [upper[::2] if len(upper) > 2 else upper] * (floors - 1), rng)
    for k, path in enumerate(FARM_WALLS):
        side = "window" if k else "shutter"
        wall(path, ("土角", "灰泥")[k], 1, 14.0, 3.1, [[(0.5, 1.6, "door"), (0.12, 1.0, side), (0.3, 1.0, side), (0.7, 1.0, side), (0.88, 1.0, side)]],
             [[(0.25, 0.9, "window"), (0.75, 0.9, "window")]], rng)
    five = [(c, 1.0, "shutter") for c in (0.1, 0.3, 0.5, 0.7, 0.9)]
    wall(MANOR, "灰泥", 2, 12.0, 6.4, [[(0.5, 1.5, "door")] + five[:2] + five[3:], five], [five[::2], five[::2]], rng, [five[::2], five[::2]])
    save(np.array((186, 182, 168), float) * (0.7 + 0.4 * cloud(rng, 256, 256, 8))[..., None] * (0.86 + 0.14 * (np.arange(256) % 16 > 1))[:, None, None], SHED)
    for plastered in (False, True):
        for k in range(VARIANTS):
            roof(roof_name(plastered, k), plastered, rng)
    tiles = Image.open("textures/" + roof_name(False, 0)).convert("RGB").crop((8, 45, 376, 979)).rotate(-90, expand=True)      # 四坡頂用的瓦面,不含壓邊
    save(np.asarray(tiles.resize((512, 256)), float), HIP)
    rock = np.array((112, 104, 92), float) * (0.55 + 0.6 * cloud(rng, 128, 128, 5) + 0.3 * cloud(rng, 128, 128, 24))[..., None]
    save(rock + rng.normal(0, 7, (128, 128, 1)), ROCK)
    save(np.array((168, 156, 136), float) * (0.62 + 0.6 * cloud(rng, 256, 128, 12))[..., None] + rng.normal(0, 5, (128, 256, 1)), RIDGE)
    earth(rng)
    mat = np.array((150, 126, 82), float) * (0.72 + 0.28 * np.abs(np.sin(np.arange(128) * np.pi / 8)))[:, None, None] * np.ones((128, 128, 1))
    save(mat + rng.normal(0, 9, (128, 128, 1)), "沿線/竹篷1904.png")


if __name__ == "__main__":
    build()
