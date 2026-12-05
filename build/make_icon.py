# -*- coding: utf-8 -*-
"""由 line_graph_icon-512x512.png 生成多尺寸 .ico（含窗口/任务栏图标）。

原图为黑色折线字形 + 透明底，直接用于深色任务栏几乎不可见。
这里保留同一字形（用原图 alpha 作遮罩），着色为品牌金 #c9a227，
底衬深色圆角方块 + 细描边，导出 16~256 多尺寸 ico。

用法：python build/make_icon.py
产物：data/app.ico（打包用 + 运行时窗口图标）、build/icon_512.png（预览）
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "line_graph_icon-512x512.png")
OUT_ICO = os.path.join(ROOT, "data", "app.ico")
OUT_PNG = os.path.join(HERE, "icon_512.png")

MASTER = 512
BG_TOP = (34, 44, 58)        # #222c3a
BG_BOT = (16, 21, 28)        # #10151c
RING = (91, 112, 147)        # #5b7093
GOLD_TOP = (240, 205, 106)   # #f0cd6a
GOLD_BOT = (185, 144, 32)    # #b99020
SIZES = [256, 128, 64, 48, 32, 24, 16]


def rounded_mask(size: int, radius: int) -> Image.Image:
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return m


def vgrad(size: int, c_top, c_bot) -> Image.Image:
    g = Image.new("RGB", (1, size))
    px = g.load()
    for y in range(size):
        t = y / max(1, size - 1)
        px[0, y] = (
            round(c_top[0] + (c_bot[0] - c_top[0]) * t),
            round(c_top[1] + (c_bot[1] - c_top[1]) * t),
            round(c_top[2] + (c_bot[2] - c_top[2]) * t),
        )
    return g.resize((size, size), Image.BILINEAR)


def build_master() -> Image.Image:
    glyph = Image.open(SRC).convert("RGBA")
    alpha = glyph.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        print("源图没有可见像素：%s" % SRC)
        sys.exit(2)
    glyph = glyph.crop(bbox)
    alpha = glyph.getchannel("A")

    # 底衬：圆角方块 + 垂直渐变 + 内描边
    radius = round(MASTER * 0.215)
    tile = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    body = vgrad(MASTER, BG_TOP, BG_BOT).convert("RGBA")
    body.putalpha(rounded_mask(MASTER, radius))
    tile.alpha_composite(body)

    ring = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    d = ImageDraw.Draw(ring)
    d.rounded_rectangle([2, 2, MASTER - 3, MASTER - 3], radius=radius,
                        outline=RING + (210,), width=max(2, MASTER // 128))
    tile.alpha_composite(ring)

    # 字形：等比缩放到 66% 边长，用金色渐变填充原 alpha
    span = round(MASTER * 0.66)
    w, h = alpha.size
    scale = min(span / w, span / h)
    gw, gh = max(1, round(w * scale)), max(1, round(h * scale))
    a = alpha.resize((gw, gh), Image.LANCZOS)

    gold = vgrad(gh, GOLD_TOP, GOLD_BOT).convert("RGBA").resize((gw, gh), Image.BILINEAR)
    gold.putalpha(a)

    # 轻微外发光，让小尺寸下也能从深底里透出来
    glow_a = a.filter(ImageFilter.GaussianBlur(max(1, MASTER // 96)))
    glow = Image.new("RGBA", (gw + MASTER // 12 * 2, gh + MASTER // 12 * 2), (0, 0, 0, 0))
    pad = MASTER // 12
    glow.paste(Image.new("RGBA", (gw, gh), (201, 162, 39, 150)), (pad, pad), glow_a)
    tile.alpha_composite(glow, ((MASTER - glow.width) // 2, (MASTER - glow.height) // 2))

    tile.alpha_composite(gold, ((MASTER - gw) // 2, (MASTER - gh) // 2))
    return tile


def main() -> int:
    if not os.path.isfile(SRC):
        print("缺少源图：%s" % SRC)
        return 2
    master = build_master()
    master.save(OUT_PNG)
    master.save(OUT_ICO, format="ICO", sizes=[(s, s) for s in SIZES])
    print("产物：%s（%.1f KB）" % (OUT_ICO, os.path.getsize(OUT_ICO) / 1024.0))
    print("产物：%s" % OUT_PNG)
    return 0


if __name__ == "__main__":
    sys.exit(main())
