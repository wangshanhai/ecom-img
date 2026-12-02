# -*- coding: utf-8 -*-
"""批量处理编排：扫描 → 抠图 → 背景 → 多平台尺寸 → 水印 → 保存。"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from PIL import Image, ImageFile

from . import steps
from .config import IMAGE_EXTS, JobConfig, load_specs, model_path

# 允许读取截断的图片（电商图常见），避免整批中断
ImageFile.LOAD_TRUNCATED_IMAGES = True


class Reporter:
    """进度与日志回调的载体。GUI 和 CLI 各自实现自己的版本。"""

    def log(self, msg: str) -> None: ...
    def item_done(self, ok: bool, name: str) -> None: ...
    def progress(self, done: int, total: int, current: str) -> None: ...


class Pipeline:
    def __init__(self, cfg: JobConfig, reporter: Reporter | None = None):
        self.cfg = cfg
        self.rep = reporter or Reporter()
        self.specs = load_specs()
        self._session = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    # ------------------------------------------------------------ 会话
    def _get_session(self):
        if self._session is None:
            from rembg import new_session

            model = self.cfg.model
            mfile = model_path(model)
            if not mfile.exists():
                self.rep.log(f"[提示] 未找到本地模型 {mfile.name}，将尝试自动下载（需要联网）")
            self.rep.log(f"[模型] 加载 {model} …")
            t0 = time.time()
            self._session = new_session(model)
            self.rep.log(f"[模型] 加载完成，用时 {time.time() - t0:.1f}s")
        return self._session

    # ------------------------------------------------------------ 目标
    def _targets(self) -> list[tuple[str, dict]]:
        """
        返回 [(输出标识, 规格dict)]。
        选了平台就用平台规格；否则用 base_size。
        """
        out: list[tuple[str, dict]] = []
        for key in self.cfg.platforms:
            spec = self.specs.get(key)
            if not spec:
                self.rep.log(f"[跳过] 规格表里没有平台：{key}")
                continue
            out.append((key, spec))
        if not out and self.cfg.base_size:
            out.append(("out", {
                "name": "自定义", "size": list(self.cfg.base_size),
                "mode": self.cfg.base_mode, "bg": self.cfg.bg or "#FFFFFF",
                "format": self.cfg.format, "quality": self.cfg.quality,
            }))
        return out

    # ------------------------------------------------------------ 单张
    def _process_one(self, idx: int, path: Path, rel_parent: Path,
                     targets: list[tuple[str, dict]]) -> tuple[bool, str, int]:
        cfg = self.cfg
        out_dir = Path(cfg.dst_dir) / rel_parent
        try:
            with Image.open(path) as im:
                im.load()
                img = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") else im.convert("RGB")

            if cfg.matting:
                img = steps.matte(img, self._get_session(),
                                  pad_square=cfg.pad_square,
                                  post_process=cfg.post_process,
                                  alpha_cut=cfg.alpha_cut,
                                  feather=cfg.feather)

            img = steps.flatten_bg(img, cfg.bg)

            made = 0
            for key, spec in targets:
                size = tuple(spec.get("size", [800, 800]))  # type: ignore[arg-type]
                mode = spec.get("mode", cfg.base_mode)
                bg = spec.get("bg", cfg.bg) or "#FFFFFF"

                out = steps.fit_size(img, size, mode, bg)

                if cfg.watermark_text:
                    out = steps.add_watermark(
                        out, cfg.watermark_text, cfg.wm_pos,
                        cfg.wm_opacity, cfg.wm_scale, cfg.wm_color)

                name = steps.build_name(cfg.rename, path, key, idx)
                fmt = spec.get("format", cfg.format)
                q = int(spec.get("quality", cfg.quality))
                dst = out_dir / name

                if cfg.resume:
                    guess = dst.with_suffix("." + ("jpg" if fmt == "jpg" else fmt))
                    if guess.exists() and guess.stat().st_size > 0:
                        made += 1
                        continue

                out_dir.mkdir(parents=True, exist_ok=True)
                steps.save_image(out, dst, fmt, q, cfg.target_kb)
                made += 1
            return True, path.name, made
        except Exception as e:                      # 单张失败不中断整批
            return False, f"{path.name} -> {type(e).__name__}: {e}", 0

    # ------------------------------------------------------------ 主流程
    def run(self) -> dict:
        cfg = self.cfg
        cfg.validate()
        targets = self._targets()
        if not targets:
            raise ValueError("没有可用的输出规格")

        src = Path(cfg.src_dir)
        # 递归扫描（支持按类目分文件夹），并保留相对目录结构到输出
        files: list[tuple[Path, Path]] = []
        for p in sorted(src.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
                continue
            try:
                rel = p.parent.relative_to(src)
            except ValueError:
                rel = Path(".")
            files.append((p, rel))

        total = len(files)
        if total == 0:
            raise ValueError("所选文件夹里没有找到图片（支持 jpg/png/webp/bmp/tif）")

        self.rep.log(f"[开始] 共 {total} 张，目标 {len(targets)} 个规格，"
                     f"并发 {cfg.workers}，抠图={'是' if cfg.matting else '否'}")

        if cfg.matting:
            self._get_session()

        ok_n = fail_n = out_n = 0
        fails: list[str] = []
        t0 = time.time()
        done = 0

        with ThreadPoolExecutor(max_workers=max(1, cfg.workers)) as ex:
            futures = {ex.submit(self._process_one, i, p, rel, targets): p
                       for i, (p, rel) in enumerate(files, 1)}
            for fut in as_completed(futures):
                if self._stop.is_set():
                    break
                done += 1
                ok, info, made = fut.result()
                if ok:
                    ok_n += 1
                    out_n += made
                else:
                    fail_n += 1
                    fails.append(info)
                    self.rep.log(f"[失败] {info}")
                self.rep.item_done(ok, futures[fut].name)
                self.rep.progress(done, total, futures[fut].name)

        cost = time.time() - t0
        stopped = self._stop.is_set()
        stats = {
            "total": total, "ok": ok_n, "fail": fail_n,
            "outputs": out_n, "seconds": round(cost, 1), "stopped": stopped,
            "fails": fails,
        }
        head = "已停止" if stopped else "完成"
        self.rep.log(f"[{head}] 成功 {ok_n} / 失败 {fail_n}，"
                     f"产出 {out_n} 个文件，耗时 {cost:.1f}s")
        return stats

    def stop(self) -> None:
        self._stop.set()
        self.rep.log("[停止] 正在收尾，等待已提交任务结束…")
