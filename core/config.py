# -*- coding: utf-8 -*-
"""路径、配置与模型目录管理。"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# 支持的输入图片扩展名
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def app_root() -> Path:
    """打包成 exe 后返回 exe 所在目录，否则返回项目根目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def models_dir() -> Path:
    d = app_root() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def setup_model_home() -> Path:
    """
    把 rembg 的模型根目录指向程序目录。
    必须在 import rembg 之前调用。

    注意：rembg 会在 U2NET_HOME 下再建一层 models/，
    所以这里给它根目录，模型实际落在 <root>/models/<模型名>/<模型名>。
    """
    root = app_root()
    os.environ["U2NET_HOME"] = str(root)
    d = root / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def model_path(model: str) -> Path:
    """算出一个模型的期望落盘路径（与 rembg 的内部规则保持一致）。"""
    return models_dir() / model / f"{model}.onnx"


def load_specs() -> dict[str, Any]:
    path = app_root() / "specs.yaml"
    if not path.exists():
        raise FileNotFoundError(f"找不到规格表：{path}")
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("platforms", {})


@dataclass
class JobConfig:
    """一次批量任务的参数。"""

    src_dir: str
    dst_dir: str

    # 抠图
    matting: bool = True
    model: str = "isnet-general-use"
    pad_square: bool = True      # 非方图先补成方形再推理（强烈建议开启）
    # 形态学后处理：边缘更干净，但会把**半透明物体**（风挡、玻璃瓶、亚克力）
    # 的二值化掉导致"玻璃消失"，所以默认关闭。需要时可开。
    post_process: bool = False
    # 低 alpha 雾状残影清理阈值（0=关闭）。能去掉背景误判留下的"灰渍"，
    # 同时不影响风挡/玻璃等真正半透明的部分。
    alpha_cut: int = 96
    feather: float = 0.5        # 边缘羽化半径

    # 背景：None=透明底，"#FFFFFF"=白底，其他=自定义颜色
    bg: str | None = "#FFFFFF"

    # 目标平台，空列表表示只用 base_size
    platforms: list[str] = field(default_factory=list)
    base_size: tuple[int, int] | None = None
    base_mode: str = "cover"

    # 输出
    format: str = "jpg"
    quality: int = 92
    target_kb: int | None = None

    # 命名：支持 {name} {platform} {index}
    rename: str = "{name}_{platform}"

    # 水印
    watermark_text: str | None = None
    wm_pos: str = "br"          # tl tc tr bl bc br
    wm_opacity: float = 0.35
    wm_scale: float = 0.06      # 字号占图宽的百分比
    wm_color: str = "#FFFFFF"   # 白字 + 深色描边，白底深底都看得见

    # 性能
    workers: int = 4
    resume: bool = False

    def validate(self) -> None:
        if not Path(self.src_dir).is_dir():
            raise ValueError("原始图片文件夹不存在")
        if not self.dst_dir:
            raise ValueError("请选择输出文件夹")
        Path(self.dst_dir).mkdir(parents=True, exist_ok=True)
        if not self.matting and self.bg is None:
            # 不抠图又要透明底，没有意义
            self.bg = None
        if not self.platforms and not self.base_size:
            raise ValueError("请至少选择一个平台或一个尺寸")
        if self.format.lower() not in ("jpg", "jpeg", "png", "webp"):
            self.format = "jpg"
