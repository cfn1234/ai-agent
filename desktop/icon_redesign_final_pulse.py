# app 图标定稿 · 16 脉冲（round2 用户最终选定方向）
#   深墨蓝底 + 一条横向心跳光脉冲：中段一次峰谷，两端渐隐。
#   收尾：2x 超采样、三层辉光（宽晕/中晕/锐芯）、中段加亮、细颗粒、暗角。
#   输出 desktop/app-icon.png（1024）+ icon-preview.png（1024/256/64）。
# 依赖 numpy + Pillow + scipy（oil-icon venv）：
#   .venv/bin/python3 desktop/icon_redesign_final_pulse.py

import math
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

S = 1024          # 输出
SS = 2            # 超采样
W = S * SS        # 渲染 2048
RNG = np.random.default_rng(23)


def hx(s):
    return np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)


BG_TOP = hx("#0B1220")
BG_BOT = hx("#141D33")
CYAN = hx("#22D3EE")
CORE = hx("#E9FCFF")

YY, XX = np.mgrid[0:W, 0:W].astype(np.float64)


def squircle_alpha(s):
    rs = s * 0.46
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float64)
    dx = (xx - s / 2) / rs
    dy = (yy - s / 2) / rs
    f = np.abs(dx) ** 5 + np.abs(dy) ** 5
    return np.clip(0.5 - (f - 1.0) * 6.0, 0, 1)


def pulse_points(y, x0, x1, step):
    """心电线：平—升峰—回落谷—平，贝塞尔过渡。"""
    pts = []
    segs = (
        (x0, 0.44, y),            # 左平段
        (0.44, 0.475, y),         # 缓升
        (0.475, 0.505, None),     # 峰（尖）
        (0.505, 0.545, None),     # 谷
        (0.545, 0.58, y),         # 回升
        (0.58, x1, y),            # 右平段
    )
    peak_top, dip_bot = y - 175 * SS, y + 98 * SS
    for a, b, yy_ in segs:
        xa, xb = a * W, b * W
        n = max(2, int((xb - xa) / step))
        for i in range(n + 1):
            t = i / n
            x = xa + (xb - xa) * t
            if yy_ is not None:
                pts.append((x, yy_))
            elif a < 0.5:  # 峰：缓出尖入
                pts.append((x, y + (peak_top - y) * math.sin(t * math.pi / 2) ** 0.7))
            else:          # 谷：尖出缓入
                pts.append((x, y + (dip_bot - y) * (1 - math.sin(t * math.pi / 2) ** 0.7)))
    return pts


def main():
    here = os.path.dirname(os.path.abspath(__file__))

    # ---- 底：深墨蓝纵向渐变 + 中心一点环境提亮
    t = np.linspace(0, 1, W).reshape(W, 1, 1)
    bg = (BG_TOP * (1 - t) + BG_BOT * t) * np.ones((1, W, 1))
    amb = np.exp(-((np.hypot(XX - W / 2, (YY - W / 2) * 1.6)) ** 2) / (2 * (W * 0.34) ** 2))
    bg = bg + CYAN[None, None, :] * amb[..., None] * 0.06

    # ---- 心电线 mask（宽度随亮度场分层）
    y = int(W * 0.5)
    pts = pulse_points(y, 0.065, 0.935, 4)
    line = Image.new("L", (W, W), 0)
    ImageDraw.Draw(line).line(pts, fill=255, width=int(6.5 * SS), joint="curve")
    line = np.array(line).astype(np.float64) / 255

    # ---- 端点渐隐 + 中段（峰谷附近）加亮
    wx = np.clip((XX - W * 0.065) / (W * 0.085), 0, 1) * np.clip((W * 0.935 - XX) / (W * 0.085), 0, 1)
    wx = wx ** 0.75
    boost = 1.0 + 0.5 * np.exp(-((XX - W * 0.51) ** 2) / (2 * (W * 0.16) ** 2))
    line *= wx * boost
    line = np.clip(line, 0, 1.5)

    # ---- 三层辉光 + 锐芯
    g1 = ndimage.gaussian_filter(line, 44 * SS)
    g2 = ndimage.gaussian_filter(line, 11 * SS)
    g3 = ndimage.gaussian_filter(line, 1.6 * SS)
    bg = bg + CYAN[None, None, :] * g1[..., None] * 0.42
    bg = bg + CYAN[None, None, :] * g2[..., None] * 0.55
    bg = bg + (CORE * 0.72 + CYAN * 0.28)[None, None, :] * g3[..., None] * 0.95

    # ---- 峰尖一点高光 + 底部反射余晖
    bg = bg + CORE[None, None, :] * np.exp(-(((XX - W * 0.475) ** 2 + (YY - (y - 175 * SS)) ** 2) / (2 * (26 * SS) ** 2)))[..., None] * 0.5
    refl = np.exp(-((YY - (y + 300 * SS)) ** 2) / (2 * 26 * SS ** 2)) * np.clip(1 - np.abs(XX - W / 2) / (W * 0.38), 0, 1)
    bg = bg + CYAN[None, None, :] * refl[..., None] * 0.10

    # ---- 颗粒 + 暗角 + squircle
    bg += RNG.normal(0, 1.0, bg.shape)
    d_c = np.hypot(XX - W / 2, YY - W / 2) / (W * 0.75)
    bg *= (1 - 0.30 * np.clip(d_c, 0, 1) ** 2)[..., None]
    dith = (RNG.random((W, W, 1)) - 0.5) * 0.9
    out = np.clip(bg + dith, 0, 255)
    alpha = squircle_alpha(W)
    rgba = np.dstack([out, alpha * 255]).astype(np.uint8)
    img = Image.fromarray(rgba).resize((S, S), Image.LANCZOS)
    img.save(os.path.join(here, "app-icon.png"))

    # ---- 预览：1024 / 256 / 64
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
