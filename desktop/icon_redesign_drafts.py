# app 图标重设计 · 16 方向探索稿（oil-icon 方法论：锁色板 + 构造系统 + 母题）
#   输出 icon-redesign/drafts/<nn>-<name>.png（512，squircle 全出血，四角透明）
#   + drafts-sheet.png（4x4 总览，#808080 底，带序号）
#   + qa-64px.png（64px 剪影质检条，品红底）
# 依赖 numpy + Pillow（用 oil-icon venv 运行）：
#   ~/.agents/skills/oil-icon/.venv/bin/python3 desktop/icon_redesign_drafts.py

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

S = 512
CX = CY = S / 2
RS = S * 0.46
N = 5.0

# ---- 锁定色板（orb-brand.spec.json） ----
BG_FROM = np.array([156, 205, 236], dtype=np.float64)
BG_TO = np.array([74, 138, 190], dtype=np.float64)
TOP = np.array([246, 251, 254], dtype=np.float64)
MID = np.array([198, 230, 246], dtype=np.float64)
DEEP = np.array([122, 178, 224], dtype=np.float64)
HILITE = np.array([255, 255, 255], dtype=np.float64)
RIM = np.array([108, 168, 216], dtype=np.float64)
EDGE = np.array([96, 148, 192], dtype=np.float64)
RAMP = np.array([
    [58, 116, 172], [150, 200, 235], [230, 244, 252],
    [250, 253, 255], [255, 255, 255],
], dtype=np.float64)
RAMP_AT = np.array([0.00, 0.35, 0.65, 0.92, 1.00])

YY, XX = np.mgrid[0:S, 0:S].astype(np.float64)


def ramp_color(v):
    """加性亮度 v(0..1+) -> 颜色，向量化按段插值。"""
    v = np.clip(v, 0.0, 1.0)
    idx = np.clip(np.searchsorted(RAMP_AT, v, side="right") - 1, 0, 3)
    t = (v - RAMP_AT[idx]) / (RAMP_AT[idx + 1] - RAMP_AT[idx])
    return RAMP[idx] * (1 - t[..., None]) + RAMP[idx + 1] * t[..., None]


def squircle_alpha():
    dx = (XX - S / 2) / RS
    dy = (YY - S / 2) / RS
    f = np.abs(dx) ** N + np.abs(dy) ** N
    return np.clip(0.5 - (f - 1.0) * 6.0, 0.0, 1.0)


def sphere_rgb(cx, cy, r):
    """球体着色（make_icon.py 的 numpy 版），球外返回 None 掩码。"""
    dx = XX - cx
    dy = YY - cy
    d = np.hypot(dx, dy) / r
    inside = d < 1.0
    ty = (YY - (cy - r)) / (2 * r)
    t = np.clip(0.42 * d + 0.58 * ty, 0, 1)
    c = np.where(t[..., None] < 0.5,
                 TOP * (1 - t[..., None] * 2) + MID * (t[..., None] * 2),
                 MID * (1 - (t[..., None] - 0.5) * 2) + DEEP * ((t[..., None] - 0.5) * 2))
    hl = np.clip(1 - np.hypot(XX - (cx - r * 0.34), YY - (cy - r * 0.38)) / (r * 0.85), 0, 1)
    c = c + (HILITE - c) * (0.35 * hl ** 2.0)[..., None]
    hl2 = np.clip(1 - np.hypot(XX - (cx - r * 0.30), YY - (cy - r * 0.34)) / (r * 0.30), 0, 1)
    c = c + (np.array([248, 252, 255]) - c) * (0.45 * hl2 ** 1.5)[..., None]
    dark = np.clip((d - 0.90) / 0.10, 0, 1)
    c = c * (1 - 0.10 * dark)[..., None]
    ty2 = np.clip((ty - 0.55) / 0.45, 0, 1)
    c = c + (RIM - c) * (0.30 * ty2 * (0.4 + 0.6 * np.clip(d, 0, 1)))[..., None]
    edge = np.clip((d - 0.94) / 0.06, 0, 1)
    c = c + (EDGE - c) * (0.30 * edge)[..., None]
    return c, inside


