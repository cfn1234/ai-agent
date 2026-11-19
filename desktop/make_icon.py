# 桌面应用图标（定稿方向 B「行星环」）：
#   青蓝渐变光球本体 + 斜跨粒子环（远侧被球体遮挡、近侧带亮段）+ 落地辉光。
# 设计原则：先保证 64px Dock 剪影可读，再放细节。2x 超采样 + tone map + dithering。
# 纯标准库。输出 desktop/app-icon.png（1024）与 icon-preview.png（1024/256/64 对比）。

import math
import random
import struct
import zlib

S = 1024
SS = 2                # 超采样
W = H = S * SS
CX = CY = S / 2
ORB_R = S * 0.195     # 光球半径

# 浅底配色：青蓝渐变底 + 冰青发光球 + 纯白粒子环
# 球面刻意压深一档：白环珠（255+辉光）才能在球面上咬得住
TOP = (246, 251, 254)
MID = (198, 230, 246)
DEEP = (122, 178, 224)
HILITE = (255, 255, 255)
RIM = (108, 168, 216)  # 球底环境反光（背景蓝）

RAMP = [
    (0.00, (58, 116, 172)),
    (0.35, (150, 200, 235)),
    (0.65, (230, 244, 252)),
    (0.92, (250, 253, 255)),
    (1.00, (255, 255, 255)),
]


def ramp(v):
    v = max(0.0, min(1.0, v))
    for i in range(len(RAMP) - 1):
        v0, c0 = RAMP[i]
        v1, c1 = RAMP[i + 1]
        if v <= v1:
            t = 0 if v1 == v0 else (v - v0) / (v1 - v0)
            return tuple(a + (b - a) * t for a, b in zip(c0, c1))
    return RAMP[-1][1]


def lerp3(c0, c1, t):
    return tuple(a + (b - a) * t for a, b in zip(c0, c1))


def bg(x, y):
    # 对角渐变：左上浅青 → 右下饱和蓝
    t = (x + y) / (2 * S)
    return (156 - 82 * t, 205 - 67 * t, 236 - 46 * t)


def sphere_rgb(x, y):
    """球体着色：竖向渐变 + 大柔高光 + 小亮高光 + 边缘暗角 + rim light。d>=1 返回 None。"""
    dx = x - CX
    dy = y - (CY - S * 0.006)
    d = math.hypot(dx, dy) / ORB_R
    if d >= 1.0:
        return None
    ty = (y - (CY - ORB_R)) / (2 * ORB_R)  # 0=顶 1=底
    t = 0.42 * d + 0.58 * ty
    c = lerp3(TOP, MID, t * 2) if t < 0.5 else lerp3(MID, DEEP, (t - 0.5) * 2)
    # 大柔高光（左上，收敛防爆）
    hl = max(0.0, 1 - math.hypot(x - (CX - ORB_R * 0.34), y - (CY - ORB_R * 0.38)) / (ORB_R * 0.85))
    c = lerp3(c, HILITE, 0.35 * hl ** 2.0)
    # 小亮高光
    hl2 = max(0.0, 1 - math.hypot(x - (CX - ORB_R * 0.30), y - (CY - ORB_R * 0.34)) / (ORB_R * 0.30))
    c = lerp3(c, (248, 252, 255), 0.45 * hl2 ** 1.5)
    # 边缘暗角（terminator）+ 底部环境反光 + 外缘深青细描边（浅底可读性）
    dark = max(0.0, (d - 0.90) / 0.10)
    c = tuple(ch * (1 - 0.10 * dark) for ch in c)
    ty2 = max(0.0, (ty - 0.55) / 0.45)
    c = lerp3(c, RIM, 0.30 * ty2 * (0.4 + 0.6 * d))
    edge = max(0.0, (d - 0.94) / 0.06)
    c = lerp3(c, (96, 148, 192), 0.30 * edge)
    return c


