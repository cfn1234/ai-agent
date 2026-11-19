# app 图标定稿 · 08 墨滴涟漪（round2 用户选定方向）
#   几何与选中草稿一致，只做收尾：2x 超采样、纸面细颗粒、墨面微高光、
#   暖色软投影、涟漪描边细化。输出 desktop/app-icon.png（1024）+
#   icon-preview.png（1024/256/64 对比）。
# 依赖 numpy + Pillow + scipy（oil-icon venv）：
#   ~/.agents/skills/oil-icon/.venv/bin/python3 desktop/icon_redesign_final.py

import math
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

S = 1024          # 输出尺寸
SS = 2            # 超采样
W = S * SS        # 渲染尺寸 2048
RNG = np.random.default_rng(11)


def hx(s):
    return np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)


PAPER_TOP = hx("#FCF8F0")
PAPER_BOT = hx("#F3ECDD")
INK = hx("#26345E")            # 比草稿略深一档，墨更沉

YY, XX = np.mgrid[0:W, 0:W].astype(np.float64)


def bezier3(p0, p1, p2, p3, n=140):
    ts = np.linspace(0, 1, n)
    out = []
    for t in ts:
        mt = 1 - t
        x = mt ** 3 * p0[0] + 3 * mt ** 2 * t * p1[0] + 3 * mt * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = mt ** 3 * p0[1] + 3 * mt ** 2 * t * p1[1] + 3 * mt * t ** 2 * p2[1] + t ** 3 * p3[1]
        out.append((x, y))
    return out


def teardrop(cx, tip_y, cy, r):
    L = (cx - 0.866 * r, cy - 0.5 * r)
    Rt = (cx + 0.866 * r, cy - 0.5 * r)
    left = bezier3((cx, tip_y), (cx - 0.10 * r, tip_y + 0.62 * (cy - 0.5 * r - tip_y)),
                   (L[0] - 0.05 * r, L[1] - 0.42 * r), L)
    arc = []
    steps = 96
    for i in range(steps + 1):
        th = math.radians(210 - i * (240 / steps))
        arc.append((cx + r * math.cos(th), cy + r * math.sin(th)))
    right = bezier3(Rt, (Rt[0] + 0.05 * r, Rt[1] - 0.42 * r),
                    (cx + 0.10 * r, tip_y + 0.62 * (cy - 0.5 * r - tip_y)), (cx, tip_y))
    return left + arc + right


def squircle_alpha(s):
    rs = s * 0.46
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float64)
    dx = (xx - s / 2) / rs
    dy = (yy - s / 2) / rs
    f = np.abs(dx) ** 5 + np.abs(dy) ** 5
    return np.clip(0.5 - (f - 1.0) * 6.0, 0, 1)


def main():
    here = os.path.dirname(os.path.abspath(__file__))

    # ---- 纸底：纵向暖渐变 + 细颗粒 + 极轻暖角聚焦
    t = np.linspace(0, 1, W).reshape(W, 1, 1)
    bg = (PAPER_TOP * (1 - t) + PAPER_BOT * t) * np.ones((1, W, 1))
    d_c = np.hypot(XX - W / 2, YY - W / 2) / (W * 0.75)
    bg *= (1 - 0.025 * np.clip(d_c, 0, 1) ** 2)[..., None]
    bg += RNG.normal(0, 1.05, bg.shape)

    # ---- 墨滴形状（几何 = 选中草稿，2048 空间）
    cx, tip_y, cy, r = W / 2, 300 * SS, 620 * SS, 195 * SS
    m = Image.new("L", (W, W), 0)
    ImageDraw.Draw(m).polygon(teardrop(cx, tip_y, cy, r), fill=255)
    drop = np.array(m).astype(np.float64) / 255
    drop = ndimage.gaussian_filter(drop, 1.5)     # 抗锯齿边
    inner = ndimage.binary_erosion(drop > 0.5, iterations=8).astype(np.float64)

    # ---- 墨面细节：左上柔高光 + 小亮点 + 右下暗缘（克制的立体感）
    hi1 = np.exp(-(((XX - (cx - r * 0.38)) ** 2 + (YY - (cy - r * 0.30)) ** 2) / (2 * (r * 0.62) ** 2)))
    hi2 = np.exp(-(((XX - (cx - r * 0.34)) ** 2 + (YY - (cy - r * 0.36)) ** 2) / (2 * (r * 0.16) ** 2)))
    shade = np.clip((XX + YY - (cx + cy)) / (2.4 * r), 0, 1) ** 1.6
    ink_body = INK[None, None, :] * (1 - 0.16 * shade)[..., None]
    ink_body = ink_body + hx("#EAF0FF")[None, None, :] * (0.07 * hi1 + 0.20 * hi2)[..., None]
    ink_body = np.clip(ink_body, 0, 255)

    # ---- 暖色软投影（墨滴落到纸面）
    sh = np.exp(-(((XX - cx) ** 2 / (2 * (r * 1.05) ** 2)) + ((YY - (cy + r * 0.78)) ** 2 / (2 * (r * 0.30) ** 2))))
    sh = ndimage.gaussian_filter(sh, 26)
    bg *= (1 - 0.09 * sh)[..., None]

    # ---- 合成墨滴
    out = ink_body * drop[..., None] + bg * (1 - drop[..., None])

    # ---- 涟漪两圈（描边细化，端点随距离渐隐）
    for rr, alpha, wdt in ((250 * SS, 140, 10 * SS), (330 * SS, 88, 9 * SS)):
        e_cx, e_cy, e_rx, e_ry = cx, 705 * SS, rr, rr * 0.62
        dist = np.hypot((XX - e_cx) / e_rx, (YY - e_cy) / e_ry)
        ring = np.exp(-((dist - 1.0) ** 2) / (2 * (wdt / e_rx / 3.2) ** 2))
        ang = np.degrees(np.arctan2(YY - e_cy, XX - e_cx))
        fade = np.clip(1 - np.abs(ang - 90) / 95, 0, 1) ** 0.8   # 正下方最实，向两端渐隐
        ring *= fade
        ink = INK[None, None, :] / 255 * (alpha / 255)
        out = out * (1 - ring[..., None] * ink) + INK[None, None, :] * (ring[..., None] * (alpha / 255))

    # ---- squircle 遮罩 + 降采样 + dithering 收尾
    out = np.clip(out, 0, 255)
    dith = ((RNG.random((W, W, 1)) - 0.5) * 0.9)
    out = np.clip(out + dith, 0, 255)
    alpha = squircle_alpha(W)
    rgba = np.dstack([out, alpha * 255]).astype(np.uint8)
    img = Image.fromarray(rgba).resize((S, S), Image.LANCZOS)
    img.save(os.path.join(here, "app-icon.png"))

    # ---- 预览图：1024 / 256 / 64
    i256 = img.resize((256, 256), Image.LANCZOS)
    i64 = img.resize((64, 64), Image.LANCZOS)
    SW, SH = S + 320 + 120, S + 80
    sheet = Image.new("RGB", (SW, SH), (30, 34, 41))
    sheet.paste(img, (40, 40), img)
    sheet.paste(i256, (S + 80, 40), i256)
    sheet.paste(i64, (S + 80 + 96, 340), i64)
    sheet.save(os.path.join(here, "icon-preview.png"))
    print("written: app-icon.png + icon-preview.png")


if __name__ == "__main__":
    main()
