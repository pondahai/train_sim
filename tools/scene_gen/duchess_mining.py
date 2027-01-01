# -*- coding: utf-8 -*-
"""Duchess Mining Co. 橢圓形微縮鐵道場景產生器（對齊正面與東側面雙角度照片）。

幾何架構（跑道形／橢圓形微縮模型，南北較長、東西兩側為直線段）：
  - 南北兩端半圓軌道半徑 R_END = 30.0 m，圓心在 (0, -14) 與 (0, +14)
  - 東西兩側直線軌道長 L_STRAIGHT = 28.0 m（z in [-14, +14]）
  - 東側直線段（x = -30）：筆直的鐵鏽紅鋼板桁橋＋兩端淺灰混凝土橋台 → 直入東隧道口
  - 西側直線段（x = +30）：筆直穿過大型礦業選煤廠（Mine Tipple）左側裝料洞口
  - 橢圓木質底座外緣半徑 R_BASE = 39.0 m（南北總長 106 m、東西總寬 78 m）

輸出：
  - 主場景：scene_duchess_mining.txt
  - 地形檔：duchess_terrain.txt（單張 1536x1536 烘焙地表貼圖）
  - 貼圖：textures/沿線/duchess_*.png、textures/map_duchess_mining.png
"""
import math
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX_DIR = os.path.join(ROOT, "textures", "沿線")
TEX_PREFIX = "沿線/duchess_"
SCENE_PATH = os.path.join(ROOT, "scene_duchess_mining.txt")
TIPPLE_FILE = "duchess_tipple.txt"
TIPPLE_PATH = os.path.join(ROOT, TIPPLE_FILE)
TERRAIN_FILE = "duchess_terrain.txt"
TERRAIN_PATH = os.path.join(ROOT, TERRAIN_FILE)
MAP_FILE = "map_duchess_mining.png"
MAP_PATH = os.path.join(ROOT, "textures", MAP_FILE)

os.makedirs(TEX_DIR, exist_ok=True)
rng = np.random.default_rng(42)

# 橢圓（跑道形）幾何常數（單位：公尺）
R_END = 30.0         # 南北半圓軌道半徑
HALF_STR = 14.0      # 直線半長（東西直線段 z in [-14, +14]，全長 28m）
Y_TRACK = 0.35       # 軌面基底高
R_BASE = 39.0        # 底座半圓半徑（底座總寬 78m、總長 106m）
H_BASE = 7.2         # 木質底座高度（對齊照片修長俐落的深木框比例！）
R_RIM = 40.6         # 底部木飾環半徑

# 地形格覆蓋範圍（正方形 114x114 m，單張貼圖 size=114 剛好一張蓋滿）
TER_HALF = 57.0
TER_SIZE = 114.0

# 東側直線鋼板桁橋範圍 (x = -30, z in [BRIDGE_Z0, BRIDGE_Z1])
BRIDGE_Z0, BRIDGE_Z1 = -10.5, 7.5
# 東隧道口 (x = -30, z = +14.0) 與西隧道口 (x = +30, z = +14.0)，正好對齊直線與北半圓交界！
EAST_PORTAL_Z = 14.0
WEST_PORTAL_Z = 14.0
# 選煤廠中心 (西側直線 x = +30, z = +5.5，火車筆直穿過)
TIPPLE_Z = 5.5

# 泥土路中心線（由南側平交道蜿蜒進入礦廠右側卡車洞口）
ROAD_CTRL = [
    (5.8, -52.5),
    (5.4, -44.0),   # 南端平交道 (z = -44.0)
    (5.4, -34.0),
    (7.6, -24.0),
    (11.2, -14.0),
    (14.8, -5.5),
    (18.6, 0.5),
    (20.0, 4.5),    # 進礦廠右側卡車洞 (x ≈ +20)
]

# 多樹種雲杉與灌木配置：(x, z, height, variant 1..4)
TREE_SPECS = [
    # 左後方最高天際線松林（對齊高解析正面照左上最高群聚！）
    (16.0, 31.0, 29.0, 1), (11.5, 35.5, 33.5, 3), (7.5, 38.5, 31.5, 1),
    (19.5, 27.0, 25.5, 3), (13.0, 27.5, 27.0, 1), (3.5, 36.0, 30.5, 3),
    (22.5, 31.0, 23.5, 1), (25.0, 23.5, 21.5, 3), (17.5, 35.5, 26.0, 1),
    # 右後方 3~4 棵修長獨立感高松（與左群之間略留山谷缺口，完全對齊正面照天際線！）
    (-6.5, 34.5, 28.5, 1), (-11.0, 31.0, 26.0, 3), (-16.0, 34.0, 27.0, 1),
    (-21.5, 29.5, 25.0, 3), (-25.5, 25.5, 23.0, 1), (-14.5, 25.0, 21.5, 3),
    (-28.5, 22.0, 21.0, 1),
    # 中央草坡正中央的標誌性瘦長雲杉＋下方圓形闊葉小樹（高解析正面照正中央！）
    (3.5, 11.5, 19.5, 1),
    (-1.5, 3.0, 8.5, 4),
    (5.5, 20.5, 17.5, 3),
    (-11.5, 15.5, 15.5, 3),
    # 兩張照片中極為醒目的右側兩棵大雲杉（完全對齊構圖位置！）
    (-17.0, -3.5, 19.5, 2),    # 橋內側顯眼的藍綠雲杉
    (-37.8, -17.5, 19.8, 1),   # 最右前高大深綠雲杉（框住畫面右緣，距軌 7.9m 安全淨空）
    # 前景與路旁灌木叢（對齊高解析正面照：左下平交道旁大灌木、右下沿底座緣低灌木、選煤廠旁小灌木）
    (16.5, -40.0, 5.2, 4), (13.5, -43.5, 4.0, 4),
    (-9.5, -45.5, 4.2, 4), (-16.5, -42.5, 3.8, 4), (-23.0, -37.5, 3.6, 4),
    (12.5, -24.0, 3.4, 4), (-6.5, -19.0, 3.6, 4), (-15.5, 3.5, 4.2, 4),
    (-20.0, 10.0, 4.5, 4), (27.2, -0.8, 3.8, 4),
]


def stadium_radius(x, z):
    """計算點 (x, z) 到南北中心線段 (0, -HALF_STR)..(0, +HALF_STR) 的距離。"""
    zc = np.clip(z, -HALF_STR, HALF_STR)
    return np.hypot(x, z - zc)


def load_font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/georgiab.ttf" if bold else "C:/Windows/Fonts/georgia.ttf",
        "C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# 1. 橢圓形微縮地形高度場
