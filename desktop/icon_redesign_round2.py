# app 图标重设计 · 第 2 轮：彻底跳出现有图标语言
#   6 个设计世界 × 16 个方向，不再复用「光球+粒子环+浅青蓝渐变」任何基因。
#   输出 icon-redesign/round2/：16 张 512 PNG + r2-sheet.png 总览 + r2-qa-64.png 质检
# 依赖 numpy + Pillow + scipy（oil-icon venv）：
#   ~/.agents/skills/oil-icon/.venv/bin/python3 desktop/icon_redesign_round2.py

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

S = 1024          # 渲染尺寸（512 输出的 2x 超采样抗锯齿）
OUT = 512
C = S / 2

YY, XX = np.mgrid[0:S, 0:S].astype(np.float64)
RNG = np.random.default_rng(7)


def hx(s):
    return np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)


def squircle_alpha():
    rs = S * 0.46
    dx = (XX - C) / rs
    dy = (YY - C) / rs
    f = np.abs(dx) ** 5 + np.abs(dy) ** 5
    return np.clip(0.5 - (f - 1.0) * 6.0, 0, 1)


def vgrad(c_top, c_bot):
    t = np.linspace(0, 1, S).reshape(S, 1, 1)
    return (c_top[None, None, :] * (1 - t) + c_bot[None, None, :] * t) * np.ones((S, S, 1))


def vgrad3(c0, c1, c2):
    """三段纵向渐变。"""
    out = np.zeros((S, S, 3))
    for a, b, ca, cb in ((0.0, 0.45, c0, c1), (0.45, 1.0, c1, c2)):
        lo, hi = int(a * S), int(b * S)
        t = np.linspace(0, 1, hi - lo).reshape(hi - lo, 1, 1)
        out[lo:hi] = (ca[None, None, :] * (1 - t) + cb[None, None, :] * t) * np.ones((1, S, 1))
    return out


def dgrad135(c0, c1, c2):
    """135° 对角三段渐变。"""
    t = np.clip((XX + YY) / (2 * S), 0, 1)
    out = np.zeros((S, S, 3))
    m0 = t < 0.5
    tt = np.where(m0, t / 0.5, (t - 0.5) / 0.5)[..., None]
    out = np.where(m0[..., None], c0 * (1 - tt) + c1 * tt, c1 * (1 - tt) + c2 * tt)
    return out


def radial_add(img, cx, cy, r, color, strength=1.0, power=2.0):
    d = np.hypot(XX - cx, YY - cy) / r
    g = np.clip(1 - d, 0, 1) ** power * strength
    return img + color[None, None, :] * g[..., None]


def vignette(img, k=0.35):
    d = np.hypot(XX - C, YY - C) / (S * 0.72)
    return img * (1 - k * np.clip(d, 0, 1) ** 2)[..., None]


def grain(img, sigma=2.2):
    return img + RNG.normal(0, sigma, img.shape)


def finish(rgb):
    rgb = np.clip(rgb, 0, 255)
    a = squircle_alpha()
    rgba = np.dstack([rgb, a * 255]).astype(np.uint8)
    return Image.fromarray(rgba).resize((OUT, OUT), Image.LANCZOS)


def new_canvas():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def rot_layer(draw_fn, ang):
    tmp = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    draw_fn(d)
    return tmp.rotate(ang, resample=Image.BICUBIC, center=(C, C))


def star4(cx, cy, ro, ri, rot=-90):
    pts = []
    for i in range(8):
        r = ro if i % 2 == 0 else ri
        a = math.radians(rot + i * 45)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def bezier3(p0, p1, p2, p3, n=70):
    ts = np.linspace(0, 1, n)
    out = []
    for t in ts:
        mt = 1 - t
        x = mt ** 3 * p0[0] + 3 * mt ** 2 * t * p1[0] + 3 * mt * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = mt ** 3 * p0[1] + 3 * mt ** 2 * t * p1[1] + 3 * mt * t ** 2 * p2[1] + t ** 3 * p3[1]
        out.append((x, y))
    return out


