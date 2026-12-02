# -*- coding: utf-8 -*-
"""图像处理原子步骤。每个函数只做一件事，方便单独测试与替换。"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

# 常见中文字体，按顺序尝试（Windows 优先）
_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


# ---------------------------------------------------------------- 抠图
def _pad_to_square(img: Image.Image) -> tuple[Image.Image, tuple[int, int, int, int] | None]:
    """
    把图补成正方形（复制边缘像素填充），返回 (方图, (ox, oy, w, h))。

    为什么必须做：rembg 内部会把输入统一缩放到 1024×1024。
    如果原图不是方形，就会被**非等比拉伸**，模型判断力明显下降
    —— 实测竖版商品图会出现"背景被吞进主体""细结构（辐条）丢失"。
    补成方形再推理，结果裁回原尺寸，可显著改善。
    """
    w, h = img.size
    if w == h:
        return img, None

    import numpy as np

    a = np.asarray(img.convert("RGB"))
    s = max(w, h)
    ox, oy = (s - w) // 2, (s - h) // 2
    padded = np.pad(a, ((oy, s - h - oy), (ox, s - w - ox), (0, 0)), mode="edge")
    return Image.fromarray(padded), (ox, oy, w, h)


def _clean_alpha(img: Image.Image, cut: int = 96, feather: float = 0.5) -> Image.Image:
    """
    清理蒙版里的"低 alpha 雾"，再做轻微羽化恢复抗锯齿。

    为什么需要：抠图模型常在背景与主体交界处留下 alpha 20~60 的
    "雾状残影"（例如山体轮廓被误判成车身边缘）。放到白底上就是一片灰渍。
    把低于 cut 的一律归零即可干净去除；风挡/玻璃这类真正的半透明物体
    alpha 通常高于 cut，不会被误伤（已实测验证）。

    cut     低于该 alpha 直接归零（0 = 关闭）
    feather 羽化半径，消除阈值造成的锯齿（0 = 不羽化）
    """
    if cut <= 0 and feather <= 0:
        return img

    from PIL import ImageFilter

    a = img.split()[-1]
    if cut > 0:
        a = a.point(lambda v: 0 if v < cut else v)
    if feather > 0:
        a = a.filter(ImageFilter.GaussianBlur(feather))
        a = a.point(lambda v: 0 if v < 3 else v)   # 去掉羽化重新引入的极低值

    out = img.copy()
    out.putalpha(a)
    return out


def matte(img: Image.Image, session, pad_square: bool = True,
          post_process: bool = False, alpha_cut: int = 96,
          feather: float = 0.5) -> Image.Image:
    """
    去背景，返回 RGBA（与输入同尺寸）。

    pad_square   先补成正方形再推理（强烈建议开启，非方图必备）
    post_process 形态学后处理（会让半透明物体消失，默认关闭）
    alpha_cut    清理低 alpha 雾状残影（0 = 关闭）
    feather      边缘羽化半径
    """
    from rembg import remove

    box = None
    src = img
    if pad_square:
        src, box = _pad_to_square(img)

    out = remove(src, session=session, post_process_mask=post_process)

    if box is not None:
        ox, oy, w, h = box
        out = out.crop((ox, oy, ox + w, oy + h))

    return _clean_alpha(out, cut=alpha_cut, feather=feather)


# ---------------------------------------------------------------- 背景
def flatten_bg(img: Image.Image, bg: str | None) -> Image.Image:
    """
    bg=None   -> 保留透明通道（返回 RGBA）
    bg="#FFF" -> 合成到该颜色上（返回 RGB）
    """
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    if bg is None:
        return img
    canvas = Image.new("RGB", img.size, hex_to_rgb(bg))
    canvas.paste(img, mask=img.split()[-1])
    return canvas


# ---------------------------------------------------------------- 尺寸
def fit_size(img: Image.Image, size: tuple[int, int], mode: str = "cover",
             bg: str = "#FFFFFF") -> Image.Image:
    """把图适配到目标尺寸。cover=裁剪铺满 / contain=留白 / stretch=拉伸。"""
    tw, th = size
    w, h = img.size
    if w <= 0 or h <= 0:
        raise ValueError("图片尺寸异常")

    if mode == "stretch":
        return img.resize((tw, th), Image.LANCZOS)

    if mode == "contain":
        scale = min(tw / w, th / h)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        resized = img.resize((nw, nh), Image.LANCZOS)
        if img.mode == "RGBA" and bg is None:
            canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        else:
            canvas = Image.new("RGB", (tw, th), hex_to_rgb(bg))
        canvas.paste(resized, ((tw - nw) // 2, (th - nh) // 2),
                     mask=resized.split()[-1] if resized.mode == "RGBA" else None)
        return canvas

    # cover：先按最大边缩放，再居中裁剪
    scale = max(tw / w, th / h)
    nw, nh = max(tw, round(w * scale)), max(th, round(h * scale))
    resized = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - tw) // 2
    top = (nh - th) // 2
    return resized.crop((left, top, left + tw, top + th))


# ---------------------------------------------------------------- 水印
def _load_font(px: int):
    for p in _FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, px)
            except OSError:
                continue
    return ImageFont.load_default()


def add_watermark(img: Image.Image, text: str, pos: str = "br",
                  opacity: float = 0.35, scale: float = 0.06,
                  color: str = "#FFFFFF", stroke: bool = True) -> Image.Image:
    """
    加文字水印。

    默认「白字 + 深色描边」——保证在纯白底图和深色商品图上都能看清。
    （只画白字的话，在白底图上会完全隐形，这是常见坑。）
    """
    if not text.strip():
        return img

    base = img.convert("RGBA")
    w, h = base.size
    px = max(12, int(w * scale))
    font = _load_font(px)

    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    box = draw.textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    pad = max(8, int(w * 0.02))

    pos = (pos or "br").lower()
    x = pad if "l" in pos else (w - tw - pad if "r" in pos else (w - tw) // 2)
    y = pad if pos.startswith("t") else (h - th - pad if pos.startswith("b") else (h - th) // 2)

    alpha = int(255 * max(0.0, min(1.0, opacity)))
    r, g, b = hex_to_rgb(color)

    kw: dict = {}
    if stroke:
        kw["stroke_width"] = max(1, px // 16)
        kw["stroke_fill"] = (0, 0, 0, alpha)

    draw.text((x - box[0], y - box[1]), text, font=font,
              fill=(r, g, b, alpha), **kw)

    out = Image.alpha_composite(base, layer)
    if img.mode == "RGB":
        out = out.convert("RGB")
    return out


# ---------------------------------------------------------------- 保存
def save_image(img: Image.Image, path: Path, fmt: str = "jpg",
               quality: int = 92, target_kb: int | None = None) -> Path:
    """保存图片；给了 target_kb 就二分下调质量直到达标。"""
    fmt = fmt.lower().replace("jpeg", "jpg")
    path = path.with_suffix("." + ("jpg" if fmt == "jpg" else fmt))

    if fmt == "jpg" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")

    if target_kb is None:
        _write(img, path, fmt, quality)
        return path

    lo, hi = 10, max(quality, 10)
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        _write(img, path, fmt, mid)
        if path.stat().st_size <= target_kb * 1024:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None:                       # 最低质量仍超标，就用最低质量
        _write(img, path, fmt, 10)
    else:
        _write(img, path, fmt, best)
    return path


def _write(img: Image.Image, path: Path, fmt: str, quality: int) -> None:
    kw: dict = {}
    if fmt == "jpg":
        kw = dict(quality=quality, optimize=True, progressive=True)
    elif fmt == "webp":
        kw = dict(quality=quality, method=4)
    else:
        kw = dict(optimize=True)
    img.save(path, **kw)


# ---------------------------------------------------------------- 命名
def build_name(pattern: str, original: Path, platform_key: str,
               index: int) -> str:
    """按模板生成文件名（不含扩展名）。"""
    try:
        return pattern.format(name=original.stem, platform=platform_key,
                              index=f"{index:03d}")
    except (KeyError, IndexError):
        return f"{original.stem}_{platform_key}"