# ---------------------------------------------------------------------------
def terrain_height_np(x, z, cut_portals=True):
    """向量化地形高度計算（跑道橢圓形圓盤，南北長 106m、東西寬 78m）。"""
    sr = stadium_radius(x, z)

    # 溫和草地微起伏
    h = 0.25 + 0.18 * np.sin(x * 0.075 + 0.4) * np.cos(z * 0.08)

    # 單一寬闊自然山體（合併原本分離的雙尖錐，呈現照片中一整座飽滿草坡＋山頂巨岩的自然山勢！）
    d_main = np.hypot((x - 1.0) / 23.0, (z - 27.0) / 18.5)
    peak_main = 34.5 * np.exp(-1.15 * d_main * d_main)

    # 山頂偏左上的主岩礁凸起（對齊照片選煤廠右後方突出的巨岩頂！）
    d_crag = np.hypot((x - 6.0) / 11.0, (z - 24.5) / 10.0)
    peak_crag = 9.0 * np.exp(-1.40 * d_crag * d_crag)

    # 北半圓隧道覆土脊（確保整段北半圓隧道深埋山內）
    d_tun = np.hypot((x + 1.0) / 29.0, (z - 40.0) / 13.5)
    tun_ridge = 21.0 * np.exp(-1.30 * d_tun * d_tun)

    # 中央南向寬闊草坡斜脊（由山頂往小白屋與東側橋梁自然滑落的飽滿綠坡）
    d_spine = np.hypot((x + 2.0) / 16.5, (z - 4.0) / 21.0)
    spine = 13.5 * np.exp(-1.25 * d_spine * d_spine)

    # 東隧道口左上方瀑布岩崖
    d_cliff = np.hypot((x + 22.5) / 9.5, (z - 18.5) / 9.5)
    east_cliff = 15.5 * np.exp(-1.45 * d_cliff * d_cliff)

    h = h + np.maximum(peak_main + peak_crag, tun_ridge) + 0.40 * spine + 0.48 * east_cliff

    # 山體自然岩石凹凸
    rock_amp = np.clip((h - 5.0) / 10.0, 0.0, 1.0)
    rough = (np.sin(x * 0.42) * np.cos(z * 0.38) + 0.55 * np.sin((x - z) * 0.65)) * 0.85
    h = h + rough * rock_amp

    # 礦廠建築基地整平（西側 x in [12, 34], z in [-3, 14]）
    d_tip = np.hypot((x - 23.0) / 11.5, (z - TIPPLE_Z) / 10.0)
    w_tip = np.clip((1.35 - d_tip) / 0.45, 0.0, 1.0)
    w_tip = w_tip * w_tip * (3.0 - 2.0 * w_tip)
    h = h * (1.0 - w_tip) + 0.25 * w_tip

    # 中央小屋平台 (x = +1.5, z = -22.5)
    d_cab = np.hypot((x - 1.5) / 5.5, (z + 22.5) / 5.0)
    w_cab = np.clip((1.20 - d_cab) / 0.50, 0.0, 1.0)
    w_cab = w_cab * w_cab * (3.0 - 2.0 * w_cab)
    h = h * (1.0 - w_cab) + 1.15 * w_cab

    # 軌道走廊處理：跑道形軌道在 sr == R_END (30.0m)
    # 隧道段：整個北半圓 (z >= HALF_STR = 14.0)
    in_tunnel = z >= (HALF_STR + 0.8)
    dr_track = np.abs(sr - R_END)
    open_band = (~in_tunnel) & (dr_track < 6.2)
    w_tr = np.clip((6.2 - dr_track) / 3.0, 0.0, 1.0)
    w_tr = w_tr * w_tr * (3.0 - 2.0 * w_tr)
    target_y = np.full_like(h, Y_TRACK - 0.10)

    # 東側直線鋼板桁橋下方挖出深溪谷（x < 0, z in [BRIDGE_Z0, BRIDGE_Z1]）
    in_bridge = (x < -15.0) & (z >= BRIDGE_Z0) & (z <= BRIDGE_Z1)
    t_br = np.where(in_bridge, np.sin(np.pi * np.clip((z - BRIDGE_Z0) / (BRIDGE_Z1 - BRIDGE_Z0), 0.0, 1.0)), 0.0)
    target_y = target_y - 3.6 * t_br
    h = np.where(open_band, h * (1.0 - w_tr) + target_y * w_tr, h)

    # 數學保證：整段北半圓隧道上方山體高度永遠高於隧道頂板（至少 y >= Y_TRACK + 8.5m），絕不穿模！
    tun_cover = np.clip((z - (HALF_STR + 0.5)) / 2.5, 0.0, 1.0) * np.clip((6.5 - dr_track) / 2.5, 0.0, 1.0)
    h = np.where(tun_cover > 0.0, np.maximum(h, Y_TRACK + 8.8 * tun_cover), h)

    # 底座外緣緩降收進橢圓木框內側（僅非隧道段緩降，隧道段維持覆土高於頂板）
    edge_mask = (sr > R_BASE - 3.8) & (~in_tunnel)
    edge_t = np.clip((sr - (R_BASE - 3.8)) / 3.6, 0.0, 1.0)
    h = np.where(edge_mask, h * (1.0 - edge_t) + (-0.35) * edge_t, h)

    mask_nan = sr > (R_BASE + 0.5)
    if cut_portals:
        # 精準挖除東西兩處隧道門洞口 (z in [12.6, 16.4])，防止坡面三角面橫切洞口
        mask_nan |= (np.abs(x + R_END) <= 2.7) & (z >= EAST_PORTAL_Z - 1.4) & (z <= EAST_PORTAL_Z + 2.4)
        mask_nan |= (np.abs(x - R_END) <= 2.7) & (z >= WEST_PORTAL_Z - 1.4) & (z <= WEST_PORTAL_Z + 2.4)

    return np.where(mask_nan, np.nan, h)


def terrain_height(x, z):
    val = float(terrain_height_np(np.array([x]), np.array([z]), cut_portals=True)[0])
    return None if math.isnan(val) else round(val, 3)


# ---------------------------------------------------------------------------
# 2. 高擬真貼圖生成（延用 raw_*.jpg 並重新烘焙橢圓地表）
# ---------------------------------------------------------------------------
PALETTE = {
    "dark_wood": (56, 36, 23),
    "mid_wood": (98, 66, 42),
    "light_wood": (140, 108, 76),
    "tipple_wall": (222, 220, 212),
    "tipple_trim": (168, 166, 160),
    "tipple_dark": (68, 66, 64),
    "red_roof": (158, 64, 52),
    "cabin_wall": (236, 232, 220),
    "truck_yellow": (222, 148, 34),
    "truck_orange": (198, 96, 26),
    "tire_black": (28, 28, 30),
    "coal": (26, 26, 28),
    "rock": (128, 104, 78),
    "tunnel_dark": (18, 16, 15),
    "brass": (208, 180, 112),
    "white": (240, 238, 232),
    "steel": (86, 90, 94),
    "water": (72, 92, 96),
    "girder_red": (132, 52, 42),
    "concrete": (176, 174, 168),
    "moss": (64, 82, 38),
    "shed_grey": (154, 144, 134),
    "miner_blue": (56, 92, 142),
}
PAL_KEYS = list(PALETTE.keys())