def teardrop(cx, tip_y, cy, r):
    """泪滴形多边形：顶尖 + 两条贝塞尔肩 + 下半圆弧。"""
    L = (cx - 0.866 * r, cy - 0.5 * r)
    Rt = (cx + 0.866 * r, cy - 0.5 * r)
    left = bezier3((cx, tip_y), (cx - 0.10 * r, tip_y + 0.62 * (cy - 0.5 * r - tip_y)),
                   (L[0] - 0.05 * r, L[1] - 0.42 * r), L)
    arc = []
    steps = 48
    for i in range(steps + 1):
        th = math.radians(210 - i * (240 / steps))  # 210° → -30°，经过底部
        arc.append((cx + r * math.cos(th), cy + r * math.sin(th)))
    right = bezier3(Rt, (Rt[0] + 0.05 * r, Rt[1] - 0.42 * r),
                    (cx + 0.10 * r, tip_y + 0.62 * (cy - 0.5 * r - tip_y)), (cx, tip_y))
    return left + arc + right


# ================================================================ 墨夜世界
def r2_01_neon_core():
    """01 墨夜纯核 —— 近黑底 + 单颗过曝发光核 + 地平余晖，无环无粒子。"""
    bg = vgrad(hx("#0A0F1E"), hx("#161D36"))
    bg = radial_add(bg, C, C + 30, 340, hx("#1E3A8A"), 0.25, 2.5)
    bg = radial_add(bg, C, C, 130, hx("#7DF3FF"), 0.55, 2.0)
    bg = radial_add(bg, C, C, 62, hx("#FFFFFF"), 1.0, 1.6)
    bg = radial_add(bg, C, C, 26, hx("#FFFFFF"), 1.2, 1.2)
    # 地平余晖（底部一条被压扁的暖青光）
    band = np.exp(-((YY - (C + 320)) ** 2) / (2 * 26 ** 2)) * 0.35
    bg = bg + hx("#38E0D0")[None, None, :] * band[..., None] * np.clip(1 - np.abs(XX - C) / 380, 0, 1)[..., None]
    rng = random.Random(3)
    for _ in range(7):  # 微星
        x, y = rng.uniform(80, S - 80), rng.uniform(80, S - 80)
        if math.hypot(x - C, y - C) < 210:
            continue
        bg = radial_add(bg, x, y, 9, hx("#BFE9FF"), 0.30, 2.2)
    return finish(vignette(grain(bg)))


def r2_02_aurora_ribbon():
    """02 极光带 —— 深靛底上一条紫→青→薄荷的流动色带（ metaball 有机形）。"""
    bg = vgrad(hx("#111331"), hx("#1A1D42"))
    field = np.zeros((S, S))
    for (fx, fy, fr, fw) in ((0.36, 0.26, 230, 1.0), (0.58, 0.46, 260, 0.95),
                             (0.40, 0.66, 240, 0.9), (0.66, 0.30, 200, 0.7)):
        field += fw * np.exp(-(((XX - fx * S) ** 2 + (YY - fy * S) ** 2) / (2 * fr ** 2)))
    m = np.clip((field - 0.28) / 0.30, 0, 1)
    m = m * m * (3 - 2 * m)  # smoothstep
    m = ndimage.gaussian_filter(m, 6)
    top, mid, bot = hx("#8B5CF6"), hx("#22D3EE"), hx("#2DD4BF")
    ty = np.clip(YY / S, 0, 1)[..., None]
    col = np.where(ty < 0.5, top * (1 - ty * 2) + mid * (ty * 2),
                   mid * (1 - (ty - 0.5) * 2) + bot * ((ty - 0.5) * 2))
    out = 1 - (1 - bg / 255) * (1 - (col / 255) * (m * 0.92)[..., None])
    out = out * 255
    return finish(vignette(grain(out)))