def bg_field():
    t = (XX + YY) / (2 * S)
    return BG_FROM * (1 - t[..., None]) + BG_TO * t[..., None]


class Field:
    """加性亮度场 + splat 粒子（numpy 切片加速）。"""

    def __init__(self):
        self.lum = np.zeros((S, S))

    def splat(self, x, y, size, bright):
        r = size * 1.9
        x0, x1 = max(0, int(x - r)), min(S, int(x + r) + 1)
        y0, y1 = max(0, int(y - r)), min(S, int(y + r) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        gy, gx = np.mgrid[y0:y1, x0:x1]
        d2 = (gx - x) ** 2 + (gy - y) ** 2
        m = d2 < r * r
        k = -4.2 / (r * r)
        self.lum[y0:y1, x0:x1] += np.where(m, bright * np.exp(k * d2), 0.0)


def ellipse_pt(cx, cy, rx, ry, ang, t):
    x = rx * math.cos(t)
    y = ry * math.sin(t)
    c, s = math.cos(ang), math.sin(ang)
    return cx + x * c - y * s, cy + x * s + y * c


def add_micro_beads(f, rng):
    """远处微亮珠（固定 4 颗，所有方向共享，保持空间感母题）。"""
    for a, rr, sz, b in ((0.7, 0.66, 2.0, 0.35), (2.3, 0.72, 1.4, 0.25),
                         (4.1, 0.62, 2.2, 0.40), (5.3, 0.75, 1.2, 0.20)):
        f.splat(CX + S * rr * math.cos(a), CY + S * rr * math.sin(a) * 0.9, sz, b)


def particle_ring(f, rng, cx, cy, rx, ry, ang, n, near_b, far_b,
                  near_sz, far_sz, in_orb_fn, arc=None, bright_segments=()):
    """粒子环：远侧珠落进球盘则剔除（真遮挡）；可选弧段限制与亮段。"""
    for i in range(n):
        t = i / n * 2 * math.pi
        if arc is not None:
            a0, a1 = arc
            if not (a0 <= t % (2 * math.pi) <= a1):
                continue
        x, y = ellipse_pt(cx, cy, rx, ry, ang, t)
        near = math.sin(t) > 0
        if not near and in_orb_fn(x, y):
            continue
        b = (near_b if near else far_b) + rng.uniform(-0.12, 0.12)
        sz = rng.uniform(*near_sz) if near else rng.uniform(*far_sz)
        if near and in_orb_fn(x, y):
            b *= 0.95
            sz *= 0.95
        f.splat(x, y, sz, b)
    for t0, in bright_segments:
        for i in range(26):
            t = t0 + i * 0.028
            x, y = ellipse_pt(cx, cy, rx, ry, ang, t)
            fade = math.sin(math.pi * i / 26) ** 0.6
            kb = 0.85 if in_orb_fn(x, y) else 1.0
            f.splat(x, y, (5.2 + fade * 1.8) * 0.55, (0.9 + 0.55 * fade) * kb)


def sparkle(f, cx, cy, length, wide, bright):
    """四芒星闪：两条交叉的渐细珠链（north-star 用）。"""
    for ang in (0.0, math.pi / 2):
        for sgn in (1, -1):
            n = 22
            for i in range(n):
                frac = i / (n - 1)
                x = cx + math.cos(ang) * sgn * length * frac
                y = cy + math.sin(ang) * sgn * length * frac
                taper = (1 - frac) ** 1.2
                f.splat(x, y, wide * taper + 0.6, bright * taper ** 1.5)


def compose(orb_cx, orb_cy, orb_r, field, extra_dark=None, extra_blend=None):
    """组装单格 RGBA：底色 + halo + 球 + 亮度场 tone map + squircle 遮罩。"""
    v = 1.0 - np.exp(-1.5 * field.lum)
    rc = ramp_color(v)
    sc, inside = sphere_rgb(orb_cx, orb_cy, orb_r)
    if extra_dark is not None:
        m = extra_dark[..., None]
        sc = sc * (1 - m) + sc * 0.5 * m
    if extra_blend is not None:
        sc = sc * (1 - extra_blend) + bg_field() * extra_blend
    d_orb = np.hypot(XX - orb_cx, YY - orb_cy) / orb_r
    img = bg_field().copy()
    halo = (d_orb > 1.0) & (d_orb < 1.35)
    g = np.clip(1 - (d_orb - 1.0) / 0.35, 0, 1) ** 2.6
    img[halo] += np.array([48, 26, 10]) * g[halo, None]
    blend_out = np.clip(v / 0.12, 0, 1)[..., None]
    img = img * (1 - blend_out) + rc * blend_out
    mix_in = np.clip(v / 0.24, 0, 1)[..., None]
    on_orb = np.where(v[..., None] < 0.24, sc * (1 - mix_in) + rc * mix_in, rc)
    img = np.where(inside[..., None], on_orb, img)
    img = np.clip(img, 0, 255)
    alpha = squircle_alpha()
    rgba = np.dstack([img, alpha * 255]).astype(np.uint8)
    return Image.fromarray(rgba)


def base_rng(seed=31):
    return random.Random(seed)


# ---------------------------------------------------------------- 16 个方向
ANG = math.radians(-24)


def d01_ring_classic():
    """01 行星环经典 —— 现定稿 B 的精修基线：主环 + 亮段 + 卡西尼副环。"""
    r = S * 0.195
    f = Field()
    rng = base_rng(31)
    in_o = lambda x, y: math.hypot(x - CX, y - (CY - S * 0.006)) < r
    particle_ring(f, rng, CX, CY - S * 0.006, S * 0.35, S * 0.135, ANG, 620,
                  1.0, 0.34, (1.7, 2.9), (1.4, 2.2), in_o,
                  bright_segments=((0.9,), (3.9,)))
    add_micro_beads(f, rng)
    return compose(CX, CY - S * 0.006, r, f)


def _ring_full(f, rng, cx, cy, rx, ry, ang, n, nb, fb, nsz, fsz, in_o, segs=()):
    particle_ring(f, rng, cx, cy, rx, ry, ang, n, nb, fb, nsz, fsz, in_o, bright_segments=segs)


def d02_ring_twin():
    """02 双环错角 —— 主环 -24° + 副环 -6°，两条环各自带亮段，层次更丰富。"""
    r = S * 0.185
    f = Field()
    rng = base_rng(7)
    in_o = lambda x, y: math.hypot(x - CX, y - CY) < r
    _ring_full(f, rng, CX, CY, S * 0.33, S * 0.125, ANG, 520, 0.95, 0.30,
               (1.6, 2.7), (1.3, 2.1), in_o, segs=((0.9,), (3.9,)))
    _ring_full(f, rng, CX, CY, S * 0.26, S * 0.165, math.radians(-6), 380, 0.75, 0.22,
               (1.3, 2.2), (1.1, 1.8), in_o, segs=((2.2,),))
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d03_ring_arc():
    """03 半环 —— 只留近侧亮弧，远侧整段省略，更轻更现代。"""
    r = S * 0.20
    f = Field()
    rng = base_rng(11)
    in_o = lambda x, y: math.hypot(x - CX, y - CY) < r
    particle_ring(f, rng, CX, CY, S * 0.34, S * 0.13, ANG, 620, 1.0, 0.0,
                  (1.8, 3.0), (1.2, 1.8), in_o, arc=(0.10 * math.pi, 0.92 * math.pi),
                  bright_segments=((1.2,),))
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d04_halo():
    """04 光环正面 —— 圣环式正视图：细珠圆环围住光球，最安静的方向。"""
    r = S * 0.185
    f = Field()
    rng = base_rng(19)
    for i in range(300):
        t = i / 300 * 2 * math.pi
        x = CX + S * 0.30 * math.cos(t)
        y = CY + S * 0.30 * math.sin(t)
        f.splat(x, y, rng.uniform(1.5, 2.4), 0.55 + rng.uniform(-0.08, 0.08))
    for i in range(26):  # 环上一段流光
        t = 1.1 + i * 0.028
        fade = math.sin(math.pi * i / 26) ** 0.6
        f.splat(CX + S * 0.30 * math.cos(t), CY + S * 0.30 * math.sin(t),
                (2.6 + fade * 1.0), (0.85 + 0.5 * fade))
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d05_orbit_dot():
    """05 卫星 —— 一颗大珠带尾迹绕行（心智伴星），球为主、珠为眼。"""
    r = S * 0.20
    f = Field()
    rng = base_rng(23)
    for i in range(140):  # 极淡整轨
        t = i / 140 * 2 * math.pi
        x, y = ellipse_pt(CX, CY, S * 0.33, S * 0.13, ANG, t)
        f.splat(x, y, 1.1, 0.16)
    t0 = 0.55 * math.pi  # 大珠 + 尾迹
    for i in range(30):
        t = t0 - i * 0.030
        fade = (1 - i / 30) ** 1.3
        x, y = ellipse_pt(CX, CY, S * 0.33, S * 0.13, ANG, t)
        f.splat(x, y, (2.4 + 2.2 * fade), (0.5 + 1.1 * fade))
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d06_comet():
    """06 彗星 —— 光球为核，斜向扫过一道渐细彗尾，动感最强。"""
    r = S * 0.16
    f = Field()
    rng = base_rng(29)
    n = 90
    for i in range(n):
        frac = i / n
        x = CX - S * 0.36 * frac
        y = CY + S * 0.30 * frac
        f.splat(x, y, (3.2 - 2.4 * frac) + rng.uniform(-0.3, 0.3),
                (1.15 - 0.85 * frac) + rng.uniform(-0.08, 0.08))
    add_micro_beads(f, rng)
    return compose(CX - S * 0.0, CY, r, f)


def d07_binary():
    """07 双星 —— 大光球 + 小伴星（主我 + 心智），共享一道淡弧。"""
    r = S * 0.175
    r2 = S * 0.075
    cx2, cy2 = CX + S * 0.185, CY - S * 0.16
    f = Field()
    rng = base_rng(37)
    in_any = lambda x, y: (math.hypot(x - CX, y - CY) < r) or (math.hypot(x - cx2, y - cy2) < r2)
    particle_ring(f, rng, (CX + cx2) / 2, (CY + cy2) / 2, S * 0.30, S * 0.115,
                  math.radians(-38), 420, 0.7, 0.2, (1.4, 2.3), (1.1, 1.7), in_any)
    # 伴星本体亮度场（把小球也点亮）
    for i in range(60):
        a = i / 60 * 2 * math.pi
        rr = r2 * (0.25 + 0.75 * i / 60)
        f.splat(cx2 + rr * math.cos(a) * 0.6, cy2 + rr * math.sin(a) * 0.6, 1.2, 0.35)
    add_micro_beads(f, rng)
    img = compose(CX, CY, r, f)
    # 小伴星直接用第二颗球体着色叠加
    sc2, in2 = sphere_rgb(cx2, cy2, r2)
    arr = np.array(img).astype(np.float64)
    arr[in2, :3] = sc2[in2]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def d08_core_only():
    """08 纯核 —— 无粒子，内热核 + 强 rim，C 方向的浅底版，最简。"""
    r = S * 0.21
    f = Field()
    rng = base_rng(41)
    f.splat(CX, CY - r * 0.1, 9.0, 1.0)   # 内热核
    f.splat(CX, CY - r * 0.1, 4.5, 0.9)
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d09_glass_orb():
    """09 玻璃光球 —— 下半透出底色、大高光 + 底部小焦散点。"""
    r = S * 0.205
    f = Field()
    rng = base_rng(43)
    ty = np.clip((YY - (CY - r)) / (2 * r), 0, 1)
    blend = (0.28 * np.clip((ty - 0.35) / 0.65, 0, 1) ** 1.5)[..., None]
    f.splat(CX, CY + r * 1.35, 2.2, 0.8)  # 底部焦散
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f, extra_blend=blend)


