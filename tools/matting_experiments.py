# -*- coding: utf-8 -*-
"""
抠图参数对照实验：找出最适合"复杂背景 + 细结构（辐条/风挡）"的组合。

    .venv\\Scripts\\python.exe tools\\matting_experiments.py <图片> <输出目录>

对比方案：
  A 基线          remove(img, session)
  B 方形补边      pad 成正方形再抠，保持长宽比不失真
  C 补边+后处理   B + post_process_mask（形态学清理）
  D 纯后处理      A + post_process_mask
  E 补边+软边     B + alpha_matting（pymatting，慢但边缘更柔）
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import setup_model_home  # noqa: E402

setup_model_home()

from PIL import Image  # noqa: E402


def pad_square(im: Image.Image, fill=(255, 255, 255)) -> tuple[Image.Image, tuple]:
    w, h = im.size
    s = max(w, h)
    canvas = Image.new("RGB", (s, s), fill)
    ox, oy = (s - w) // 2, (s - h) // 2
    canvas.paste(im, (ox, oy))
    return canvas, (ox, oy, w, h)


def on_white(rgba: Image.Image) -> Image.Image:
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[-1])
    return bg


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    src = Path(sys.argv[1])
    out = Path(sys.argv[2])
    model = sys.argv[3] if len(sys.argv) > 3 else "isnet-general-use"
    out.mkdir(parents=True, exist_ok=True)

    from rembg import new_session, remove

    print(f"模型: {model}")
    sess = new_session(model)
    im = Image.open(src).convert("RGB")
    print(f"原图: {im.size}")

    results: dict[str, Image.Image] = {}
    timings: dict[str, float] = {}

    def run(name, fn):
        t0 = time.time()
        try:
            r = fn()
            results[name] = on_white(r) if r.mode == "RGBA" else r
            timings[name] = time.time() - t0
            results[name].save(out / f"{name}.png")
            print(f"  {name:<22} 完成 {timings[name]:.1f}s")
        except Exception as e:
            print(f"  {name:<22} 失败 {type(e).__name__}: {e}")

    # A 基线
    run("A_baseline", lambda: remove(im, session=sess))

    # B 方形补边
    def b():
        sq, box = pad_square(im)
        r = remove(sq, session=sess)
        ox, oy, w, h = box
        return r.crop((ox, oy, ox + w, oy + h))
    run("B_pad_square", b)

    # C 补边 + 后处理
    def c():
        sq, box = pad_square(im)
        r = remove(sq, session=sess, post_process_mask=True)
        ox, oy, w, h = box
        return r.crop((ox, oy, ox + w, oy + h))
    run("C_pad_post", c)

    # D 纯后处理
    run("D_post_only", lambda: remove(im, session=sess, post_process_mask=True))

    # E 补边 + 软边（alpha matting，较慢）
    def e():
        sq, box = pad_square(im)
        r = remove(sq, session=sess, alpha_matting=True,
                   alpha_matting_foreground_threshold=240,
                   alpha_matting_background_threshold=15,
                   alpha_matting_erode_size=8)
        ox, oy, w, h = box
        return r.crop((ox, oy, ox + w, oy + h))
    run("E_pad_alpha", e)

    # 拼一张对比图（缩到宽 420 一张，2 列）
    names = sorted(results)
    if not names:
        print("无结果")
        return 1
    tw = 420
    thumbs = []
    for n in names:
        im2 = results[n].copy()
        th = int(im2.height * tw / im2.width)
        thumbs.append((n, im2.resize((tw, th), Image.LANCZOS)))
    max_h = max(t.height for _, t in thumbs) + 26
    cols = 2
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (tw * cols + 10, max_h * rows + 10), (245, 245, 245))
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for i, (n, t) in enumerate(thumbs):
        cx = (i % cols) * (tw + 5) + 5
        cy = (i // cols) * max_h + 22
        sheet.paste(t, (cx, cy))
        d.text((cx + 4, cy - 16), f"{n}  {timings.get(n, 0):.1f}s", fill=(0, 0, 0))
    sheet.save(out / "_compare.png")
    print(f"\n对比图: {out / '_compare.png'}")
    print("各方案尺寸:", {n: results[n].size for n in names})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