def r2_03_aperture():
    """03 光圈 —— 六片弧叶围成虹膜，中心一点柔光，冷峻机械感。"""
    bg = vgrad(hx("#0D1226"), hx("#131A33"))
    bg = radial_add(bg, C, C, 150, hx("#22D3EE"), 0.16, 2.0)
    glow = Image.new("L", (S, S), 0)
    gd = ImageDraw.Draw(glow)
    c0, c1 = hx("#67E8F9"), hx("#8B5CF6")
    for k in range(6):
        t = k / 5
        col = tuple(int(v) for v in (c0 * (1 - t) + c1 * t))
        a0, a1 = k * 60 + 9, k * 60 + 51
        gd.arc([C - 258, C - 258, C + 258, C + 258], a0, a1, fill=255, width=24)
    glow_np = ndimage.gaussian_filter(np.array(glow).astype(np.float64) / 255, 16)
    tint = np.zeros((S, S, 3))
    ang = (np.arctan2(YY - C, XX - C) + math.pi) / (2 * math.pi)
    tint = np.where(ang[..., None] < 0.5, c0 * (1 - ang * 2)[..., None] + c1 * (ang * 2)[..., None],
                    c1 * (1 - (ang - 0.5) * 2)[..., None] + c0 * ((ang - 0.5) * 2)[..., None])
    bg = bg + tint * glow_np[..., None] * 0.55
    # 清晰主弧
    img, d = new_canvas()
    for k in range(6):
        t = k / 5
        col = tuple(int(v) for v in np.clip(c0 * (1 - t) + c1 * t, 0, 255)) + (255,)
        d.arc([C - 258, C - 258, C + 258, C + 258], k * 60 + 9, k * 60 + 51, fill=col, width=24)
    bg = radial_add(bg, C, C, 55, hx("#E0F7FF"), 0.9, 1.8)
    bg = radial_add(bg, C, C, 20, hx("#FFFFFF"), 1.1, 1.4)
    return finish(vignette(grain(bg)))


def r2_04_crescent():
    """04 月弦 —— 暖白月牙 + 两粒小星，深夜书写的意象。"""
    bg = vgrad(hx("#101733"), hx("#1B2450"))
    glow = np.zeros((S, S))
    r = 215
    mask = (np.hypot(XX - C, YY - C) < r) & (np.hypot(XX - (C + 88), YY - (C - 26)) > r * 0.96)
    glow = ndimage.gaussian_filter(mask.astype(np.float64), 22)
    moon = hx("#F3ECD8")
    bg = bg + moon[None, None, :] * glow[..., None] * 0.35
    bg = np.where(mask[..., None], moon[None, None, :] * np.ones_like(bg), bg)
    for (sx, sy, ss, sb) in ((C + 250, C - 260, 26, 0.95), (C + 320, C - 140, 16, 0.6), (C + 180, C - 330, 12, 0.5)):
        bg = radial_add(bg, sx, sy, ss * 2.4, hx("#FFF6D8"), sb * 0.3, 2)
        bg = radial_add(bg, sx, sy, ss * 0.9, hx("#FFFDF2"), sb, 1.5)
    bg = radial_add(bg, C - 40, C, r * 2.6, hx("#33406F"), 0.18, 2)
    return finish(vignette(grain(bg)))


# ================================================================ 高饱和渐变世界
def r2_05_gradient_spark():
    """05 渐变星闪 —— 靛→紫→粉对角渐变底 + 白色四芒星，2026 AI App 语言。"""
    bg = dgrad135(hx("#4F46E5"), hx("#9333EA"), hx("#EC4899"))
    glow = np.zeros((S, S))
    pts = star4(C, C, 250, 92)
    m = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(m)
    md.polygon(pts, fill=255)
    glow = ndimage.gaussian_filter(np.array(m).astype(np.float64) / 255, 30)
    bg = bg + hx("#F5F3FF")[None, None, :] * glow[..., None] * 0.55
    img, d = new_canvas()
    d.polygon(pts, fill=(255, 255, 255, 255))
    arr = np.array(img).astype(np.float64)
    out = arr[..., :3] * (arr[..., 3:4] / 255) + bg * (1 - arr[..., 3:4] / 255)
    return finish(out)


