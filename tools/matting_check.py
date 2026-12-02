# -*- coding: utf-8 -*-
"""
单图抠图诊断工具：输出多张对照图，便于判断抠图质量。

    .venv\\Scripts\\python.exe tools\\matting_check.py <图片路径> <输出目录> [模型名]

产出：
    01_on_white.png      原尺寸 + 纯白底（最终效果）
    02_alpha.png         蒙版本身（白=保留）
    03_on_checker.png    棋盘格背景（看半透明边缘）
    04_zoom_wheel.png    车轮区域放大 2 倍（看辐条）
    05_zoom_front.png    前轮/车头区域放大 2 倍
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

from core.config import setup_model_home, model_path  # noqa: E402

setup_model_home()

from PIL import Image  # noqa: E402


def checker_board(size, cell=16):
    w, h = size
    img = Image.new("RGB", (w, h), (255, 255, 255))
    px = img.load()
    for y in range(h):
        for x in range(w):
            if ((x // cell) + (y // cell)) % 2:
                px[x, y] = (204, 204, 204)
    return img


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    src = Path(sys.argv[1])
    out = Path(sys.argv[2])
    model = sys.argv[3] if len(sys.argv) > 3 else "isnet-general-use"
    out.mkdir(parents=True, exist_ok=True)

    print(f"图片: {src.name}")
    print(f"模型: {model}  (本地: {model_path(model).exists()})")

    from rembg import new_session

    from core import steps

    sess = new_session(model)

    im0 = Image.open(src)
    im0.load()
    print(f"原始尺寸: {im0.size}  模式: {im0.mode}")

    # 走产品实际使用的抠图路径（方形补边；后处理默认关闭以免吃掉半透明物体）
    rgba = steps.matte(im0, sess, pad_square=True, post_process=False)
    if rgba.size != im0.size:
        rgba = rgba.resize(im0.size, Image.LANCZOS)
    print(f"抠图输出: {rgba.size} {rgba.mode}")

    alpha = rgba.split()[-1]

    # 01 白底（原尺寸）
    white = Image.new("RGB", rgba.size, (255, 255, 255))
    white.paste(rgba, mask=alpha)
    white.save(out / "01_on_white.png")

    # 02 蒙版
    alpha.convert("L").save(out / "02_alpha.png")

    # 03 棋盘格
    chk = checker_board(rgba.size)
    chk.paste(rgba, mask=alpha)
    chk.save(out / "03_on_checker.png")

    # 04/05 局部放大
    w, h = rgba.size
    crops = {
        "04_zoom_wheel.png": (0, int(h * 0.55), int(w * 0.45), h),
        "05_zoom_front.png": (int(w * 0.55), int(h * 0.30), w, int(h * 0.95)),
    }
    for name, box in crops.items():
        c = white.crop(box)
        c = c.resize((c.width * 2, c.height * 2), Image.LANCZOS)
        c.save(out / name)

    # 统计
    a = alpha.getdata()
    total = len(a)
    opaque = sum(1 for v in a if v > 240)
    clear = sum(1 for v in a if v < 15)
    semi = total - opaque - clear
    print(f"\n蒙版统计: 不透明 {opaque/total*100:.1f}%  "
          f"全透明 {clear/total*100:.1f}%  半透明 {semi/total*100:.1f}%")

    print(f"\n输出目录: {out}")
    for f in sorted(out.iterdir()):
        with Image.open(f) as im:
            print(f"   {f.name:<22} {im.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