def in_orb(x, y):
    return math.hypot(x - CX, y - (CY - S * 0.006)) < ORB_R


# ---------------------------------------------------------------- 粒子环（加性亮度场）
lum = [0.0] * (W * H)


def splat(x, y, size, bright):
    r = size * SS * 1.9
    cx, cy = x * SS, y * SS
    x0, x1 = max(0, int(cx - r)), min(W, int(cx + r) + 1)
    y0, y1 = max(0, int(cy - r)), min(H, int(cy + r) + 1)
    if x0 >= x1 or y0 >= y1:
        return
    k = -4.2 / (r * r)
    for yy in range(y0, y1):
        dy2 = (yy - cy) ** 2
        base = yy * W
        row = lum
        for xx in range(x0, x1):
            d2 = (xx - cx) ** 2 + dy2
            if d2 < r * r:
                row[base + xx] += bright * math.exp(k * d2)


def ellipse_pt(rx, ry, ang, t):
    x = rx * math.cos(t)
    y = ry * math.sin(t)
    c, s = math.cos(ang), math.sin(ang)
    return CX + x * c - y * s, CY + x * s + y * c


rng = random.Random(31)
ANG = math.radians(-24)
RX, RY = S * 0.35, S * 0.135

# 主环：远侧珠若落在球盘内 → 整颗剔除（真遮挡）；近侧正常
for i in range(620):
    t = i / 620 * 2 * math.pi
    x, y = ellipse_pt(RX, RY, ANG, t)
    near = math.sin(t) > 0
    if not near and in_orb(x, y):
        continue
    b = (1.0 if near else 0.34) + rng.uniform(-0.12, 0.12)
    sz = rng.uniform(3.4, 5.8) if near else rng.uniform(2.8, 4.4)
    if near and in_orb(x, y):
        # 压在球面上的近侧珠：轻微收敛，保住球缘切割线
        b *= 0.95
        sz *= 0.95
    splat(x, y, sz, b)
# 近侧两段“亮段”（流环上跑的光）
for t0 in (0.9, 3.9):
    for i in range(26):
        t = t0 + i * 0.028
        x, y = ellipse_pt(RX, RY, ANG, t)
        fade = math.sin(math.pi * i / 26) ** 0.6
        kb, ks = (0.85, 0.9) if in_orb(x, y) else (1.0, 1.0)
        splat(x, y, (5.2 + fade * 1.8) * ks, (0.9 + 0.55 * fade) * kb)
# 副环（卡西尼缝）：更细更暗
RX2, RY2 = RX * 0.86, RY * 0.86
for i in range(260):
    t = i / 260 * 2 * math.pi
    x, y = ellipse_pt(RX2, RY2, ANG, t)
    near = math.sin(t) > 0
    if not near and in_orb(x, y):
        continue
    splat(x, y, rng.uniform(2.2, 3.4), (0.5 if near else 0.18) + rng.uniform(-0.06, 0.06))
# 浅底上的远处微亮珠（替代星屑，保持空间感）
for a, rr, sz, b in (
    (0.7, 0.66, 2.0, 0.35), (2.3, 0.72, 1.4, 0.25), (4.1, 0.62, 2.2, 0.4),
    (5.3, 0.75, 1.2, 0.2),
):
    splat(CX + S * rr * math.cos(a), CY + S * rr * math.sin(a) * 0.9, sz, b)

# ---------------------------------------------------------------- 组装
RS, RN = S * 0.46, 5.0


def squircle_alpha(x, y):
    dx = (x - S / 2) / RS
    dy = (y - S / 2) / RS
    f = abs(dx) ** RN + abs(dy) ** RN
    a = 0.5 - (f - 1.0) * 8.0 * SS
    return max(0.0, min(1.0, a))


def dither(x, y):
    h = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h >> 8) & 0xFF) / 255.0 - 0.5


