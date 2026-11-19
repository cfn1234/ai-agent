# 图标方向草稿：4 个方向 × 512px，拼成 2x2 对比图。
#   A（左上）轨道：一颗白热星 + 一条粗大粒子轨道环
#   B（右上）行星环：干净的光球本体 + 斜跨的粒子环（近亮远暗）
#   C（左下）玻璃光球：Apple 式渐变球体，材质感，无粒子
#   D（右下）弧光：三道断续粒子弧 + 小热核，最抽象
# 设计原则：先保证 64px Dock 尺寸可读（剪影+焦点），再谈细节。

import math
import random
import struct
import zlib

S = 512
RS = S * 0.45
N = 5.0
CX = CY = S / 2

# 冰青白 ramp（加性亮度 → 颜色）
RAMP = [
    (0.00, (6, 9, 15)),
    (0.14, (60, 96, 130)),
    (0.40, (152, 186, 217)),
    (0.68, (212, 240, 252)),
    (0.90, (240, 251, 255)),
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


def bg(x, y):
    t = y / S
    return (7 + 4 * (1 - t), 10 + 5 * (1 - t), 17 + 9 * (1 - t))


def sq_alpha(x, y):
    dx = (x - S / 2) / RS
    dy = (y - S / 2) / RS
    f = abs(dx) ** N + abs(dy) ** N
    a = 0.5 - (f - 1.0) * 6.0
    return max(0.0, min(1.0, a))


class Field:
    """加性亮度场 + 可选底色形状（球体），tone map 后出 RGBA。"""

    def __init__(self):
        self.lum = [0.0] * (S * S)
        self.base = None  # 可选：返回 (r,g,b) 的函数

    def splat(self, x, y, size, bright):
        r = size * 2.0
        x0, x1 = max(0, int(x - r)), min(S, int(x + r) + 1)
        y0, y1 = max(0, int(y - r)), min(S, int(y + r) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        k = -4.0 / (r * r)
        for yy in range(y0, y1):
            dy = yy - y
            base = yy * S
            dy2 = dy * dy
            row = self.lum
            for xx in range(x0, x1):
                dx = xx - x
                d2 = dx * dx + dy2
                if d2 < r * r:
                    row[base + xx] += bright * math.exp(k * d2)

    def to_rgba(self):
        buf = bytearray(S * S * 4)
        i = 0
        for y in range(S):
            for x in range(S):
                if sq_alpha(x, y) <= 0:
                    buf[i + 3] = 0
                    i += 4
                    continue
                L = self.lum[y * S + x]
                v = 1.0 - math.exp(-1.5 * L)
                if v < 0.02:
                    r, g, b = bg(x, y)
                else:
                    r, g, b = ramp(v)
                if self.base:
                    br, bgl, bb = self.base(x, y)
                    if v < 0.35:  # 球体底色 + 亮部叠加
                        w = v / 0.35
                        r = br + (r - br) * w
                        g = bgl + (g - bgl) * w
                        b = bb + (b - bb) * w
                buf[i] = int(r)
                buf[i + 1] = int(g)
                buf[i + 2] = int(b)
                buf[i + 3] = 255
                i += 4
        return buf


def ellipse_pt(cx, cy, rx, ry, ang, t):
    x = rx * math.cos(t)
    y = ry * math.sin(t)
    c, s = math.cos(ang), math.sin(ang)
    return cx + x * c - y * s, cy + x * s + y * c


# ---------------------------------------------------------------- A 轨道
def draft_a(rng):
    f = Field()
    # 星核：小而极亮
    for _ in range(160):
        a = rng.uniform(0, 2 * math.pi)
        rr = S * 0.045 * rng.random() ** 0.7
        f.splat(CX + rr * math.cos(a), CY + rr * math.sin(a),
                rng.uniform(3.5, 6.0), rng.uniform(0.9, 1.7))
    # 轨道环：粗大链珠
    rx, ry, ang = S * 0.335, S * 0.125, math.radians(-22)
    for i in range(150):
        t = i / 150 * 2 * math.pi
        x, y = ellipse_pt(CX, CY, rx, ry, ang, t)
        near = math.sin(t) > 0  # 近侧更亮（伪遮挡）
        f.splat(x, y, 5.5 if near else 4.0, 1.05 if near else 0.38)
    # 环上三颗强调珠
    for t in (0.35, 2.2, 4.4):
        x, y = ellipse_pt(CX, CY, rx, ry, ang, t)
        f.splat(x, y, 7.0, 1.5)
    return f.to_rgba()


# ---------------------------------------------------------------- B 行星环
def draft_b(rng):
    OR = S * 0.185  # 球半径

    def sphere(x, y):
        dx, dy = x - CX, y - (CY - S * 0.008)
        d = math.hypot(dx, dy) / OR
        if d >= 1.0:
            return None
        t = d
        # 高光偏左上：把距离场往高光点加权
        hx, hy = (CX - OR * 0.30) - x, (CY - OR * 0.34) - y
        hl = max(0.0, 1 - math.hypot(hx, hy) / (OR * 0.9))
        core = (30 + 80 * (1 - t)) + 130 * hl * hl
        r = min(255, core + 55)
        g = min(255, core + 15)
        b = min(255, core)
        # 边缘 rim light
        rim = max(0.0, t - 0.82) / 0.18
        r += 26 * rim
        g += 40 * rim
        b += 52 * rim
        return (min(255, r), min(255, g), min(255, b))

    f = Field()
    f.base = lambda x, y: sphere(x, y) or bg(x, y)
    # 环（远侧先撒暗的，近侧后撒亮的——叠加亮度差造伪遮挡）
    rx, ry, ang = S * 0.345, S * 0.135, math.radians(-24)
    for i in range(200):
        t = i / 200 * 2 * math.pi
        x, y = ellipse_pt(CX, CY, rx, ry, ang, t)
        near = math.sin(t) > 0
        inside_sphere = sphere(x, y) is not None
        f.splat(x, y, rng.uniform(3.0, 4.5),
                (0.95 if near else 0.30) * (0.5 if inside_sphere and not near else 1.0))
    return f.to_rgba()


# ---------------------------------------------------------------- C 玻璃光球
def draft_c(rng):
    OR = S * 0.30
    buf = bytearray(S * S * 4)
    i = 0
    for y in range(S):
        for x in range(S):
            cover = sq_alpha(x, y)
            if cover <= 0:
                buf[i + 3] = 0
                i += 4
                continue
            dx, dy = x - CX, y - (CY - S * 0.01)
            d = math.hypot(dx, dy) / OR
            r, g, b = bg(x, y)
            if d < 1.0:
                # 竖向渐变球体：上亮下暗（青蓝系）
                ty = (y - (CY - OR)) / (2 * OR)
                t = 0.5 * d + 0.5 * ty
                r = 60 + 150 * (1 - t) ** 1.6
                g = 110 + 130 * (1 - t) ** 1.4
                b = 160 + 95 * (1 - t) ** 1.2
                # 左上柔高光
                hx, hy = (CX - OR * 0.38) - x, (CY - OR * 0.42) - y
                hl = max(0.0, 1 - math.hypot(hx, hy) / (OR * 0.75))
                r += 120 * hl ** 2.2
                g += 130 * hl ** 2.2
                b += 120 * hl ** 2.2
                # 边缘 rim + 外圈微暗
                rim = max(0.0, d - 0.74) / 0.26
                r = r * (1 - 0.42 * rim ** 1.5) + 120 * rim ** 6
                g = g * (1 - 0.40 * rim ** 1.5) + 170 * rim ** 6
                b = b * (1 - 0.34 * rim ** 1.5) + 210 * rim ** 6
            elif d < 1.55:
                # 落地辉光
                gl = (1 - (d - 1.0) / 0.55) ** 2.2
                r += 26 * gl
                g += 58 * gl
                b += 92 * gl
            buf[i] = int(max(0, min(255, r)))
            buf[i + 1] = int(max(0, min(255, g)))
            buf[i + 2] = int(max(0, min(255, b)))
            buf[i + 3] = int(cover * 255)
            i += 4
    return buf


# ---------------------------------------------------------------- D 弧光
def draft_d(rng):
    f = Field()
    # 小热核
    for _ in range(90):
        a = rng.uniform(0, 2 * math.pi)
        rr = S * 0.035 * rng.random() ** 0.7
        f.splat(CX + rr * math.cos(a), CY + rr * math.sin(a),
                rng.uniform(3.0, 5.0), rng.uniform(0.9, 1.6))
    # 三道断续弧：不同半径/倾角，粗珠
    for rr_, ryk, ang, seg in (
        (0.42, 0.34, math.radians(30), ((0.15, 2.4), (3.2, 5.6))),
        (0.52, 0.44, math.radians(-40), ((1.8, 4.4),)),
        (0.60, 0.28, math.radians(8), ((2.6, 4.9), (5.6, 6.9))),
    ):
        rx, ry = S * rr_, S * rr_ * ryk
        for t0, t1 in seg:
            n = int((t1 - t0) * 26)
            for i in range(n):
                t = t0 + (t1 - t0) * i / max(1, n - 1)
                x, y = ellipse_pt(CX, CY, rx, ry, ang, t)
                fade = math.sin(math.pi * i / max(1, n - 1)) ** 0.5
                f.splat(x, y, rng.uniform(3.5, 5.5), 0.85 * fade + rng.uniform(-0.1, 0.1))
    return f.to_rgba()


# ---------------------------------------------------------------- 拼图
def paste(sheet, img, ox, oy):
    stride = S * 4
    for y in range(S):
        si = ((oy + y) * 2 * S + ox) * 4
        sheet[si:si + stride] = img[y * stride:(y + 1) * stride]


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


if __name__ == "__main__":
    import os
    rng = random.Random(23)
    a = draft_a(random.Random(1))
    b = draft_b(random.Random(2))
    c = draft_c(None)
    d = draft_d(random.Random(4))
    sheet = bytearray((2 * S) * (2 * S) * 4)  # 深灰衬底
    for i in range(0, len(sheet), 4):
        sheet[i] = 26
        sheet[i + 1] = 30
        sheet[i + 2] = 36
        sheet[i + 3] = 255
    paste(sheet, a, 0, 0)
    paste(sheet, b, S, 0)
    paste(sheet, c, 0, S)
    paste(sheet, d, S, S)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon-drafts.png")
    write_png(out, 2 * S, 2 * S, sheet)
    print(f"written: {out}")
