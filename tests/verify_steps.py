# -*- coding: utf-8 -*-
"""
不依赖 rembg / yaml / customtkinter 的核心逻辑自检。
只验证 steps.py 的尺寸适配、水印、压缩、命名。
    python tests/verify_steps.py
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

from core import steps

OUT = Path(__file__).resolve().parent / "_out"
OUT.mkdir(exist_ok=True)

fails: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + msg)
    if not cond:
        fails.append(msg)


def make_image(w: int, h: int, color=(200, 120, 80)) -> Image.Image:
    img = Image.new("RGB", (w, h), color)
    # 画个方块，方便肉眼看裁剪是否正确
    for x in range(0, w, 40):
        for y in range(0, h, 40):
            if (x // 40 + y // 40) % 2 == 0:
                img.paste((40, 60, 90), (x, y, min(x + 40, w), min(y + 40, h)))
    return img


print("=== 1. hex_to_rgb ===")
check(steps.hex_to_rgb("#FFFFFF") == (255, 255, 255), "#FFFFFF -> (255,255,255)")
check(steps.hex_to_rgb("#000") == (0, 0, 0), "#000 短格式 -> (0,0,0)")

print("=== 2. fit_size: cover ===")
src = make_image(1200, 900)
o = steps.fit_size(src, (800, 800), "cover")
check(o.size == (800, 800), f"1200x900 cover->800x800，实际 {o.size}")

print("=== 3. fit_size: contain ===")
o = steps.fit_size(src, (1000, 1000), "contain", "#FFFFFF")
check(o.size == (1000, 1000), f"contain->1000x1000，实际 {o.size}")
check(o.getpixel((5, 5)) == (255, 255, 255), "contain 留白处为纯白")

print("=== 4. fit_size: stretch ===")
o = steps.fit_size(src, (300, 500), "stretch")
check(o.size == (300, 500), "stretch 强制到 300x500")

print("=== 5. 竖版平台（抖音 1080x1440）===")
o = steps.fit_size(make_image(1000, 1000), (1080, 1440), "cover")
check(o.size == (1080, 1440), f"1080x1440，实际 {o.size}")

print("=== 6. 白底合成（RGBA -> RGB）===")
rgba = make_image(400, 400).convert("RGBA")
rgba.putalpha(128)
o = steps.flatten_bg(rgba, "#FFFFFF")
check(o.mode == "RGB", f"白底后为 RGB，实际 {o.mode}")
o2 = steps.flatten_bg(rgba, None)
check(o2.mode == "RGBA", f"透明底保留 RGBA，实际 {o2.mode}")

print("=== 7. 水印 ===")
o = steps.add_watermark(make_image(800, 800), "测试水印 ABC", "br", 0.4, 0.07)
check(o.size == (800, 800), "水印后尺寸不变")
o.save(OUT / "watermark.png")
check((OUT / "watermark.png").exists(), "水印图已保存")

print("=== 8. 压缩到目标体积 ===")
big = make_image(1600, 1600)
p = steps.save_image(big, OUT / "plain", "jpg", 95, None)
check(p.exists() and p.suffix == ".jpg", f"普通保存 -> {p.name}")
raw_kb = p.stat().st_size / 1024
p2 = steps.save_image(big, OUT / "small", "jpg", 95, 80)
kb2 = p2.stat().st_size / 1024
print(f"     原图 {raw_kb:.0f}KB -> 目标80KB 实际 {kb2:.0f}KB")
check(kb2 <= 85, f"压缩达标（<=85KB），实际 {kb2:.0f}KB")

print("=== 9. 命名模板 ===")
n1 = steps.build_name("{name}_{platform}", Path("商品A.jpg"), "taobao", 3)
n2 = steps.build_name("{index}-{name}", Path("商品A.jpg"), "pdd", 7)
check(n1 == "商品A_taobao", f"{{name}}_{{platform}} -> {n1}")
check(n2 == "007-商品A", f"{{index}}-{{name}} -> {n2}")
n3 = steps.build_name("{bad_key}", Path("x.png"), "jd", 1)   # 不应抛异常
check("x" in n3, f"非法模板有兜底 -> {n3}")

print()
if fails:
    print(f"共 {len(fails)} 项未通过：")
    for f in fails:
        print("  -", f)
    raise SystemExit(1)
print("全部通过")
