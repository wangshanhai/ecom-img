# -*- coding: utf-8 -*-
"""
端到端测试：生成合成商品图 → 跑完整流水线（含抠图）→ 校验输出。

    .venv\\Scripts\\python tests\\e2e_test.py
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import JobConfig, setup_model_home  # noqa: E402

setup_model_home()

from PIL import Image, ImageDraw  # noqa: E402

from core.pipeline import Pipeline, Reporter  # noqa: E402

WORK = ROOT / "tests" / "_e2e"
SRC = WORK / "src"
DST = WORK / "dst"


def make_product(path: Path, color: tuple[int, int, int], w=1200, h=900):
    """画一个"商品"：米色背景 + 彩色圆角矩形主体。"""
    img = Image.new("RGB", (w, h), (232, 226, 214))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([w * 0.25, h * 0.2, w * 0.75, h * 0.8], radius=40, fill=color)
    d.ellipse([w * 0.4, h * 0.35, w * 0.6, h * 0.55], fill=(250, 250, 250))
    img.save(path, quality=95)


class ConsoleReporter(Reporter):
    def __init__(self):
        self.logs = []

    def log(self, msg: str) -> None:
        self.logs.append(msg)
        print("   " + msg, flush=True)

    def progress(self, done, total, current):
        pass


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    SRC.mkdir(parents=True)
    DST.mkdir(parents=True)

    colors = [(196, 84, 64), (52, 92, 148), (86, 140, 90),
              (172, 128, 44), (128, 78, 140)]
    for i, c in enumerate(colors, 1):
        make_product(SRC / f"商品{i:02d}.jpg", c)
    print(f"已生成 {len(colors)} 张测试图 -> {SRC}")

    cfg = JobConfig(
        src_dir=str(SRC), dst_dir=str(DST),
        matting=True, model="isnet-general-use",
        bg="#FFFFFF",
        platforms=["taobao", "pdd"],
        format="jpg", quality=92,
        rename="{name}_{platform}",
        watermark_text="测试水印",
        workers=4,
    )

    print("开始处理（首次运行需加载模型，请稍候）…")
    t0 = time.time()
    stats = Pipeline(cfg, ConsoleReporter()).run()
    cost = time.time() - t0

    files = sorted(DST.glob("*.jpg"))
    print()
    print(f"耗时 {cost:.1f}s   成功 {stats['ok']}   失败 {stats['fail']}   "
          f"产出 {stats['outputs']} 个文件")

    fails = []
    expect = len(colors) * 2
    if stats["fail"]:
        fails.append(f"有 {stats['fail']} 张失败")
    if len(files) != expect:
        fails.append(f"产出数量应为 {expect}，实际 {len(files)}")

    # 校验尺寸
    from core.config import load_specs
    specs = load_specs()
    for f in files[:4] + files[-4:]:
        plat = "taobao" if "_taobao" in f.name else ("pdd" if "_pdd" in f.name else None)
        if not plat:
            fails.append(f"{f.name} 命名不符合模板")
            continue
        want = tuple(specs[plat]["size"])
        with Image.open(f) as im:
            if im.size != want:
                fails.append(f"{f.name} 尺寸 {im.size} != {want}")
            if im.mode != "RGB":
                fails.append(f"{f.name} 模式 {im.mode} 应为 RGB")

    print()
    print("输出样例：")
    for f in files[:6]:
        with Image.open(f) as im:
            print(f"   {f.name:<34} {im.size} {im.mode} {f.stat().st_size/1024:.0f}KB")

    print()
    if fails:
        print("未通过：")
        for x in fails:
            print("  -", x)
        return 1
    print("端到端测试全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
