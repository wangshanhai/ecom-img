# -*- coding: utf-8 -*-
"""
蒙版精修实验：干掉"低 alpha 雾状残影"，同时不能伤害半透明风挡。

    .venv\\Scripts\\python.exe tools\\refine_experiments.py <图片> <输出目录>

方案：
  R0 原始        不做精修
  R1 硬阈值      alpha < 96 直接归零
  R2 曲线        alpha 减去 0.30 后重映射（压缩低 alpha 雾）
  R3 最大连通域  以 alpha>=128 的最大连通域为门限，膨胀 6px 保住软边
  R4 雾区清理    只清理"面积大且峰值 alpha 低"的连通块（最精准）
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import setup_model_home  # noqa: E402

setup_model_home()

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scipy import ndimage  # noqa: E402


def set_alpha(rgba: Image.Image, a: np.ndarray) -> Image.Image:
    out = rgba.copy()
    out.putalpha(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    return out


def r1_threshold(rgba, t=96):
    a = np.asarray(rgba.split()[-1]).astype(np.float32)
    a[a < t] = 0
    return set_alpha(rgba, a)


def r2_curve(rgba, t=0.30):
    a = np.asarray(rgba.split()[-1]).astype(np.float32) / 255.0
    a = np.clip((a - t) / (1 - t), 0, 1)
    return set_alpha(rgba, a * 255)


def r3_largest(rgba, min_alpha=128, feather=6):
    a = np.asarray(rgba.split()[-1]).astype(np.float32)
    solid = a >= min_alpha
    lab, n = ndimage.label(solid)
    if n == 0:
        return rgba
    sizes = ndimage.sum(solid, lab, range(1, n + 1))
    biggest = int(np.argmax(sizes)) + 1
    keep = ndimage.binary_dilation(lab == biggest, iterations=feather)
    return set_alpha(rgba, np.where(keep, a, 0))


def r4_fog(rgba, min_area=3000, max_peak=140):
    """清理面积大、但峰值 alpha 很低的连通块（典型就是背景雾）。"""
    a = np.asarray(rgba.split()[-1]).astype(np.float32)
    weak = (a > 8) & (a < max_peak)
    lab, n = ndimage.label(weak)
    if n == 0:
        return rgba
    out = a.copy()
    removed = 0
    for i in range(1, n + 1):
        comp = lab == i
        area = int(comp.sum())
        if area < min_area:
            continue
        peak = float(a[comp].max())
        if peak < max_peak:
            out[comp] = 0
            removed += 1
    print(f"      R4 清理了 {removed} 个雾块")
    return set_alpha(rgba, out)


def on_white(rgba):
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[-1])
    return bg


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    src = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    from rembg import new_session

    from core import steps

    from core.config import model_path
    model = "isnet-general-use"
    print("模型:", model, "存在:", model_path(model).exists())
    sess = new_session(model)

    im = Image.open(src).convert("RGB")
    print("原图:", im.size)
    base = steps.matte(im, sess, pad_square=True, post_process=False)

    variants = {
        "R0_原始": base,
        "R1_硬阈值": r1_threshold(base),
        "R2_曲线": r2_curve(base),
        "R3_最大连通域": r3_largest(base),
        "R4_雾区清理": r4_fog(base),
    }

    for k, v in variants.items():
        on_white(v).save(out / f"{k}.png")
        a = np.asarray(v.split()[-1])
        semi = float(((a > 15) & (a < 240)).sum()) / a.size * 100
        print(f"  {k:<14} 半透明占比 {semi:5.2f}%")

    # 对比：鬼影区 + 风挡区 + 车轮
    regions = [
        ("鬼影区", (180, 640, 560, 940)),
        ("风挡区", (700, 460, 1010, 820)),
        ("后轮区", (60, 880, 470, 1330)),
    ]
    tw = 300
    rows, cols = len(regions), len(variants)
    cells = []
    for rname, box in regions:
        for k in variants:
            im2 = Image.open(out / f"{k}.png").convert("RGB").crop(box)
            cells.append((f"{rname} {k}", im2.resize((tw, int(im2.height * tw / im2.width)), Image.LANCZOS)))
    ch = max(c.height for _, c in cells) + 20
    sheet = Image.new("RGB", (tw * cols + 6, ch * rows + 6), (238, 238, 238))
    d = ImageDraw.Draw(sheet)
    for i, (label, c) in enumerate(cells):
        x = (i % cols) * tw + 3
        y = (i // cols) * ch + 18
        sheet.paste(c, (x, y))
        d.text((x + 2, y - 13), label, fill=(0, 0, 0))
    sheet.save(out / "_compare.png")
    print("\n对比图:", out / "_compare.png", sheet.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