def d10_iris():
    """10 虹膜 —— 球内一圈细瞳孔环 + 上弧高光，被看见/陪伴的隐喻。"""
    r = S * 0.21
    f = Field()
    rng = base_rng(47)
    for i in range(180):
        t = i / 180 * 2 * math.pi
        x = CX + r * 0.62 * math.cos(t)
        y = (CY - r * 0.05) + r * 0.62 * math.sin(t)
        f.splat(x, y, 1.6, 0.55 + rng.uniform(-0.06, 0.06))
    for i in range(30):  # 瞳孔上弧光
        t = math.pi + i / 30 * math.pi
        fade = math.sin(math.pi * i / 30) ** 0.7
        f.splat(CX + r * 0.62 * math.cos(t), (CY - r * 0.05) + r * 0.62 * math.sin(t),
                2.0, (0.6 + 0.5 * fade))
    f.splat(CX, CY - r * 0.05, 5.0, 0.85)  # 瞳心
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d11_cradle():
    """11 摇篮 —— 光球坐落在一道下弧托架上，落地辉光变成容器。"""
    r = S * 0.19
    f = Field()
    rng = base_rng(53)
    for i in range(200):
        t = math.radians(25 + i / 200 * 130)
        x = CX + S * 0.30 * math.cos(t)
        y = CY + S * 0.13 + S * 0.30 * 0.62 * math.sin(t)
        f.splat(x, y, rng.uniform(1.8, 2.8), 0.8 + rng.uniform(-0.1, 0.1))
    add_micro_beads(f, rng)
    return compose(CX, CY - S * 0.03, r, f)


