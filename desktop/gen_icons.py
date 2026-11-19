# 平台图标再生成：由 desktop/app-icon.png（1024）重建 icons/ 全套
#   - PNG 全尺寸（通用 + Windows Square*/StoreLogo + iOS AppIcon-*）
#   - icon.ico（多尺寸）
#   - icon.icns（iconutil）
#   - Android：launcher / round / 自适应 foreground（背景色改纸色）
# 依赖 numpy + Pillow（oil-icon venv）：
#   .venv/bin/python3 desktop/gen_icons.py

import os
import subprocess

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "app-icon.png")
ICONS = os.path.join(HERE, "icons")

ADAPTIVE_BG = "#101A2E"  # android 自适应背景 = 图标底色（脉冲·墨蓝）

PLAIN = {
    "icon.png": 512,
    "32x32.png": 32, "64x64.png": 64, "128x128.png": 128, "128x128@2x.png": 256,
    "Square30x30Logo.png": 30, "Square44x44Logo.png": 44, "Square71x71Logo.png": 71,
    "Square89x89Logo.png": 89, "Square107x107Logo.png": 107, "Square142x142Logo.png": 142,
    "Square150x150Logo.png": 150, "Square284x284Logo.png": 284, "Square310x310Logo.png": 310,
    "StoreLogo.png": 50,
}
IOS = {
    "AppIcon-20x20@1x.png": 20, "AppIcon-20x20@2x.png": 40, "AppIcon-20x20@2x-1.png": 40,
    "AppIcon-20x20@3x.png": 60, "AppIcon-29x29@1x.png": 29, "AppIcon-29x29@2x.png": 58,
    "AppIcon-29x20@2x.png": 58, "AppIcon-29x29@2x-1.png": 58, "AppIcon-29x29@3x.png": 87,
    "AppIcon-40x40@1x.png": 40, "AppIcon-40x40@2x.png": 80, "AppIcon-40x20@2x.png": 80,
    "AppIcon-40x40@2x-1.png": 80, "AppIcon-40x40@3x.png": 120, "AppIcon-60x60@2x.png": 120,
    "AppIcon-60x60@3x.png": 180, "AppIcon-76x76@1x.png": 76, "AppIcon-76x76@2x.png": 152,
    "AppIcon-83.5x83.5@2x.png": 167, "AppIcon-512@2x.png": 1024,
}
ANDROID = {  # density -> px
    "mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192,
}
ANDROID_FG = {  # 前景 108dp
    "mdpi": 108, "hdpi": 162, "xhdpi": 216, "xxhdpi": 324, "xxxhdpi": 432,
}
ICNS_SIZES = [16, 32, 128, 256, 512]  # 每档配 @2x


def save(img, rel):
    p = os.path.join(ICONS, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    img.save(p)
    print("ok", rel)


def circle_crop(img):
    s = img.size
    yy, xx = np.mgrid[0:s[1], 0:s[0]]
    d = np.hypot(xx - s[0] / 2, yy - s[1] / 2) / (min(s) / 2)
    a = np.clip(1.25 - d, 0, 1)  # 1px 软边
    arr = np.array(img).astype(np.float64)
    arr[..., 3] *= a
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def main():
    src = Image.open(SRC).convert("RGBA")
    assert src.size == (1024, 1024)

    for name, sz in PLAIN.items():
        save(src.resize((sz, sz), Image.LANCZOS), name)
    for name, sz in IOS.items():
        save(src.resize((sz, sz), Image.LANCZOS), os.path.join("ios", name))

    # ICO：多尺寸
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    src.save(os.path.join(ICONS, "icon.ico"), sizes=ico_sizes)
    print("ok icon.ico")

    # ICNS：iconset + iconutil
    iconset = os.path.join(ICONS, "icon.iconset")
    os.makedirs(iconset, exist_ok=True)
    for sz in ICNS_SIZES:
        src.resize((sz, sz), Image.LANCZOS).save(os.path.join(iconset, f"icon_{sz}x{sz}.png"))
        src.resize((sz * 2, sz * 2), Image.LANCZOS).save(os.path.join(iconset, f"icon_{sz}x{sz}@2x.png"))
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", os.path.join(ICONS, "icon.icns")], check=True)
    subprocess.run(["rm", "-rf", iconset], check=True)
    print("ok icon.icns")

    # Android：launcher 全出血 / round 圆裁 / foreground 缩到 66% 安全区（透明留边）
    for dpi, sz in ANDROID.items():
        base = src.resize((sz, sz), Image.LANCZOS)
        save(base, os.path.join("android", f"mipmap-{dpi}", "ic_launcher.png"))
        save(circle_crop(base), os.path.join("android", f"mipmap-{dpi}", "ic_launcher_round.png"))
    for dpi, sz in ANDROID_FG.items():
        fg = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        inner = int(sz * 0.66)
        fg.paste(src.resize((inner, inner), Image.LANCZOS), ((sz - inner) // 2, (sz - inner) // 2),
                 src.resize((inner, inner), Image.LANCZOS))
        save(fg, os.path.join("android", f"mipmap-{dpi}", "ic_launcher_foreground.png"))

    bg_xml = os.path.join(ICONS, "android", "values", "ic_launcher_background.xml")
    with open(bg_xml, "w") as f:
        f.write(f'<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
                f'  <color name="ic_launcher_background">{ADAPTIVE_BG}</color>\n</resources>\n')
    print("ok android background =", ADAPTIVE_BG)


if __name__ == "__main__":
    main()