def r2_06_sunset_disc():
    """06 落日 —— 暖渐变天空 + 半轮白日 + 地平线，极简海报。"""
    bg = vgrad3(hx("#FF9E6D"), hx("#E85D8A"), hx("#5B3AA6"))
    img, d = new_canvas()
    d.ellipse([C - 190, 280, C + 190, 660], fill=(255, 252, 246, 255))
    arr = np.array(img).astype(np.float64)[:, :, :3]
    out = np.where((YY < 560)[..., None], arr, bg)
    line = np.exp(-((YY - 560) ** 2) / (2 * 5 ** 2)) * np.clip(1 - np.abs(XX - C) / 330, 0, 1)
    out = out + hx("#FFF6EC")[None, None, :] * line[..., None] * 0.9
    refl = np.exp(-((YY - 620) ** 2) / (2 * 26 ** 2)) * np.clip(1 - np.abs(XX - C) / 110, 0, 1)
    out = out + hx("#FFD9C9")[None, None, :] * refl[..., None] * 0.35
    return finish(grain(out))


def r2_07_gradient_mesh():
    """07 氛围网格 —— 多点径向渐变互融 + 颗粒，Raycast 式氛围底。"""
    bg = np.full((S, S, 3), hx("#1E1B4B"))
    bg = radial_add(bg, 0.30 * S, 0.26 * S, 620, hx("#7C3AED"), 0.75, 1.6)
    bg = radial_add(bg, 0.74 * S, 0.34 * S, 560, hx("#06B6D4"), 0.55, 1.7)
    bg = radial_add(bg, 0.46 * S, 0.86 * S, 600, hx("#DB2777"), 0.5, 1.6)
    bg = ndimage.gaussian_filter(bg, (60, 60, 0))
    ring = np.exp(-((np.hypot(XX - C, YY - C) - 300) ** 2) / (2 * 4 ** 2)) * 0.10
    bg = bg + hx("#E0E7FF")[None, None, :] * ring[..., None]
    return finish(vignette(grain(bg, 3.0), 0.42))


# ================================================================ 暖纸日记世界
PAPER = hx("#FAF5EC")
INK = hx("#2B3A67")


def paper_bg():
    return grain(vgrad(hx("#FCF8F0"), hx("#F3ECDD")), 1.6)


def r2_08_ink_drop():
    """08 墨滴 —— 暖纸底 + 靛蓝墨滴 + 两圈涟漪，日记落笔。"""
    bg = paper_bg()
    img, d = new_canvas()
    pts = teardrop(C, 300, 620, 195)
    d.polygon(pts, fill=tuple(int(v) for v in INK) + (255,))
    for rr, alpha in ((250, 150), (330, 85)):
        d.arc([C - rr, 705 - rr * 0.62, C + rr, 705 + rr * 0.62], 15, 165,
              fill=tuple(int(v) for v in INK) + (alpha,), width=9)
    arr = np.array(img).astype(np.float64)
    a = arr[..., 3:4] / 255
    out = arr[..., :3] * a + bg * (1 - a)
    return finish(out)


def r2_09_nib_swoosh():
    """09 笔锋 —— 一笔带粗细变化的墨色 S 弧 + 收笔圆点。"""
    bg = paper_bg()
    p0, p1, p2, p3 = (300, 690), (430, 250), (640, 800), (770, 390)
    curve = bezier3(p0, p1, p2, p3, 90)
    left, right = [], []
    for i, (x, y) in enumerate(curve):
        t = i / (len(curve) - 1)
        if i < len(curve) - 1:
            nx, ny = curve[i + 1][0] - x, curve[i + 1][1] - y
        else:
            nx, ny = x - curve[i - 1][0], y - curve[i - 1][1]
        ln = math.hypot(nx, ny) + 1e-9
        nx, ny = -ny / ln, nx / ln
        w = 9 + 46 * (1 - t) ** 1.4
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    img, d = new_canvas()
    d.polygon(left + right[::-1], fill=tuple(int(v) for v in INK) + (255,))
    d.ellipse([p3[0] - 27, p3[1] - 27, p3[0] + 27, p3[1] + 27],
              fill=tuple(int(v) for v in INK) + (255,))
    arr = np.array(img).astype(np.float64)
    a = arr[..., 3:4] / 255
    out = arr[..., :3] * a + bg * (1 - a)
    return finish(out)