def pal_uv(name):
    i = PAL_KEYS.index(name)
    cols = 6
    rows = 4
    u = (i % cols + 0.5) / cols
    v = 1.0 - (i // cols + 0.5) / rows
    return f"{TEX_PREFIX}palette.png {u:.4f} {v:.4f} 0 2 0.001 0.001"


def fbm_2d(h, w, freqs=(2, 4, 8, 16), seed=0):
    lrng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    u = 2.0 * np.pi * xx / w
    v = 2.0 * np.pi * yy / h
    out = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for f in freqs:
        p1, p2, p3, p4 = lrng.uniform(0, 2 * np.pi, 4)
        out += amp * (
            np.sin(f * u + p1) * np.cos(f * v + p2)
            + 0.65 * np.sin(f * (u + v) + p3)
            + 0.55 * np.cos(f * (u - v) + p4)
        )
        total += amp * 2.2
        amp *= 0.58
    return np.clip(0.5 + 0.5 * out / total, 0.0, 1.0)


def dist_to_polyline(wx, wz, pts):
    best = np.full_like(wx, 1e9, dtype=np.float32)
    for (x0, z0), (x1, z1) in zip(pts[:-1], pts[1:]):
        dx, dz = x1 - x0, z1 - z0
        l2 = dx * dx + dz * dz + 1e-6
        t = np.clip(((wx - x0) * dx + (wz - z0) * dz) / l2, 0.0, 1.0)
        d = np.hypot(wx - (x0 + t * dx), wz - (z0 + t * dz))
        best = np.minimum(best, d)
    return best


def generate_baked_ground_texture():
    print("  烘焙橢圓形全地表貼圖 (1536x1536)...")
    S = 1536
    xs = np.linspace(-TER_HALF, TER_HALF, S, dtype=np.float32)
    zs = np.linspace(-TER_HALF, TER_HALF, S, dtype=np.float32)
    wx, wz = np.meshgrid(xs, zs)

    h = terrain_height_np(wx, wz, cut_portals=False)
    h_clean = np.nan_to_num(h, nan=0.0)
    step = TER_SIZE / (S - 1)
    gy, gx = np.gradient(h_clean, step)
    slope = np.hypot(gx, gy)

    n_macro = fbm_2d(S, S, freqs=(2, 4, 8, 16), seed=101)
    n_micro = fbm_2d(S, S, freqs=(12, 24, 48), seed=202)
    grain = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)

    # 1) 基礎明亮暖橄欖草坡
    r_c = 114.0 + 28.0 * (n_macro - 0.5) + 15.0 * (n_micro - 0.5) + 6.0 * grain
    g_c = 132.0 + 26.0 * (n_macro - 0.5) + 15.0 * (n_micro - 0.5) + 6.0 * grain
    b_c = 64.0 + 14.0 * (n_macro - 0.5) + 8.0 * (n_micro - 0.5) + 4.0 * grain

    sun_meadow = np.exp(-(((wx - 0.5) / 26.0) ** 2 + ((wz + 8.0) / 30.0) ** 2))
    r_c += 18.0 * sun_meadow * (0.65 + 0.5 * n_macro)
    g_c += 16.0 * sun_meadow * (0.65 + 0.5 * n_macro)

    # 2) 山頂南面與瀑布崖顯眼亮暖褐花崗岩壁（直接落在選煤廠右上方正對鏡頭的陡峭崖面，高角度清楚可見！）
    d_peak_rock = np.hypot((wx - 4.5) / 13.5, (wz - 19.5) / 12.0)
    d_wf_rock = np.hypot((wx + 21.5) / 7.5, (wz - 15.5) / 7.5)
    rock_w = np.clip(
        (h_clean - 18.5) * 0.12
        + np.clip(1.0 - d_peak_rock, 0.0, 1.0) * 1.45 * np.clip((h_clean - 10.0) / 5.0, 0.0, 1.0)
        + np.clip(1.0 - d_wf_rock, 0.0, 1.0) * 1.15
        + (n_macro - 0.5) * 0.25,
        0.0, 1.0
    )
    raw_rock_path = os.path.join(TEX_DIR, "raw_rock.jpg")
    if os.path.exists(raw_rock_path):
        rk_tile = np.array(Image.open(raw_rock_path).convert("RGB").resize((512, 512), Image.LANCZOS), dtype=np.float32)
        rk_full = np.tile(rk_tile, (S // 512, S // 512, 1))
        rock_r = np.clip(rk_full[..., 0] * 1.32 + 16.0, 0, 255)
        rock_g = np.clip(rk_full[..., 1] * 1.26 + 12.0, 0, 255)
        rock_b = np.clip(rk_full[..., 2] * 1.18 + 8.0, 0, 255)
    else:
        strata = np.sin(h_clean * 1.6 + 3.0 * n_macro)
        rock_r = 168.0 + 24.0 * strata + 16.0 * (n_micro - 0.5) + 8.0 * grain
        rock_g = 142.0 + 20.0 * strata + 13.0 * (n_micro - 0.5) + 7.0 * grain
        rock_b = 104.0 + 14.0 * strata + 10.0 * (n_micro - 0.5) + 5.0 * grain
    r_c = r_c * (1.0 - rock_w) + rock_r * rock_w
    g_c = g_c * (1.0 - rock_w) + rock_g * rock_w
    b_c = b_c * (1.0 - rock_w) + rock_b * rock_w

    # 隧道口左側微小山泉瀑布白沫
    d_wf = np.hypot((wx + 21.5) / 2.2, (wz - 15.5) / 4.2)
    wf = np.clip((1.0 - d_wf) * (0.65 + 0.5 * n_micro), 0.0, 0.85)
    r_c = r_c * (1.0 - wf) + 218.0 * wf
    g_c = g_c * (1.0 - wf) + 224.0 * wf
    b_c = b_c * (1.0 - wf) + 228.0 * wf

    # 3) 泥土路與輪胎車轍
    d_road = dist_to_polyline(wx, wz, ROAD_CTRL)
    road_w = np.clip((2.85 + 0.55 * (n_micro - 0.5) - d_road) / 1.1, 0.0, 1.0)
    rut = np.exp(-((d_road - 0.85) / 0.38) ** 2)
    rd_r = 154.0 - 22.0 * rut + 14.0 * (n_micro - 0.5) + 7.0 * grain
    rd_g = 138.0 - 20.0 * rut + 12.0 * (n_micro - 0.5) + 6.0 * grain
    rd_b = 110.0 - 16.0 * rut + 10.0 * (n_micro - 0.5) + 5.0 * grain
    r_c = r_c * (1.0 - road_w) + rd_r * road_w
    g_c = g_c * (1.0 - road_w) + rd_g * road_w
    b_c = b_c * (1.0 - road_w) + rd_b * road_w

    # 4) 橢圓軌道兩側碎石道碴過渡帶
    sr = stadium_radius(wx, wz)
    in_tunnel = (wz > EAST_PORTAL_Z + 1.0) & ((wx <= 0.0) | (wz > WEST_PORTAL_Z + 1.0))
    d_tr = np.abs(sr - R_END)
    bal_w = np.where(~in_tunnel, np.clip((2.6 - d_tr) / 1.2, 0.0, 0.82), 0.0)
    r_c = r_c * (1.0 - bal_w) + (112.0 + 10.0 * grain) * bal_w
    g_c = g_c * (1.0 - bal_w) + (106.0 + 10.0 * grain) * bal_w
    b_c = b_c * (1.0 - bal_w) + (98.0 + 9.0 * grain) * bal_w

    # 5) 礦廠周邊煤灰地
    d_yard = np.hypot((wx - 22.0) / 11.5, (wz - TIPPLE_Z) / 10.0)
    yard_w = np.clip((1.0 - d_yard) * 0.62, 0.0, 0.62)
    r_c = r_c * (1.0 - yard_w) + 66.0 * yard_w
    g_c = g_c * (1.0 - yard_w) + 62.0 * yard_w
    b_c = b_c * (1.0 - yard_w) + 56.0 * yard_w

    # 6) 鋼板桁橋下方的卵石溪谷河床（淺灰棕卵石＋中央深溪水，對齊側面照！）
    in_br = (wx < -18.0) & (wz >= BRIDGE_Z0 - 2.0) & (wz <= BRIDGE_Z1 + 2.0) & (d_tr < 9.0)
    pebble = np.where(in_br, np.clip((9.0 - d_tr) / 4.5, 0.0, 0.90), 0.0)
    r_c = r_c * (1.0 - pebble) + (152.0 + 16.0 * grain) * pebble
    g_c = g_c * (1.0 - pebble) + (136.0 + 14.0 * grain) * pebble
    b_c = b_c * (1.0 - pebble) + (108.0 + 12.0 * grain) * pebble

    # 7) 接觸陰影 AO
    ao = np.ones((S, S), dtype=np.float32)
    ao *= 1.0 - 0.34 * np.exp(-(((wx - 23.0) / 10.0) ** 2 + ((wz - TIPPLE_Z) / 8.5) ** 2))
    ao *= 1.0 - 0.28 * np.exp(-(((wx - 1.5) / 3.8) ** 2 + ((wz + 22.5) / 3.2) ** 2))
    for tx, tz, th, _ in TREE_SPECS:
        rad_ao = th * 0.22
        ao *= 1.0 - 0.26 * np.exp(-(((wx - tx) / rad_ao) ** 2 + ((wz - tz) / rad_ao) ** 2))

    inv_n = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    ndotl = np.clip((-gx * 0.25 + 1.0 * 0.88 - gy * (-0.38)) * inv_n, 0.65, 1.18)
    shade = ao * (0.94 + 0.18 * ndotl)

    rgb = np.stack([r_c * shade, g_c * shade, b_c * shade], axis=-1)
    rgb = np.flipud(np.clip(rgb, 0, 255).astype(np.uint8))
    Image.fromarray(rgb).save(os.path.join(TEX_DIR, "duchess_ground_full.png"))


def generate_spruce_texture(filename, variant):
    lrng = np.random.default_rng(700 + variant * 31)
    if variant == 4:
        # 使用高擬真苔綠微縮灌木叢原圖去背（取代簡化圓點！）
        tw, th = 256, 256
        raw_bush_path = os.path.join(TEX_DIR, "raw_bush.jpg")
        if os.path.exists(raw_bush_path):
            src = Image.open(raw_bush_path).convert("RGB")
            arr = np.array(src, dtype=np.float32)
            r_ch, g_ch, b_ch = arr[..., 0], arr[..., 1], arr[..., 2]
            magenta_excess = np.minimum(r_ch, b_ch) - g_ch
            alpha = np.clip((90.0 - magenta_excess) / 55.0, 0.0, 1.0)
            spill = np.maximum(0.0, np.minimum(r_ch, b_ch) - g_ch)
            r_ch = np.clip((r_ch - spill * 0.95) * 0.92, 0, 255)
            g_ch = np.clip(g_ch * 0.94, 0, 255)
            b_ch = np.clip((b_ch - spill * 0.95) * 0.85, 0, 255)
            rgba = np.stack([r_ch, g_ch, b_ch, alpha * 255.0], axis=-1).astype(np.uint8)
            bush_im = Image.fromarray(rgba, mode="RGBA")
            bbox = bush_im.getbbox()
            if bbox:
                bush_im = bush_im.crop(bbox)
            bush_im = bush_im.resize((tw - 12, th - 20), Image.LANCZOS)
            canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            canvas.paste(bush_im, (6, 16), bush_im)
            canvas.save(os.path.join(TEX_DIR, filename))
            return
        im = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for _ in range(95):
            ang = lrng.uniform(0, 2 * math.pi)
            rad = lrng.uniform(0, 78)
            cx = int(128 + rad * math.cos(ang))
            cy = int(150 + rad * 0.65 * math.sin(ang))
            r_b = int(lrng.uniform(14, 30))
            g = int(lrng.uniform(62, 102))
            d.ellipse((cx - r_b, cy - r_b, cx + r_b, cy + r_b), fill=(int(g * 0.72), g, int(g * 0.46), 255))
        im.save(os.path.join(TEX_DIR, filename))
        return

    tw, th = 256, 512
    raw_spruce_path = os.path.join(TEX_DIR, "raw_spruce.jpg")
    if os.path.exists(raw_spruce_path):
        src = Image.open(raw_spruce_path).convert("RGB")
        if variant == 3:
            src = src.transpose(Image.FLIP_LEFT_RIGHT)
        arr = np.array(src, dtype=np.float32)
        r_ch, g_ch, b_ch = arr[..., 0], arr[..., 1], arr[..., 2]
        magenta_excess = np.minimum(r_ch, b_ch) - g_ch
        alpha = np.clip((90.0 - magenta_excess) / 55.0, 0.0, 1.0)
        spill = np.maximum(0.0, np.minimum(r_ch, b_ch) - g_ch)
        r_ch = np.clip(r_ch - spill * 0.95, 0, 255)
        b_ch = np.clip(b_ch - spill * 0.95, 0, 255)
        if variant == 1:
            r_ch *= 0.88; g_ch *= 0.90; b_ch *= 0.78
        elif variant == 2:
            r_ch *= 0.88; g_ch *= 1.08; b_ch *= 1.28
        else:
            r_ch *= 0.78; g_ch *= 0.82; b_ch *= 0.72
        rgba = np.stack([r_ch, g_ch, b_ch, alpha * 255.0], axis=-1).astype(np.uint8)
        tree_im = Image.fromarray(rgba, mode="RGBA")
        bbox = tree_im.getbbox()
        if bbox:
            tree_im = tree_im.crop(bbox)
        w_ratio = {1: 0.92, 2: 1.00, 3: 0.80}[variant]
        new_w = max(64, int(tw * w_ratio))
        tree_im = tree_im.resize((new_w, th - 6), Image.LANCZOS)
        canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        canvas.paste(tree_im, ((tw - new_w) // 2, 4), tree_im)
        canvas.save(os.path.join(TEX_DIR, filename))


def generate_textures():
    print("產生橢圓版 Duchess Mining Co. 貼圖...")

    # 色票 (6x4 = 24 格)
    im = Image.new("RGB", (384, 256), (128, 128, 128))
    d = ImageDraw.Draw(im)
    for i, col in enumerate(PALETTE.values()):
        cx, cy = (i % 6) * 64, (i // 6) * 64
        d.rectangle((cx, cy, cx + 63, cy + 63), fill=col)
    im.save(os.path.join(TEX_DIR, "duchess_palette.png"))

    # 烘焙橢圓全地表
    generate_baked_ground_texture()

    # 重新產生山牆屋頂圖集（白格四格小窗＋鏽紅波浪鐵皮）
    w, h = 512, 512
    atlas_im = Image.new("RGB", (w, h), (160, 68, 56))
    raw_roof_path = os.path.join(TEX_DIR, "raw_roof.jpg")
    if os.path.exists(raw_roof_path):
        rf = Image.open(raw_roof_path).convert("RGB").rotate(90, expand=True).resize((384, 512), Image.LANCZOS)
        atlas_im.paste(rf, (0, 0))
    siding_im = Image.open(os.path.join(TEX_DIR, "duchess_siding.png")).convert("RGB")
    gable_strip = siding_im.resize((128, 256), Image.LANCZOS)
    atlas_im.paste(gable_strip, (384, 0))
    atlas_im.paste(gable_strip, (384, 256))
    d_at = ImageDraw.Draw(atlas_im)
    for base_y in (0, 256):
        for gx in (436, 460):
            # 高解析照片裡山牆兩小窗是亮灰白窗格＋黑框
            d_at.rectangle((gx - 7, base_y + 158, gx + 7, base_y + 210), fill=(42, 44, 46))
            d_at.rectangle((gx - 5, base_y + 162, gx + 5, base_y + 206), fill=(198, 206, 204))
            d_at.line((gx, base_y + 162, gx, base_y + 206), fill=(42, 44, 46), width=2)
            d_at.line((gx - 5, base_y + 184, gx + 5, base_y + 184), fill=(42, 44, 46), width=2)
    atlas_im.save(os.path.join(TEX_DIR, "duchess_roof_atlas.png"))

    # 無窗版屋頂圖集（供頂部氣窗塔樓與小屋使用，山牆不出現多餘兩小窗！）
    atlas_plain = Image.new("RGB", (w, h), (160, 68, 56))
    if os.path.exists(raw_roof_path):
        atlas_plain.paste(rf, (0, 0))
    atlas_plain.paste(gable_strip, (384, 0))
    atlas_plain.paste(gable_strip, (384, 256))
    atlas_plain.save(os.path.join(TEX_DIR, "duchess_roof_plain.png"))

    # 重新產生高擬真選煤廠正面立面（黑底白字 "+ DUCHESS MINING Co. +" ＋ 均勻寬距四扇亮格工業窗 ＋ 底部深色腰線與兩小孔！）
    fac = siding_im.copy()
    d = ImageDraw.Draw(fac)
    d.rectangle((22, 24, 490, 92), fill=(46, 44, 42), outline=(146, 142, 136), width=4)
    f_sign = load_font(31, bold=True)
    st = "+ DUCHESS MINING Co. +"
    sb = d.textbbox((0, 0), st, font=f_sign)
    d.text((256 - (sb[0] + sb[2]) / 2, 42), st, font=f_sign, fill=(236, 232, 222))
    # 四扇較寬、均勻分布整面牆的 6 格工業窗（對齊原圖比例！）
    for wx in (36, 154, 272, 390):
        d.rectangle((wx - 7, 130, wx + 86, 294), fill=(38, 38, 38))
        d.rectangle((wx, 138, wx + 79, 286), fill=(192, 198, 194))
        d.line((wx + 40, 138, wx + 40, 286), fill=(38, 38, 38), width=5)
        for wy in (188, 238):
            d.line((wx, wy, wx + 79, wy), fill=(38, 38, 38), width=5)
        d.rectangle((wx - 10, 288, wx + 89, 302), fill=(116, 112, 106))
    # 二樓下緣深色腰帶＋兩小方孔（對齊高解析正面照窗下細節！）
    d.rectangle((0, 392, 511, 412), fill=(138, 134, 128))
    for vx in (74, 404):
        d.rectangle((vx, 422, vx + 36, 464), fill=(36, 36, 36))
    fac.save(os.path.join(TEX_DIR, "duchess_tipple_front.png"))

    # 重新產生高解析黃銅銘牌（對齊 1200px 照片字樣 "DUCHESS MINING Co." + "Built by J & M, 2018"）
    pq = Image.new("RGB", (1024, 256), (212, 190, 132))
    pa = np.array(pq, dtype=np.float32)
    pa *= (0.94 + 0.12 * fbm_2d(256, 1024, freqs=(2, 8), seed=41)[..., None])
    pq = Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8))
    dp = ImageDraw.Draw(pq)
    dp.rectangle((6, 6, 1017, 249), outline=(72, 56, 32), width=8)
    dp.rectangle((18, 18, 1005, 237), outline=(118, 96, 54), width=3)
    for cx in (66, 958):
        dp.line((cx - 28, 118, cx + 28, 118), fill=(36, 26, 16), width=8)
        dp.line((cx, 90, cx, 146), fill=(36, 26, 16), width=8)
        dp.ellipse((cx - 10, 108, cx + 10, 128), fill=(36, 26, 16))
    f_main = load_font(78, bold=True)
    f_sub = load_font(30, bold=False)
    t_main = "DUCHESS MINING Co."
    tb = dp.textbbox((0, 0), t_main, font=f_main)
    dp.text((512 - (tb[0] + tb[2]) / 2, 66), t_main, font=f_main, fill=(36, 24, 14))
    t_sub = "Built by J          & M          , 2018"
    sb = dp.textbbox((0, 0), t_sub, font=f_sub)
    dp.text((512 - (sb[0] + sb[2]) / 2, 182), t_sub, font=f_sub, fill=(48, 34, 20))
    pq.save(os.path.join(TEX_DIR, "duchess_plaque.png"))

    # 重新產生右側 Great Northern Railway 紅白山羊圓形徽章（對齊 1200px 照片！）
    bg = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    db = ImageDraw.Draw(bg)
    db.ellipse((6, 6, 250, 250), fill=(240, 236, 228, 255), outline=(44, 34, 28, 255), width=8)
    db.ellipse((18, 18, 238, 238), fill=(168, 36, 38, 255), outline=(242, 238, 230, 255), width=5)
    db.ellipse((62, 62, 194, 194), fill=(244, 240, 232, 255))
    # 簡化白色山羊剪影輪廓（站在紅底白圈中央）
    db.polygon([(98, 168), (112, 126), (132, 118), (156, 122), (166, 148), (154, 168)], fill=(168, 36, 38, 255))
    db.polygon([(148, 124), (168, 102), (174, 116), (158, 134)], fill=(168, 36, 38, 255))
    f_gn = load_font(22, bold=True)
    db.text((54, 28), "GREAT NORTHERN", font=f_gn, fill=(246, 242, 234, 255))
    db.text((78, 204), "RAILWAY", font=f_gn, fill=(246, 242, 234, 255))
    bg.save(os.path.join(TEX_DIR, "duchess_badge.png"))

    # 重新產生高擬真灌木貼圖 (variant 4) 與確保所有雲杉貼圖存在
    generate_spruce_texture("duchess_spruce_4.png", 4)
    for v in (1, 2, 3):
        if not os.path.exists(os.path.join(TEX_DIR, f"duchess_spruce_{v}.png")):
            generate_spruce_texture(f"duchess_spruce_{v}.png", v)


# ---------------------------------------------------------------------------
# 3. 地形格檔與小地圖底圖
# ---------------------------------------------------------------------------
def generate_terrain_and_map():
    print("產生橢圓地形高度格檔與小地圖...")
    cell = 1.5
    n = int(round(TER_SIZE / cell)) + 1  # 77x77
    xs = np.linspace(-TER_HALF, TER_HALF, n)
    zs = np.linspace(-TER_HALF, TER_HALF, n)
    wx, wz = np.meshgrid(xs, zs)
    heights = terrain_height_np(wx, wz, cut_portals=True)

    lines = ["# Duchess Mining Co. 橢圓微縮地形高度格檔", f"{cell}"]
    for rz in range(n):
        row = ["-" if math.isnan(heights[rz, cx]) else f"{heights[rz, cx]:.2f}" for cx in range(n)]
        lines.append(" ".join(row))
    with open(TERRAIN_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 小地圖 (512x512, scale=0.25 -> 128m x 128m)
    ms = 512
    im = Image.new("RGB", (ms, ms), (226, 222, 214))
    d = ImageDraw.Draw(im)
    cx0, cy0 = ms // 2, ms // 2
    scale = 0.25
    # 跑道形深木底座底圖
    rx_px = int((R_BASE + 2.0) / scale)
    hs_px = int(HALF_STR / scale)
    d.rounded_rectangle((cx0 - rx_px, cy0 - rx_px - hs_px, cx0 + rx_px, cy0 + rx_px + hs_px), radius=rx_px, fill=(62, 42, 28))

    gnd_px = int(TER_SIZE / scale)  # 456
    gnd_im = Image.open(os.path.join(TEX_DIR, "duchess_ground_full.png")).resize((gnd_px, gnd_px), Image.LANCZOS)
    gnd_im = gnd_im.transpose(Image.FLIP_LEFT_RIGHT)
    mask = Image.new("L", (gnd_px, gnd_px), 0)
    md = ImageDraw.Draw(mask)
    m_rx = int((R_BASE - 0.5) / scale)
    mc = gnd_px // 2
    md.rounded_rectangle((mc - m_rx, mc - m_rx - hs_px, mc + m_rx, mc + m_rx + hs_px), radius=m_rx, fill=255)
    im.paste(gnd_im, (cx0 - mc, cy0 - mc), mask)
    tr_rx = int(R_END / scale)
    d.rounded_rectangle((cx0 - tr_rx, cy0 - tr_rx - hs_px, cx0 + tr_rx, cy0 + tr_rx + hs_px), radius=tr_rx, outline=(120, 114, 106), width=3)
    im.save(MAP_PATH)


# ---------------------------------------------------------------------------
# 4. 場景指令生成
# ---------------------------------------------------------------------------
class SceneBuilder:
    def __init__(self):
        self.lines = []

    def add(self, line):
        self.lines.append(line)

    def box(self, x, y, z, w, d, h, tex, rx=0.0, ry=0.0, rz=0.0, uo=0.0, vo=0.0, tang=0.0, uvm=2, us=4.0, vs=3.0):
        if tex in PALETTE:
            self.add(f"building {x:.2f} {y:.2f} {z:.2f} {rx:.1f} {ry:.1f} {rz:.1f} {w:.2f} {d:.2f} {h:.2f} {pal_uv(tex)}")
        else:
            self.add(
                f"building {x:.2f} {y:.2f} {z:.2f} {rx:.1f} {ry:.1f} {rz:.1f} "
                f"{w:.2f} {d:.2f} {h:.2f} {tex} {uo:.2f} {vo:.2f} {tang:.1f} {uvm} {us:.2f} {vs:.2f}"
            )

    def cyl(self, x, y, z, r, h, tex, rx=0.0, ry=0.0, rz=0.0, uvm=1, us=1.0, vs=1.0):
        if tex in PALETTE:
            i = PAL_KEYS.index(tex)
            u = (i % 6 + 0.5) / 6.0
            v = 1.0 - (i // 6 + 0.5) / 4.0
            self.add(
                f"cylinder {x:.2f} {y:.2f} {z:.2f} {rx:.1f} {ry:.1f} {rz:.1f} "
                f"{r:.2f} {h:.2f} {TEX_PREFIX}palette.png {u:.4f} {v:.4f} 0 0 1000 1000"
            )
        else:
            self.add(
                f"cylinder {x:.2f} {y:.2f} {z:.2f} {rx:.1f} {ry:.1f} {rz:.1f} "
                f"{r:.2f} {h:.2f} {tex} 0 0 0 {uvm} {us:.2f} {vs:.2f}"
            )

    def gable(self, x, y, z, bw, bl, rh, ry=0.0, roff=0.0, ex=0.5, ez=0.5, tex=None):
        tex = tex or f"{TEX_PREFIX}roof_atlas.png"
        self.add(
            f"gableroof {x:.2f} {y:.2f} {z:.2f} 0 {ry:.1f} 0 "
            f"{bw:.2f} {bl:.2f} {rh:.2f} {roff:.2f} {ex:.2f} {ez:.2f} {tex}"
        )

    def flex(self, x, y, z, bw, bl, tw, tl, h, ry=0.0, ox=0.0, oz=0.0, tex=None):
        tex = tex or f"{TEX_PREFIX}rock.png"
        self.add(
            f"flexroof {x:.2f} {y:.2f} {z:.2f} 0 {ry:.1f} 0 "
            f"{bw:.2f} {bl:.2f} {tw:.2f} {tl:.2f} {h:.2f} {ox:.2f} {oz:.2f} {tex}"
        )

    def tree(self, x, y, z, h, variant=1):
        self.add(f"tree {x:.2f} {y:.2f} {z:.2f} {h:.2f} {TEX_PREFIX}spruce_{variant}.png")


def build_base_plinth(sb):
    """修長俐落的跑道橢圓深胡桃木底座（東側鋼橋下留凹口露出溪谷卵石床！）、連續黃銅飾條、銘牌與徽章。"""
    sb.add("# --- 跑道橢圓形深胡桃木底座（含東側溪谷凹口）、連續黃銅飾條與銘牌 ---")
    plinth = f"{TEX_PREFIX}plinth.png"
    for sz in (-HALF_STR, HALF_STR):
        sb.cyl(0.0, -H_BASE, sz, R_BASE, H_BASE, plinth, uvm=0, us=12.0, vs=H_BASE)
        sb.cyl(0.0, -H_BASE - 0.1, sz, R_BASE + 0.35, 1.05, "brass")
        sb.cyl(0.0, -H_BASE - 1.7, sz, R_RIM, 1.65, "dark_wood")

    # 中間矩形底座分層：下方全高至溪底 (-H_BASE..-3.2)，上方僅覆蓋西側與橋兩端（東側橋下留出溪谷凹口！）
    sb.box(0.0, -H_BASE, 0.0, R_BASE * 2.0, HALF_STR * 2.0, H_BASE - 3.0, plinth, us=32, vs=2)
    sb.box(5.0, -3.2, 0.0, R_BASE * 2.0 - 10.0, HALF_STR * 2.0, 3.2, plinth, us=28, vs=2)
    sb.box(-R_BASE + 5.0, -3.2, -12.2, 10.0, 3.6, 3.2, plinth, us=4, vs=2)
    sb.box(-R_BASE + 5.0, -3.2, 10.8, 10.0, 6.4, 3.2, plinth, us=4, vs=2)

    sb.box(0.0, -H_BASE - 0.1, 0.0, (R_BASE + 0.35) * 2.0, HALF_STR * 2.0, 1.05, "brass")
    sb.box(0.0, -H_BASE - 1.7, 0.0, R_RIM * 2.0, HALF_STR * 2.0, 1.65, "dark_wood")

    # 正面黃銅銘牌 "DUCHESS MINING Co."（垂直置中於修薄後的木底座！）
    z_front = -(HALF_STR + R_BASE)
    sb.box(0.0, -5.2, z_front - 0.25, 18.8, 0.45, 4.0, "dark_wood")
    sb.box(0.0, -5.0, z_front - 0.42, 18.0, 0.22, 3.6, f"{TEX_PREFIX}plaque.png", us=4, vs=3)
    bx = -12.8
    bz = -(HALF_STR + math.sqrt(R_BASE * R_BASE - bx * bx) + 0.32)
    sb.box(bx, -4.8, bz, 3.4, 0.22, 3.4, f"{TEX_PREFIX}badge.png", ry=-19.0, us=4, vs=3)


def generate_tipple_subscene():
    """將礦業選煤廠 (Mine Tipple) 輸出為獨立子場景 duchess_tipple.txt，可於編輯器單獨開啟精調，
    再由主場景一行 `import duchess_tipple.txt 30.0 0.0 5.5 0` 匯入。
    原點 (0, 0, 0) 在左側鐵道穿行洞口中心地面，正面朝 -Z。
    """
    sb = SceneBuilder()
    sb.add('#EDITOR_SCENE_SETTINGS_JSON: {"minimap": {"center_x": -5.0, "center_z": 0.0, "range": 45.0}, "preview_camera": {"position": [-16.0, 14.0, -28.0], "yaw": 18.0, "pitch": -8.0}}')
    sb.add("# Duchess Mining Co. 礦業選煤廠獨立子場景（原點在左軌洞口中心，可單獨於 scene_editor.py 開啟編輯）")
    sb.add(f"skydome {TEX_PREFIX}sky.jpg 215 36")
    sb.add("")
    build_mine_tipple(sb, ox=0.0, oz=0.0)
    with open(TIPPLE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(sb.lines) + "\n")
    print(f"已產生獨立子場景：{TIPPLE_PATH}（共 {len(sb.lines)} 行）")


def build_mine_tipple(sb, ox=R_END, oz=TIPPLE_Z):
    """嚴格對照 1200px 正面照與側面照重建的礦業選煤廠 (Mine Tipple)：
    1. 左翼（跨軌段）：外側為落地實心白木板牆（不再用細黑高腳柱！），正面下緣留暗色火車門洞，
       上方接後退半格的東西向紅鐵皮屋頂（含屋脊蓋條），最左側掛斜撐懸挑陽台。
    2. 中央突出主體：比左右兩翼更向前突出 1.4m！上方為白三角山牆(2小窗)＋黑底白字招牌＋4窗，
       下方為直條木肋煤倉＋大尺度白色倒 V／A 字木桁架＋暖黃雙窗磅秤室。
    3. 右側後退東翼：後退於中央主體右側的兩層白木板側翼＋東西向紅山牆，
       底層右側卡車洞口由中央主體右側向外斜出的灰褐波浪鐵皮斜棚（rz=-30°）完整覆蓋！
    4. 頂部高聳狹長氣窗塔樓：坐落於主屋脊正上方並明顯高出前山牆，右側 5 扇氣窗＋紅屋頂。
    """
    sb.add("# --- 礦業選煤廠 (Mine Tipple，精準還原雙照立體結構) ---")

    def lbox(lx, ly, lz, w, d, h, tex, rx=0.0, ry=0.0, rz=0.0, us=4.0, vs=3.0):
        sb.box(ox + lx, ly, oz + lz, w, d, h, tex, rx=rx, ry=ry, rz=rz, us=us, vs=vs)

    def lgable(lx, ly, lz, bw, bl, rh, ry=0.0, ex=0.5, ez=0.5, tex=None):
        sb.gable(ox + lx, ly, oz + lz, bw, bl, rh, ry=ry, ex=ex, ez=ez, tex=tex)

    siding = f"{TEX_PREFIX}siding.png"
    front_tex = f"{TEX_PREFIX}tipple_front.png"
    east_tex = f"{TEX_PREFIX}tipple_east.png"
    mon_tex = f"{TEX_PREFIX}monitor.png"
    plain_roof = f"{TEX_PREFIX}roof_plain.png"
    win_glow = "沿線/室內_duchess_window.png"

    # === 1. 左翼：橫跨鐵道，外側實心落地白木板牆（lx in [-2.6, +3.0]，絕不用細黑腳！） ===
    # 外側（西側 lx = +2.85）落地實牆（y=0..14.4，遠離軌道淨空 ±1.6m）
    lbox(2.85, 0.0, 0.4, 0.65, 10.6, 14.4, siding, us=8, vs=10)
    # 鐵道門洞上方實牆與門楣 (y=5.6..14.4)，底部呈現深邃暗色火車門洞
    lbox(0.2, 5.6, -4.6, 5.8, 0.55, 8.8, siding, us=5, vs=6)
    lbox(0.2, 5.6, 5.4, 5.8, 0.55, 8.8, siding, us=5, vs=6)
    lbox(0.2, 5.5, 0.4, 5.4, 10.4, 0.45, "tipple_dark")
    # 左翼入口上方微斜灰褐斜庇（與右側卡車斜棚呼應成對稱斜向開口，淨空 y>=5.6 完全安全）
    lbox(0.2, 6.2, -5.0, 5.4, 1.4, 0.24, "shed_grey", rz=24.0)
    # 左翼紅屋頂（屋脊東西向 ry=90°，正面為整片斜紅屋面，無多餘山牆窗）
    lgable(-0.2, 14.4, 0.4, 10.6, 6.4, 4.2, ry=90.0, ex=0.55, ez=0.55, tex=plain_roof)

    # 最左側懸挑小陽台＋兩根斜撐桿 (y = 10.4)
    lbox(4.2, 10.4, -1.0, 2.2, 3.4, 0.16, "tipple_dark")
    lbox(5.25, 10.5, -1.0, 0.10, 3.4, 1.0, "tipple_dark")
    lbox(4.2, 10.5, -2.65, 2.2, 0.10, 1.0, "tipple_dark")
    lbox(4.2, 10.5, 0.65, 2.2, 0.10, 1.0, "tipple_dark")
    lbox(3.6, 9.0, -2.4, 0.14, 0.14, 2.0, "tipple_dark", rz=-40.0)
    lbox(3.6, 9.0, 0.4, 0.14, 0.14, 2.0, "tipple_dark", rz=-40.0)

    # === 2. 中央向前突出的主山牆體 (lx in [-9.2, -2.4], lz 向前突出至 -6.0！) ===
    # 底層直條煤倉實牆（突出於左右翼之前！）＋ 5 根直立木肋條
    lbox(-5.8, 0.0, -0.4, 6.8, 11.2, 8.8, siding, us=6, vs=6)
    for lx_rib in (-2.7, -4.25, -5.8, -7.35, -8.9):
        lbox(lx_rib, 2.4, -6.08, 0.28, 0.26, 6.4, "tipple_wall")
    # 醒目的白色倒 V / A 字大木桁架（由左右底角往中央頂點斜撐，完全對齊照片！）
    lbox(-5.8, 8.6, -6.15, 6.8, 0.42, 0.42, "tipple_wall")
    lbox(-5.8, 3.3, -6.15, 6.8, 0.34, 0.34, "tipple_wall")
    lbox(-3.1, 3.3, -6.22, 0.44, 0.30, 5.9, "tipple_wall", rz=-40.0)
    lbox(-8.5, 3.3, -6.22, 0.44, 0.30, 5.9, "tipple_wall", rz=40.0)
    # 額外兩根由頂角往下交會的輔斜撐，重現照片中密集的木桁架立體感
    lbox(-5.8, 3.3, -6.22, 0.34, 0.26, 5.3, "tipple_wall")

    # 底部暖黃雙窗磅秤室（緊貼突出主體正前方）＋木桶＋藍衣礦工
    lbox(-5.8, 0.0, -6.6, 4.4, 2.8, 2.9, "mid_wood")
    lbox(-4.95, 0.95, -8.06, 1.15, 0.12, 1.05, win_glow, us=4, vs=3)
    lbox(-6.65, 0.95, -8.06, 1.15, 0.12, 1.05, win_glow, us=4, vs=3)
    lbox(-5.8, 3.0, -6.8, 4.8, 3.4, 0.22, "shed_grey", rx=14.0)
    sb.cyl(ox - 5.1, 0.25, oz - 8.5, 0.32, 0.78, "mid_wood")
    sb.cyl(ox - 5.9, 0.25, oz - 8.4, 0.32, 0.78, "mid_wood")
    sb.cyl(ox - 8.2, 0.25, oz - 9.8, 0.24, 1.35, "miner_blue")
    sb.cyl(ox - 8.2, 1.60, oz - 9.8, 0.22, 0.32, "white")

    # 二樓招牌與 4 扇亮格工業窗（突出至 lz = -6.0，剛好對齊正面三角山牆！）
    lbox(-5.8, 8.8, -0.4, 6.8, 11.2, 5.6, siding, us=6, vs=4)
    lbox(-5.8, 8.9, -6.08, 6.6, 0.14, 5.4, front_tex, us=4, vs=3)
    # 中央正面人字紅屋頂（白三角山牆含 2 小窗，延伸至最前方 lz = -6.0）
    lgable(-5.8, 14.4, -0.4, 7.2, 11.6, 4.6, ry=0.0, ex=0.55, ez=0.55)

    # === 3. 右側後退東翼（對齊正面與側面雙照的兩層白牆＋向右順斜的卡車斜棚！）===
    # 後退主體 (lx in [-14.2, -9.2], lz in [-2.6, +5.4], y = 0..14.4)
    lbox(-11.7, 6.4, 1.4, 5.0, 8.0, 8.0, siding, us=6, vs=6)
    lbox(-11.7, 0.0, 3.2, 5.0, 4.4, 6.4, siding, us=5, vs=5)
    lbox(-14.0, 0.0, -1.8, 0.55, 6.8, 6.4, siding, us=5, vs=5)
    # 東側面（面向中央山坡）兩排工業窗立面
    lbox(-14.26, 2.2, 1.4, 0.14, 7.6, 11.6, east_tex, us=4, vs=3)
    # 右側東翼紅山牆屋頂（屋脊東西向 ry=90°，與中央屋頂自然相交）
    lgable(-11.5, 14.4, 1.4, 8.0, 5.8, 3.8, ry=90.0, ex=0.5, ez=0.5)

    # 右側卡車洞口斜棚＋封閉三角門楣牆＋深暗卡車門洞（完全消除原本斜棚下方的大白空洞！）
    lbox(-11.7, 7.2, -3.6, 5.8, 5.8, 0.28, "shed_grey", rz=-28.0)
    # 封閉斜棚底下的暗色卡車洞門楣與內腔（讓黃卡車從深邃暗洞開出，完全對齊原圖！）
    lbox(-11.6, 5.2, -5.6, 4.8, 0.5, 1.4, siding, us=4, vs=2)
    lbox(-11.6, 0.0, -0.8, 4.8, 0.5, 6.2, "tunnel_dark")

    # === 4. 頂部狹長氣窗塔樓 / Clerestory Monitor（正面山牆純白無窗、側面 5 氣窗、低斜紅屋頂！）===
    lbox(-5.8, 17.6, 1.0, 3.4, 10.2, 3.6, siding, us=4, vs=3)
    lbox(-7.56, 18.4, 1.0, 0.14, 9.4, 2.2, mon_tex, us=4, vs=3)
    lbox(-4.04, 18.4, 1.0, 0.14, 9.4, 2.2, mon_tex, us=4, vs=3)
    lgable(-5.8, 21.2, 1.0, 3.8, 10.6, 1.5, ry=0.0, ex=0.35, ez=0.35, tex=plain_roof)

    # === 5. 銜接後方山坡的輸煤廊道 ===
    lbox(-6.5, 9.5, 8.8, 5.6, 7.6, 4.8, siding, rx=-10.0, us=6, vs=4)
    lbox(-6.5, 14.3, 8.8, 6.2, 8.0, 0.35, "red_roof", rx=-10.0)

    # === 6. 停在右側卡車洞口下的黃橘色礦用卡車 ===
    sb.box(ox - 11.4, 0.85, oz - 5.4, 2.4, 5.4, 0.55, "tire_black", ry=-12.0)
    sb.box(ox - 11.7, 1.40, oz - 7.2, 2.1, 1.8, 1.1, "truck_yellow", ry=-12.0)
    sb.box(ox - 11.5, 1.40, oz - 5.8, 2.2, 1.5, 1.85, "truck_orange", ry=-12.0)
    sb.box(ox - 11.0, 1.40, oz - 3.6, 2.5, 3.1, 1.75, "truck_orange", ry=-12.0)
    sb.flex(ox - 11.0, 3.15, oz - 3.6, 2.2, 2.8, 0.8, 1.2, 0.65, ry=-12.0, tex=f"{TEX_PREFIX}coal.png")
    for wx_o in (-1.1, 1.1):
        for wz_o in (-1.7, 1.6):
            sb.cyl(ox - 11.4 + wx_o, 0.85, oz - 5.4 + wz_o, 0.55, 0.45, "tire_black", ry=-12.0, rz=90.0)


def build_cabin(sb):
    """中央前方草地上的白牆紅頂發光小屋（對齊 1200px 照片：寬屋頂斜面朝正面南側，屋前有發光窗與小儲槽木桶！）。"""
    sb.add("# --- 中央草地小屋 ---")
    cx, cz = 1.5, -22.5
    cy = terrain_height(cx, cz) or 1.1
    ang = -10.0
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    sb.box(cx, cy - 0.5, cz, 5.6, 4.2, 3.3, f"{TEX_PREFIX}siding.png", ry=ang, us=6, vs=3)
    # 屋脊平行東西向 (ry = ang + 90°)，純白山牆無多餘小窗
    sb.gable(cx, cy + 2.8, cz, 4.4, 5.8, 2.0, ry=ang + 90.0, ex=0.45, ez=0.45, tex=f"{TEX_PREFIX}roof_plain.png")
    # 正面暖黃發光窗
    wx = cx + (-2.16) * sa
    wz = cz + (-2.16) * ca
    sb.box(wx, cy + 1.0, wz, 1.35, 0.14, 1.10, "沿線/室內_duchess_window.png", ry=ang, us=4, vs=3)
    # 屋前灰色小儲油桶與木桶（對齊 1200px 照片小屋前細節！）
    sb.cyl(cx + 0.8, cy + 0.15, cz - 2.6, 0.45, 1.3, "concrete", rz=90.0)
    sb.cyl(cx - 1.1, cy - 0.05, cz - 2.7, 0.34, 0.78, "mid_wood")


def build_east_bridge(sb):
    """東側直線段上的筆直鐵鏽紅鋼板桁橋＋兩端淺灰混凝土橋台＋卵石溪流（完全對齊側面照！）。"""
    sb.add("# --- 東側直線鋼板桁橋與混凝土橋台 (Straight Deck Plate Girder Bridge) ---")
    girder_tex = f"{TEX_PREFIX}girder.png"
    bx = -R_END
    bmz = 0.5 * (BRIDGE_Z0 + BRIDGE_Z1)
    blen = BRIDGE_Z1 - BRIDGE_Z0

    # 筆直橋面底板與枕木層
    sb.box(bx, Y_TRACK - 0.36, bmz, 3.5, blen, 0.32, "dark_wood")
    # 兩側筆直鐵鏽紅鋼板主桁梁（帶密集垂直加勁肋紋理，完全沒有彎折分段！）
    for side in (-1.0, 1.0):
        sb.box(bx + side * 1.92, Y_TRACK - 2.25, bmz, 0.40, blen, 2.50, girder_tex, us=8, vs=3)

    # 橋兩端的厚實淺灰混凝土橋台＋護翼（對齊側面照！）
    for ez in (BRIDGE_Z0, BRIDGE_Z1):
        sb.box(bx, -3.8, ez, 4.8, 2.6, Y_TRACK + 3.55, "concrete")
        for side in (-1.0, 1.0):
            sb.box(bx + side * 2.18, -3.8, ez, 0.78, 3.0, Y_TRACK + 4.15, "concrete")

    # 溪谷底部小溪水面
    sb.box(bx - 1.5, -3.1, bmz, 13.5, 9.0, 0.14, "water")


def build_tunnel(sb):
    """東隧道口（筆直對齊東直線段 x=-30, z=+15）＋北半圓山內木拱隧道＋西隧道口（礦廠後方）。"""
    sb.add("# --- 山體隧道口與北半圓內部隧道 ---")
    timber = f"{TEX_PREFIX}timber.png"
    rock = f"{TEX_PREFIX}rock.png"

    # 1) 東、西兩端隧道門面（均完全對齊南北直線，角度 0°！）
    for px, pz, sign in ((-R_END, EAST_PORTAL_Z, 1.0), (R_END, WEST_PORTAL_Z, 1.0)):
        for side in (-1.0, 1.0):
            sb.box(px + side * 3.35, Y_TRACK - 1.5, pz, 2.4, 1.8, 9.2, timber, us=4, vs=6)
            sb.box(px + side * 2.25, Y_TRACK - 1.5, pz - 0.95, 0.42, 0.42, 9.4, "dark_wood")
            sb.box(px + side * 4.45, Y_TRACK - 1.5, pz - 0.95, 0.42, 0.42, 9.4, "dark_wood")
        sb.box(px, Y_TRACK + 5.1, pz, 9.4, 1.9, 2.8, timber, us=8, vs=3)
        sb.box(px, Y_TRACK + 7.8, pz, 9.8, 2.2, 0.45, "dark_wood")
        sb.box(px, Y_TRACK + 8.2, pz + 0.6, 9.4, 3.2, 1.0, "moss")
        sb.flex(px, Y_TRACK + 6.8, pz + 2.6, 10.5, 6.8, 5.5, 3.6, 5.4, tex=rock)
        # 內側高聳垂直灰褐岩崖（對齊側面照東隧道口左側大岩柱！）
        inner_side = 1.0 if px < 0 else -1.0
        sb.flex(px + inner_side * 6.2, Y_TRACK - 1.5, pz - 0.4, 5.8, 5.4, 2.8, 2.6, 11.4, ry=18.0, tex=rock)

    # 2) 北半圓內部暗隧道（圓心 (0, +HALF_STR)，半徑 R_END=30，從東 0° 繞到西 180°）
    steps = 20
    for i in range(steps):
        a0 = 180.0 * i / steps
        a1 = 180.0 * (i + 1) / steps
        am = math.radians(0.5 * (a0 + a1))
        # 由東 (-R_END, +HALF_STR) 逆時針繞北 (0, +HALF_STR+R_END) 到西 (+R_END, +HALF_STR)
        mx = -R_END * math.cos(am)
        mz = HALF_STR + R_END * math.sin(am)
        fx = math.sin(am)
        fz = math.cos(am)
        seg_len = R_END * math.radians(a1 - a0) + 0.65
        ry = math.degrees(math.atan2(fx, fz))
        nx, nz = -fz, fx
        for side in (-1.0, 1.0):
            sb.box(mx + side * 2.55 * nx, Y_TRACK - 0.5, mz + side * 2.55 * nz, 0.7, seg_len, 6.0, "tunnel_dark", ry=ry)
        sb.box(mx, Y_TRACK + 5.1, mz, 5.8, seg_len, 0.8, "tunnel_dark", ry=ry)
        if i % 3 == 1:
            for side in (-1.0, 1.0):
                sb.box(mx + side * 2.08 * nx, Y_TRACK - 0.2, mz + side * 2.08 * nz, 0.26, 0.34, 5.3, "mid_wood", ry=ry)
            sb.box(mx, Y_TRACK + 4.82, mz, 4.4, 0.34, 0.28, "mid_wood", ry=ry)
            sb.box(mx + 1.92 * nx, Y_TRACK + 3.1, mz + 1.92 * nz, 0.16, 0.28, 0.36, "沿線/室內_duchess_lamp.png", ry=ry, us=4, vs=3)


def build_crossing_and_props(sb):
    """南端平交道木板、白 X 標誌、前景電線桿與礦廠煤堆。"""
    sb.add("# --- 南端平交道、電線桿與煤堆 ---")
    # 平交道木板 (x = +5.4, 在南端半圓弧 z = -14 - sqrt(30^2 - 5.4^2) = -43.51)
    cx_p = 5.4
    cz_p = -(HALF_STR + math.sqrt(R_END * R_END - cx_p * cx_p))
    ry_p = math.degrees(math.atan2(-(cz_p + HALF_STR), cx_p))
    sb.box(cx_p, Y_TRACK - 0.08, cz_p, 3.4, 4.2, 0.14, "mid_wood", ry=ry_p)

    # 兩座白色 X 平交道牌（軌道南側與北側各一座，對齊 1200px 照片！）
    for sx, sz in ((2.6, cz_p - 3.6), (8.2, cz_p + 3.8)):
        sy = terrain_height(sx, sz) or 0.2
        sb.cyl(sx, sy, sz, 0.13, 3.6, "white")
        sb.box(sx, sy + 2.55, sz - 0.15, 1.55, 0.08, 1.55, f"{TEX_PREFIX}crossbuck.png", ry=10.0, us=4, vs=3)

    # 兩根木電線桿（降低至原圖高度 6.6m 與 6.0m，細電線自然從二樓窗下方穿過，絕不遮擋招牌！）
    p1x, p1z = 29.5, -26.5
    p1y = terrain_height(p1x, p1z) or 0.2
    sb.cyl(p1x, p1y, p1z, 0.16, 6.8, "mid_wood")
    sb.box(p1x, p1y + 6.1, p1z, 1.8, 0.16, 0.18, "mid_wood", ry=-25.0)

    p2x, p2z = 14.5, -1.8
    p2y = terrain_height(p2x, p2z) or 0.3
    sb.cyl(p2x, p2y, p2z, 0.15, 6.2, "mid_wood")
    sb.box(p2x, p2y + 5.6, p2z, 1.6, 0.15, 0.16, "mid_wood", ry=-25.0)

    # 細電線（0.025m 細線，高度約 6.0m 遠高於軌道淨空，且不擋招牌）
    wx_m, wy_m, wz_m = 0.5 * (p1x + p2x), 0.5 * (p1y + 6.1 + p2y + 5.6), 0.5 * (p1z + p2z)
    wlen = math.hypot(p2x - p1x, p2z - p1z)
    wry = math.degrees(math.atan2(p2x - p1x, p2z - p1z))
    sb.box(wx_m, wy_m, wz_m, 0.025, wlen, 0.025, "tire_black", ry=wry)

    # 礦廠旁煤堆＋草坡與溪畔散落風化岩塊（強化微縮自然細節！）
    for mx, mz, w, h in ((16.5, 12.0, 5.2, 2.2), (14.5, 8.5, 4.0, 1.7)):
        gy = terrain_height(mx, mz) or 0.3
        sb.flex(mx, gy - 0.2, mz, w, w, 0.4, 0.4, h, ry=25.0, tex=f"{TEX_PREFIX}coal.png")
    for rx, rz, rw, rh, ry in (
        (-10.5, -1.5, 2.4, 1.2, 20.0), (-6.0, 8.0, 2.8, 1.5, -35.0),
        (-22.5, -12.0, 2.2, 1.1, 45.0), (-34.5, -3.5, 2.0, 1.0, 15.0),
        (-34.0, 3.0, 2.2, 1.1, -20.0), (8.5, -16.5, 1.8, 0.9, 30.0),
    ):
        gy = terrain_height(rx, rz)
        if gy is not None:
            sb.flex(rx, gy - 0.35, rz, rw, rw * 0.85, rw * 0.35, rw * 0.3, rh, ry=ry, tex=f"{TEX_PREFIX}rock.png")


def build_spruce_forest(sb):
    """放置 4 種雲杉與灌木（自動檢查與跑道形軌道的安全距離）。"""
    sb.add("# --- 多樹種雲杉松樹林 ---")
    for tx, tz, th, var in TREE_SPECS:
        sr = float(stadium_radius(tx, tz))
        in_tunnel = (tz > EAST_PORTAL_Z + 2.0) and ((tx <= 0.0) or (tz > WEST_PORTAL_Z + 2.0))
        min_clear = th * 0.28 + 1.8
        if not in_tunnel and abs(sr - R_END) < min_clear:
            continue
        ty = terrain_height(tx, tz)
        if ty is None:
            continue
        sb.tree(tx, ty - 0.35, tz, th, variant=var)


def generate_scene():
    sb = SceneBuilder()
    sb.add('#EDITOR_SCENE_SETTINGS_JSON: {"minimap": {"center_x": 0.0, "center_z": 0.0, "range": 130.0}, "preview_camera": {"position": [0.0, 52.0, -112.0], "yaw": 0.0, "pitch": -20.0}}')
    sb.add("# Duchess Mining Co. 橢圓形微縮礦業鐵道場景（對齊正面＋東側面雙角度照）")
    sb.add(f"map {MAP_FILE} 0 0 0.25")
    sb.add(f"skydome {TEX_PREFIX}sky.jpg 215 36")
    sb.add("")
    sb.add("# 礦業調車機車車輛與音效設定")
    sb.add("vehicle 11.0 2.9 1.0 0.85 2.0 5.5 2.4 0.75")
    sb.add("vehiclesound roll 行駛_滾動.wav 0.85")
    sb.add("vehiclesound motor 行駛_馬達.wav 0.55 150")
    sb.add("vehiclesound brake 行駛_煞車.wav 0.8")
    sb.add("vvvfnotes 4.0 -7 -5 -3 -1")
    sb.add("vvvfmodes off")
    sb.add("turnoutsound 行駛_岔軌.wav 0.9")
    sb.add("")

    sb.add("# --- 橢圓形微縮地形（單張 1536x1536 烘焙地表貼圖） ---")
    sb.add(f"terrain {TERRAIN_FILE} {-TER_HALF:.1f} 0.0 {-TER_HALF:.1f} {TEX_PREFIX}ground_full.png {TER_SIZE:.0f}")
    sb.add("")

    build_base_plinth(sb)
    sb.add("")
    sb.add("# --- 匯入獨立礦業選煤廠子場景（可單獨開啟 duchess_tipple.txt 編輯） ---")
    sb.add(f"import {TIPPLE_FILE} {R_END:.1f} 0.0 {TIPPLE_Z:.1f} 0")
    sb.add("")
    build_cabin(sb)
    sb.add("")
    build_east_bridge(sb)
    sb.add("")
    build_tunnel(sb)
    sb.add("")
    build_crossing_and_props(sb)
    sb.add("")
    build_spruce_forest(sb)
    sb.add("")

    sb.add("# --- 環境音效 ---")
    sb.add("sound 鳥鳴.wav 0 18 20 70 0.45 loop")
    sb.add("sound 河水.wav -30 -1 -1 28 0.65 loop")
    sb.add("sound 隧道.wav 0 2 44 30 0.75 loop")
    sb.add("")

    # 閉合橢圓（跑道形）軌道：兩端半徑 30m 半圓＋東西各 28m 直線，總長約 244.5m
    sb.add("# --- 閉合橢圓形礦業鐵道 (兩端 R=30m 半圓 + 東西各 28m 直線，總長約 244.5m) ---")
    sb.add(f"start 0.0 {Y_TRACK:.2f} {-(HALF_STR + R_END):.2f} 180.0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"straight {HALF_STR * 2.0:.2f} 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"straight {HALF_STR * 2.0:.2f} 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")
    sb.add(f"curve {R_END:.2f} -45.0 0")

    with open(SCENE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(sb.lines) + "\n")
    print(f"已產生橢圓場景：{SCENE_PATH}（共 {len(sb.lines)} 行）")


def main():
    generate_textures()
    if "--tex" not in sys.argv:
        generate_terrain_and_map()
        generate_tipple_subscene()
        generate_scene()


if __name__ == "__main__":
    main()