def d12_aurora_arc():
    """12 弧光 —— D 方向精修：三道同心断弧 + 小热核，最抽象。"""
    r = S * 0.13
    f = Field()
    rng = base_rng(59)
    for k, (rr, a0, span) in enumerate(((0.24, 15, 110), (0.30, 150, 120), (0.36, 285, 125))):
        n = 130
        for i in range(n):
            t = math.radians(a0 + i / n * span)
            x = CX - S * 0.02 + S * rr * math.cos(t)
            y = CY - S * 0.05 + S * rr * 0.92 * math.sin(t)
            fade = math.sin(math.pi * i / n) ** 0.5
            f.splat(x, y, (1.6 + 0.9 * fade), (0.5 + 0.6 * fade) * (0.9 + 0.1 * (3 - k)))
    f.splat(CX - S * 0.02, CY - S * 0.05, 5.5, 1.0)
    add_micro_beads(f, rng)
    return compose(CX - S * 0.02, CY - S * 0.05, r, f)


def d13_ring_braid():
    """14 编织环 —— 双股珠链交错成环，光在环上跑两道。"""
    r = S * 0.19
    f = Field()
    rng = base_rng(61)
    in_o = lambda x, y: math.hypot(x - CX, y - CY) < r
    for strand in (1.0, 1.06):
        for i in range(400):
            t = i / 400 * 2 * math.pi
            x, y = ellipse_pt(CX, CY, S * 0.34 * strand, S * 0.13 * strand, ANG, t)
            near = math.sin(t) > 0
            if not near and in_o(x, y):
                continue
            b = (0.85 if near else 0.28) + rng.uniform(-0.1, 0.1)
            f.splat(x, y, rng.uniform(1.4, 2.3), b)
    add_micro_beads(f, rng)
    return compose(CX, CY, r, f)