buf = bytearray(S * S * 4)
i = 0
for y in range(S):
    for x in range(S):
        cover = squircle_alpha(x, y)
        if cover <= 0:
            buf[i + 3] = 0
            i += 4
            continue
        # 2x2 box 亮度
        acc = (lum[(2 * y) * W + 2 * x] + lum[(2 * y) * W + 2 * x + 1]
               + lum[(2 * y + 1) * W + 2 * x] + lum[(2 * y + 1) * W + 2 * x + 1])
        v = 1.0 - math.exp(-1.5 * (acc / 4.0))
        sc = sphere_rgb(x, y)
        if sc is not None:
            if v < 0.24:
                r, g, b = lerp3(sc, ramp(v), v / 0.24)
            else:
                r, g, b = ramp(v)
            d_orb = math.hypot(x - CX, y - (CY - S * 0.006)) / ORB_R
        else:
            r, g, b = bg(x, y)
            d_orb = math.hypot(x - CX, y - (CY - S * 0.006)) / ORB_R
            # 球体亮 halo（收窄：64px 下别把球吃掉）
            if 1.0 < d_orb < 1.35:
                g_ = (1 - (d_orb - 1.0) / 0.35) ** 2.6
                r += 48 * g_
                g += 26 * g_
                b += 10 * g_
            if v >= 0.02:
                rr_, gg_, bb_ = ramp(v)
                r = r + (rr_ - r) * min(1.0, v / 0.12)
                g = g + (gg_ - g) * min(1.0, v / 0.12)
                b = b + (bb_ - b) * min(1.0, v / 0.12)
        d = dither(x, y) * 0.9
        buf[i] = max(0, min(255, int(r + d)))
        buf[i + 1] = max(0, min(255, int(g + d)))
        buf[i + 2] = max(0, min(255, int(b + d)))
        buf[i + 3] = int(cover * 255)
        i += 4


# ---------------------------------------------------------------- PNG / 预览
def write_png(path, w, h, rgba):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    stride = w * 4
    raw = b"".join(b"\x00" + bytes(rgba[k * stride:(k + 1) * stride]) for k in range(h))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def downsample(src, w, h, factor):
    """box 降采样（factor 为 2 的幂最佳）。"""
    dw, dh = w // factor, h // factor
    out = bytearray(dw * dh * 4)
    i = 0
    for y in range(dh):
        for x in range(dw):
            r = g = b = a = 0
            for sy in range(factor):
                base = (y * factor + sy) * w
                for sx in range(factor):
                    j = (base + x * factor + sx) * 4
                    r += src[j]
                    g += src[j + 1]
                    b += src[j + 2]
                    a += src[j + 3]
            n = factor * factor
            out[i] = r // n
            out[i + 1] = g // n
            out[i + 2] = b // n
            out[i + 3] = a // n
            i += 4
    return out, dw, dh


if __name__ == "__main__":
    import os

    here = os.path.dirname(os.path.abspath(__file__))
    write_png(os.path.join(here, "app-icon.png"), S, S, buf)

    img256, w256, h256 = downsample(buf, S, S, 4)
    img64, w64, h64 = downsample(buf, S, S, 16)
    SW, SH = 1024 + 320 + 120, 1024 + 80
    sheet = bytearray(SW * SH * 4)
    for k in range(0, len(sheet), 4):
        sheet[k], sheet[k + 1], sheet[k + 2], sheet[k + 3] = 30, 34, 41, 255

    def paste(src, w, h, ox, oy):
        for y in range(h):
            si = ((oy + y) * SW + ox) * 4
            sheet[si:si + w * 4] = src[y * w * 4:(y + 1) * w * 4]

    paste(buf, S, S, 40, 40)
    paste(img256, w256, h256, 1064, 40)
    paste(img64, w64, h64, 1064 + 128 - 32, 40 + 300)
    write_png(os.path.join(here, "icon-preview.png"), SW, SH, sheet)
    print("written: app-icon.png + icon-preview.png")