def r2_10_stacked_pages():
    """10 叠页 —— 三层错角圆角纸页 + 折角 + 行线，最直白的日记隐喻。"""
    bg = paper_bg()
    img, _d = new_canvas()

    def page(rot, color):
        def fn(d):
            d.rounded_rectangle([312, 262, 712, 762], radius=34, fill=color)
        return rot_layer(fn, rot)

    img.alpha_composite(page(-9, (199, 210, 254, 255)))
    img.alpha_composite(page(5, (165, 180, 252, 255)))
    img.alpha_composite(page(0, (255, 255, 255, 255)))
    d = ImageDraw.Draw(img)
    d.polygon([(636, 262), (712, 338), (636, 338)], fill=(224, 231, 255, 255))  # 折角
    for i, w in enumerate((285, 230, 160)):
        alpha = (235, 200, 140)[i]
        d.rounded_rectangle([370, 400 + i * 74, 370 + w, 428 + i * 74], radius=14,
                            fill=(67, 56, 202, alpha))
    arr = np.array(img).astype(np.float64)
    a = arr[..., 3:4] / 255
    out = arr[..., :3] * a + bg * (1 - a)
    return finish(out)


def r2_11_planet_flat():
    """11 环球扁平 —— 奶油底 + 珊瑚色带纹行星 + 紫色环，插画感。"""
    bg = vgrad(hx("#FFF4D6"), hx("#FFE9B8"))
    img, _d = new_canvas()

    def ring(d):
        d.ellipse([C - 330, C - 120, C + 330, C + 120], outline=(124, 58, 237, 255), width=30)

    def front(d):
        d.arc([C - 330, C - 120, C + 330, C + 120], 0, 180, fill=(124, 58, 237, 255), width=30)

    img.alpha_composite(rot_layer(ring, -18))
    d = ImageDraw.Draw(img)
    d.ellipse([C - 205, C - 205, C + 205, C + 205], fill=(249, 115, 22, 255))
    for i, (yy, hh, col) in enumerate(((C - 60, 34, (253, 186, 116, 255)),
                                       (C + 20, 40, (254, 215, 170, 255)),
                                       (C + 105, 28, (253, 186, 116, 255)))):
        d.rounded_rectangle([C - 190, yy - hh // 2, C + 190, yy + hh // 2], radius=hh // 2, fill=col)
    d.ellipse([C - 205, C - 205, C + 205, C + 205], outline=(234, 88, 12, 255), width=10)
    img.alpha_composite(rot_layer(front, -18))
    arr = np.array(img).astype(np.float64)
    a = arr[..., 3:4] / 255
    out = arr[..., :3] * a + bg * (1 - a)
    return finish(grain(out, 1.2))


# ================================================================ 玻璃 / 深紫世界
def r2_12_glass_drop():
    """12 玻璃水滴 —— 薄荷浅底上一颗通透水滴，双高光 + 底部焦散。"""
    bg = vgrad(hx("#E6FAF7"), hx("#B7EBE4"))
    m = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(m)
    md.polygon(teardrop(C, 290, 610, 200), fill=255)
    mask = np.array(m).astype(np.float64) / 255
    inner = ndimage.gaussian_filter(mask, 3)
    refr = vgrad(hx("#9ADFD6"), hx("#7CCFC5"))  # 折射后偏深的内部底色
    hi1 = ndimage.gaussian_filter(np.exp(-(((XX - (C - 70)) ** 2 + (YY - 470) ** 2) / (2 * 85 ** 2))), 0)
    hi2 = np.exp(-(((XX - (C + 62)) ** 2 + (YY - 560) ** 2) / (2 * 26 ** 2)))
    caus = np.exp(-(((XX - C) ** 2 / (2 * 70 ** 2)) + ((YY - 730) ** 2 / (2 * 24 ** 2))))
    body = refr + hx("#FFFFFF")[None, None, :] * (0.40 * hi1 + 0.65 * hi2 + 0.35 * caus)[..., None]
    rim = np.clip(mask - ndimage.binary_erosion(mask > 0.5, iterations=7).astype(np.float64), 0, 1)
    body = body * (1 - 0.22 * rim)[..., None]
    out = body * inner[..., None] + bg * (1 - inner[..., None])
    shadow = ndimage.gaussian_filter(np.exp(-(((XX - C) ** 2 / (2 * 150 ** 2)) + ((YY - 850) ** 2 / (2 * 30 ** 2)))), 12)
    out = out * (1 - 0.12 * shadow)[..., None]
    return finish(grain(out, 1.4))


def r2_13_wave_lines():
    """13 思绪波 —— 深青底三道发光圆头线，中道最长带亮端，安静流动。"""
    bg = vgrad(hx("#0E7490"), hx("#155E75"))
    glow = Image.new("L", (S, S), 0)
    gd = ImageDraw.Draw(glow)
    lines = ((300, 460, 0.85), (170, 530, 1.0), (360, 600, 0.6))  # (x0, y, 亮度)
    for x0, y, b in lines:
        gd.rounded_rectangle([x0, y - 15, S - x0, y + 15], radius=15, fill=int(255 * b))
    g = ndimage.gaussian_filter(np.array(glow).astype(np.float64) / 255, 22)
    bg = bg + hx("#A5F3FC")[None, None, :] * g[..., None] * 0.55
    img, d = new_canvas()
    for x0, y, b in lines:
        v = int(255 * min(1, b + 0.15))
        d.rounded_rectangle([x0, y - 14, S - x0, y + 14], radius=14, fill=(240, 253, 255, v))
    bg = radial_add(bg, S - 190, 530, 46, hx("#FFFFFF"), 0.9, 1.6)
    arr = np.array(img).astype(np.float64)
    a = arr[..., 3:4] / 255
    out = arr[..., :3] * a + bg * (1 - a)
    return finish(vignette(grain(out)))


def r2_14_deep_star():
    """14 紫夜星 —— 深紫放射底 + 渐变四芒星 + 双卫星珠，魔法感。"""
    d_rad = np.hypot(XX - C, (YY - C) * 1.05) / (S * 0.62)
    t = np.clip(d_rad, 0, 1)[..., None]
    c_in, c_out = hx("#6D28D9"), hx("#312E81")
    bg = c_in * (1 - t) + c_out * t
    pts = star4(C, C, 262, 96)
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    star = np.array(m).astype(np.float64) / 255
    glow = ndimage.gaussian_filter(star, 34)
    star_grad = vgrad(hx("#FFFFFF"), hx("#C4B5FD"))  # 星体自上而下渐变
    bg = bg + hx("#A78BFA")[None, None, :] * glow[..., None] * 0.6
    bg = star_grad * star[..., None] + bg * (1 - star[..., None])
    for (sx, sy, r, b) in ((C - 300, C - 270, 14, 0.9), (C + 280, C + 300, 10, 0.7)):
        bg = radial_add(bg, sx, sy, r * 2.6, hx("#67E8F9"), b * 0.35, 2)
        bg = radial_add(bg, sx, sy, r, hx("#E0FBFF"), b, 1.5)
    return finish(vignette(grain(bg)))


def r2_15_dot_face():
    """15 陪伴脸 —— 暖渐变底 + 白圆脸 + 双点微笑，最直接的陪伴感。"""
    t = np.clip((XX + YY) / (2 * S), 0, 1)[..., None]
    bg = hx("#FFD9C0") * (1 - t) + hx("#F9C7E8") * t
    glow_sh = ndimage.gaussian_filter(np.exp(-(((XX - C) ** 2 + (YY - (C + 50)) ** 2) / (2 * 235 ** 2))), 18)
    bg = bg * (1 - 0.10 * glow_sh)[..., None]
    face = np.hypot(XX - C, YY - C) < 232
    bg = np.where(face[..., None], np.full_like(bg, 255.0), bg)
    d_mask = Image.new("L", (S, S), 0)
    dm = ImageDraw.Draw(d_mask)
    dm.ellipse([C - 90, C - 60, C - 54, C - 24], fill=255)
    dm.ellipse([C + 54, C - 60, C + 90, C - 24], fill=255)
    dm.arc([C - 100, C - 40, C + 100, C + 160], 18, 162, fill=255, width=15)
    feats = np.array(d_mask).astype(np.float64) / 255
    ink = hx("#3D2C4E")
    bg = ink * feats[..., None] + bg * (1 - feats[..., None])
    return finish(grain(bg, 1.6))


def r2_16_pulse_line():
    """16 脉冲 —— 墨底一条横向光脉冲，中段一次心跳，思绪流动。"""
    bg = vgrad(hx("#0B1220"), hx("#131C30"))
    line = Image.new("L", (S, S), 0)
    ld = ImageDraw.Draw(line)
    pts = [(120, C)]
    for x in range(120, 460, 6):
        pts.append((x, C))
    pts += [(460, C), (520, C - 150), (585, C + 90), (640, C)]  # 心跳峰谷
    for x in range(640, S - 120, 6):
        pts.append((x, C))
    ld.line(pts, fill=255, width=13, joint="curve")
    g = ndimage.gaussian_filter(np.array(line).astype(np.float64) / 255, 20)
    bg = bg + hx("#22D3EE")[None, None, :] * g[..., None] * 0.75
    core = ndimage.gaussian_filter(np.array(line).astype(np.float64) / 255, 3)
    bg = bg + hx("#E7FBFE")[None, None, :] * core[..., None] * 0.9
    return finish(vignette(grain(bg)))


DIRECTIONS = [
    ("01", "neon-core", r2_01_neon_core, "墨夜纯核"),
    ("02", "aurora-ribbon", r2_02_aurora_ribbon, "极光带"),
    ("03", "aperture", r2_03_aperture, "六弧光圈"),
    ("04", "crescent", r2_04_crescent, "月弦"),
    ("05", "gradient-spark", r2_05_gradient_spark, "渐变星闪"),
    ("06", "sunset-disc", r2_06_sunset_disc, "落日"),
    ("07", "gradient-mesh", r2_07_gradient_mesh, "氛围网格"),
    ("08", "ink-drop", r2_08_ink_drop, "墨滴涟漪"),
    ("09", "nib-swoosh", r2_09_nib_swoosh, "笔锋"),
    ("10", "stacked-pages", r2_10_stacked_pages, "叠页日记"),
    ("11", "planet-flat", r2_11_planet_flat, "环球扁平"),
    ("12", "glass-drop", r2_12_glass_drop, "玻璃水滴"),
    ("13", "wave-lines", r2_13_wave_lines, "思绪波"),
    ("14", "deep-star", r2_14_deep_star, "紫夜星"),
    ("15", "dot-face", r2_15_dot_face, "陪伴脸"),
    ("16", "pulse-line", r2_16_pulse_line, "脉冲"),
]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "icon-redesign", "round2")
    os.makedirs(out, exist_ok=True)
    cells = []
    for num, name, fn, label in DIRECTIONS:
        img = fn()
        img.save(os.path.join(out, f"r2-{num}-{name}.png"))
        cells.append((img, num, label))
        print(f"rendered r2-{num}-{name}")
    gap = 8
    sheet = Image.new("RGB", (4 * OUT + 5 * gap, 4 * OUT + 5 * gap), (128, 128, 128))
    for i, (img, num, label) in enumerate(cells):
        gx = gap + (i % 4) * (OUT + gap)
        gy = gap + (i // 4) * (OUT + gap)
        sheet.paste(img, (gx, gy), img)
        d = ImageDraw.Draw(sheet, "RGBA")
        d.rectangle([gx + 8, gy + 8, gx + 8 + 46, gy + 8 + 22], fill=(20, 24, 30, 210))
        d.text((gx + 14, gy + 12), num, fill=(255, 255, 255, 255))
    sheet.save(os.path.join(out, "r2-sheet.png"))
    q = 64
    qa = Image.new("RGB", (4 * q + 5 * 8, 4 * q + 5 * 8), (255, 0, 255))
    for i, (img, _, _) in enumerate(cells):
        small = img.resize((q, q), Image.LANCZOS)
        qa.paste(small, (8 + (i % 4) * (q + 8), 8 + (i // 4) * (q + 8)), small)
    qa.save(os.path.join(out, "r2-qa-64.png"))
    print("done:", out)


if __name__ == "__main__":
    main()