def d14_drop():
    """15 涟漪 —— 日记落一笔：光球 + 下方一道椭圆涟漪弧（前半可见）。"""
    r = S * 0.185
    f = Field()
    rng = base_rng(67)
    cy = CY - S * 0.045
    for i in range(170):
        t = i / 170 * math.pi
        x = CX + S * 0.30 * math.cos(t)
        y = CY + S * 0.135 + S * 0.115 * math.sin(t)
        fade = math.sin(math.pi * i / 170) ** 0.6
        f.splat(x, y, (1.5 + 0.7 * fade), (0.45 + 0.5 * fade))
    add_micro_beads(f, rng)
    return compose(CX, cy, r, f)


def d15_moon_phase():
    """15 月相 —— 球体右侧一弯柔影 + 左上三颗小星珠，日记的时间感。"""
    r = S * 0.20
    f = Field()
    rng = base_rng(71)
    for x, y, sz, b in ((CX - S * 0.22, CY - S * 0.20, 2.6, 0.8),
                        (CX - S * 0.27, CY - S * 0.10, 1.8, 0.5),
                        (CX - S * 0.17, CY - S * 0.26, 1.4, 0.4)):
        f.splat(x, y, sz, b)
    add_micro_beads(f, rng)
    shadow = np.hypot(XX - (CX + r * 0.55), YY - CY) < r * 0.98
    return compose(CX, CY, r, f, extra_dark=shadow)


