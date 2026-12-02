# -*- coding: utf-8 -*-
"""局部放大对比：把几个方案的同一区域放大，拼成一张图。"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from PIL import Image, ImageDraw

OUT = Path(sys.argv[1])
NAMES = sys.argv[2].split(",") if len(sys.argv) > 2 else [
    "B_pad_square", "C_pad_post", "E_pad_alpha"]
REGIONS = {
    "后轮辐条": (60, 880, 470, 1330),
    "前轮辐条": (720, 900, 1130, 1350),
    "车座尾部": (120, 700, 620, 1000),
}

tiles = []
for rname, box in REGIONS.items():
    for n in NAMES:
        p = OUT / f"{n}.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").crop(box)
        im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
        tiles.append((f"{rname} | {n}", im))

if not tiles:
    print("没有可对比的图")
    raise SystemExit(1)

tw = 380
cols = len(NAMES)
rows = len(REGIONS)
cells = []
for label, im in tiles:
    th = int(im.height * tw / im.width)
    cells.append((label, im.resize((tw, th), Image.LANCZOS)))

cell_h = max(c.height for _, c in cells) + 24
sheet = Image.new("RGB", (tw * cols + 8, cell_h * rows + 8), (240, 240, 240))
d = ImageDraw.Draw(sheet)
for i, (label, c) in enumerate(cells):
    cx = (i % cols) * tw + 4
    cy = (i // cols) * cell_h + 20
    sheet.paste(c, (cx, cy))
    d.text((cx + 3, cy - 14), label, fill=(0, 0, 0))

out = OUT / "_zoom_compare.png"
sheet.save(out)
print("对比图:", out, sheet.size)