def d16_north_star():
    """16 北极星 —— 小光球 + 右上四芒星闪，最少的元素、最强的记忆点。"""
    r = S * 0.155
    f = Field()
    rng = base_rng(73)
    sparkle(f, CX + S * 0.185, CY - S * 0.175, S * 0.115, 2.4, 1.1)
    f.splat(CX - S * 0.02, CY + S * 0.02, 3.0, 0.7)
    add_micro_beads(f, rng)
    return compose(CX - S * 0.02, CY + S * 0.02, r, f)


DIRECTIONS = [
    ("01", "ring-classic", d01_ring_classic, "行星环经典（现定稿精修）"),
    ("02", "ring-twin", d02_ring_twin, "双环错角"),
    ("03", "ring-arc", d03_ring_arc, "近侧半环"),
    ("04", "halo", d04_halo, "正面光环"),
    ("05", "orbit-dot", d05_orbit_dot, "卫星伴珠"),
    ("06", "comet", d06_comet, "彗星拖尾"),
    ("07", "binary", d07_binary, "双星伴星"),
    ("08", "core-only", d08_core_only, "纯热核"),
    ("09", "glass-orb", d09_glass_orb, "玻璃光球"),
    ("10", "iris", d10_iris, "虹膜瞳环"),
    ("11", "cradle", d11_cradle, "下弧摇篮"),
    ("12", "aurora-arc", d12_aurora_arc, "三道弧光"),
    ("13", "ring-braid", d13_ring_braid, "双股编织环"),
    ("14", "drop", d14_drop, "涟漪"),
    ("15", "moon-phase", d15_moon_phase, "月相"),
    ("16", "north-star", d16_north_star, "北极星闪"),
]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "icon-redesign")
    drafts = os.path.join(out, "drafts")
    os.makedirs(drafts, exist_ok=True)

    cells = []
    for num, name, fn, label in DIRECTIONS:
        img = fn()
        img.save(os.path.join(drafts, f"{num}-{name}.png"))
        cells.append((img, f"{num} {label}"))
        print(f"rendered {num}-{name}")

    # 4x4 总览 sheet：#808080 底 + 8px 间距 + 序号角标
    gap = 8
    sheet = Image.new("RGB", (4 * S + 5 * gap, 4 * S + 5 * gap), (128, 128, 128))
    for i, (img, label) in enumerate(cells):
        gx = gap + (i % 4) * (S + gap)
        gy = gap + (i // 4) * (S + gap)
        sheet.paste(img, (gx, gy), img)
        d = ImageDraw.Draw(sheet, "RGBA")
        d.rectangle([gx + 8, gy + 8, gx + 8 + 46, gy + 8 + 22], fill=(20, 24, 30, 200))
        d.text((gx + 14, gy + 12), label.split(" ")[0], fill=(255, 255, 255, 255))
    sheet.save(os.path.join(out, "drafts-sheet.png"))

    # 64px 剪影质检条：品红底（skill QA 规则）
    q = 64
    qa = Image.new("RGB", (4 * q + 5 * 8, 4 * q + 5 * 8), (255, 0, 255))
    for i, (img, _) in enumerate(cells):
        small = img.resize((q, q), Image.LANCZOS)
        gx = 8 + (i % 4) * (q + 8)
        gy = 8 + (i // 4) * (q + 8)
        qa.paste(small, (gx, gy), small)
    qa.save(os.path.join(out, "qa-64px.png"))
    print("done:", out)


if __name__ == "__main__":
    main()
