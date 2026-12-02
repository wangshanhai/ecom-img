# -*- coding: utf-8 -*-
"""图形界面（customtkinter）。小白优先：预设在前，参数折叠在后。"""
from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from core.config import JobConfig, load_specs
from core.pipeline import Pipeline, Reporter

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

PRESETS = [
    ("一键白底图（最常用）", "white"),
    ("一键透明底", "transparent"),
    ("一键多平台规格", "multi"),
    ("自定义", "custom"),
]


class GuiReporter(Reporter):
    """把回调转发到 GUI 线程。"""

    def __init__(self, app: "App"):
        self.app = app

    def log(self, msg: str) -> None:
        self.app.safe(self.app.append_log, msg)

    def item_done(self, ok: bool, name: str) -> None:
        self.app.safe(self.app.tick, ok)

    def progress(self, done: int, total: int, current: str) -> None:
        self.app.safe(self.app.set_progress, done, total, current)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("电商图片批量处理")
        self.geometry("780x780")
        self.minsize(700, 620)

        self.specs = load_specs()
        self.pipeline: Pipeline | None = None
        self.worker: threading.Thread | None = None
        self.ok_n = 0
        self.fail_n = 0

        self._build()

    # ------------------------------------------------------------ 线程安全
    def safe(self, fn, *a):
        self.after(0, lambda: fn(*a))

    # ------------------------------------------------------------ 界面
    def _build(self):
        pad = {"padx": 18, "pady": (0, 8)}

        ctk.CTkLabel(self, text="电商图片批量处理",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(
            anchor="w", padx=18, pady=(14, 2))
        ctk.CTkLabel(self, text="抠图 · 白底 · 多平台规格 · 水印 · 压缩   全部本地处理，不上传",
                     font=ctk.CTkFont(size=12), text_color="#666").pack(
            anchor="w", padx=18, pady=(0, 8))

        # ① 源文件夹
        self.src_var = tk.StringVar()
        self._folder_row("① 原始图片在哪？", self.src_var, self.pick_src)

        # ② 输出文件夹
        self.dst_var = tk.StringVar()
        self._folder_row("② 处理好的图放到哪？", self.dst_var, self.pick_dst)

        # 预设
        ctk.CTkLabel(self, text="我要做什么？",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=18, pady=(8, 4))
        self.preset_var = tk.StringVar(value="white")
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.pack(fill="x", padx=18)
        for text, val in PRESETS:
            ctk.CTkRadioButton(box, text=text, variable=self.preset_var, value=val,
                               command=self.on_preset,
                               font=ctk.CTkFont(size=13)).pack(anchor="w", pady=2)

        # 平台
        ctk.CTkLabel(self, text="出哪些平台的尺寸？",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=18, pady=(10, 4))
        self.plat_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.plat_frame.pack(fill="x", padx=18)
        self.plat_vars: dict[str, tk.BooleanVar] = {}
        for i, (key, spec) in enumerate(self.specs.items()):
            v = tk.BooleanVar(value=key in ("taobao", "pdd"))
            self.plat_vars[key] = v
            ctk.CTkCheckBox(self.plat_frame, text=spec.get("name", key), variable=v,
                            font=ctk.CTkFont(size=13), width=120).grid(
                row=i // 4, column=i % 4, sticky="w", padx=(0, 10), pady=2)

        # 高级设置
        self.adv_open = False
        self.adv_btn = ctk.CTkButton(self, text="▸ 更多设置（水印 / 压缩 / 命名）",
                                     fg_color="transparent", text_color="#1f6aa5",
                                     hover_color="#e8f0f8", anchor="w",
                                     command=self.toggle_adv)
        self.adv_btn.pack(fill="x", padx=14, pady=(10, 0))
        self.adv = ctk.CTkFrame(self, fg_color="#f4f5f7")
        self._build_adv(self.adv)

        # 按钮
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=18, pady=(12, 6))
        self.start_btn = ctk.CTkButton(btns, text="开 始 处 理", height=42,
                                       font=ctk.CTkFont(size=16, weight="bold"),
                                       command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True)
        self.stop_btn = ctk.CTkButton(btns, text="停止", width=90, height=42,
                                      fg_color="#b0b0b0", hover_color="#999",
                                      state="disabled", command=self.stop)
        self.stop_btn.pack(side="left", padx=(8, 0))

        # 进度
        self.pbar = ctk.CTkProgressBar(self)
        self.pbar.set(0)
        self.pbar.pack(fill="x", padx=18, pady=(4, 4))
        self.status = ctk.CTkLabel(self, text="就绪", anchor="w",
                                   font=ctk.CTkFont(size=12))
        self.status.pack(fill="x", padx=18)

        self.logbox = ctk.CTkTextbox(self, height=120, font=ctk.CTkFont(size=11))
        self.logbox.pack(fill="both", expand=True, padx=18, pady=(6, 6))
        self.logbox.configure(state="disabled")

        self.open_btn = ctk.CTkButton(self, text="打开输出文件夹", height=32,
                                      fg_color="#e8f0f8", text_color="#1f6aa5",
                                      hover_color="#d6e6f5", command=self.open_dst)
        self.open_btn.pack(fill="x", padx=18, pady=(0, 10))

        self.on_preset()

    def _folder_row(self, label: str, var: tk.StringVar, cmd):
        ctk.CTkLabel(self, text=label, font=ctk.CTkFont(size=13, weight="bold")).pack(
            anchor="w", padx=18, pady=(6, 2))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=18)
        ctk.CTkEntry(row, textvariable=var, height=34).pack(
            side="left", fill="x", expand=True)
        ctk.CTkButton(row, text="选择", width=72, height=34, command=cmd).pack(
            side="left", padx=(8, 0))

    def _build_adv(self, f):
        ctk.CTkLabel(f, text="水印文字（留空=不加）").grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 2))
        self.wm_var = tk.StringVar()
        ctk.CTkEntry(f, textvariable=self.wm_var, width=320).grid(
            row=0, column=1, columnspan=3, sticky="w", pady=(10, 2))

        ctk.CTkLabel(f, text="水印位置").grid(row=1, column=0, sticky="w", padx=12)
        self.wmpos_var = tk.StringVar(value="右下")
        ctk.CTkOptionMenu(f, values=["右下", "左下", "右上", "左上", "居中"],
                          variable=self.wmpos_var, width=110).grid(
            row=1, column=1, sticky="w", pady=3)

        ctk.CTkLabel(f, text="透明底").grid(row=1, column=2, sticky="e", padx=(10, 4))
        self.trans_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(f, text="输出透明背景", variable=self.trans_var).grid(
            row=1, column=3, sticky="w", pady=3)

        ctk.CTkLabel(f, text="图片质量 1-100").grid(row=2, column=0, sticky="w", padx=12)
        self.q_var = tk.IntVar(value=92)
        ctk.CTkSlider(f, from_=60, to=100, number_of_steps=40,
                      variable=self.q_var).grid(row=2, column=1, sticky="w", pady=3)
        ctk.CTkLabel(f, textvariable=self.q_var).grid(row=2, column=2, sticky="w")

        ctk.CTkLabel(f, text="目标体积 KB（0=不限制）").grid(
            row=3, column=0, sticky="w", padx=12)
        self.kb_var = tk.StringVar(value="0")
        ctk.CTkEntry(f, textvariable=self.kb_var, width=110).grid(
            row=3, column=1, sticky="w", pady=3)

        ctk.CTkLabel(f, text="命名模板").grid(row=4, column=0, sticky="w", padx=12)
        self.name_var = tk.StringVar(value="{name}_{platform}")
        ctk.CTkEntry(f, textvariable=self.name_var, width=220).grid(
            row=4, column=1, columnspan=2, sticky="w", pady=3)
        ctk.CTkLabel(f, text="可用 {name} {platform} {index}",
                     font=ctk.CTkFont(size=10), text_color="#888").grid(
            row=4, column=3, sticky="w")

        ctk.CTkLabel(f, text="并发数").grid(row=5, column=0, sticky="w", padx=12)
        self.wk_var = tk.IntVar(value=4)
        ctk.CTkSlider(f, from_=1, to=max(2, (os.cpu_count() or 4)),
                      number_of_steps=max(1, (os.cpu_count() or 4) - 1),
                      variable=self.wk_var).grid(row=5, column=1, sticky="w", pady=(3, 10))
        ctk.CTkLabel(f, textvariable=self.wk_var).grid(row=5, column=2, sticky="w")

    # ------------------------------------------------------------ 交互
    def toggle_adv(self):
        if self.adv_open:
            self.adv.pack_forget()
            self.adv_btn.configure(text="▸ 更多设置（水印 / 压缩 / 命名）")
        else:
            self.adv.pack(fill="x", padx=18, pady=(4, 0))
            self.adv_btn.configure(text="▾ 更多设置（水印 / 压缩 / 命名）")
        self.adv_open = not self.adv_open

    def on_preset(self):
        p = self.preset_var.get()
        for k, v in self.plat_vars.items():
            v.set(k in ("taobao", "pdd"))
        if p == "white":
            self.trans_var.set(False)
        elif p == "transparent":
            self.trans_var.set(True)

    def pick_src(self):
        d = filedialog.askdirectory(title="选择原始图片文件夹")
        if d:
            self.src_var.set(d)

    def pick_dst(self):
        d = filedialog.askdirectory(title="选择输出文件夹")
        if d:
            self.dst_var.set(d)

    def open_dst(self):
        d = self.dst_var.get()
        if d and Path(d).is_dir():
            os.startfile(d)  # type: ignore[attr-defined]

    def append_log(self, msg: str):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def tick(self, ok: bool):
        if ok:
            self.ok_n += 1
        else:
            self.fail_n += 1
        self.status.configure(text=f"✓ 已完成 {self.ok_n}    ✗ 失败 {self.fail_n}")

    def set_progress(self, done: int, total: int, current: str):
        self.pbar.set(done / max(1, total))
        self.status.configure(
            text=f"{done} / {total} 张    正在处理：{current}    "
                 f"✓ {self.ok_n}  ✗ {self.fail_n}")

    # ------------------------------------------------------------ 运行
    def build_config(self) -> JobConfig:
        preset = self.preset_var.get()
        plats = [k for k, v in self.plat_vars.items() if v.get()]

        bg: str | None = "#FFFFFF"
        if self.trans_var.get():
            bg = None

        if preset in ("white", "transparent"):
            if not plats:
                plats = ["taobao"]
        if not plats:
            raise ValueError("请至少勾选一个平台")

        try:
            kb = int(self.kb_var.get() or 0)
        except ValueError:
            kb = 0

        pos_map = {"右下": "br", "左下": "bl", "右上": "tr", "左上": "tl", "居中": "c"}

        return JobConfig(
            src_dir=self.src_var.get().strip(),
            dst_dir=self.dst_var.get().strip(),
            matting=True,
            bg=bg,
            platforms=plats,
            format="jpg",
            quality=int(self.q_var.get()),
            target_kb=kb or None,
            rename=self.name_var.get() or "{name}_{platform}",
            watermark_text=(self.wm_var.get().strip() or None),
            wm_pos=pos_map.get(self.wmpos_var.get(), "br"),
            workers=int(self.wk_var.get()),
        )

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        try:
            cfg = self.build_config()
            cfg.validate()
        except Exception as e:
            self.append_log(f"[提示] {e}")
            self.status.configure(text=str(e))
            return

        self.ok_n = self.fail_n = 0
        self.pbar.set(0)
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.append_log("=" * 46)

        self.pipeline = Pipeline(cfg, GuiReporter(self))
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def _run(self):
        try:
            stats = self.pipeline.run()  # type: ignore[union-attr]
            if stats["fail"] == 0:
                self.safe(self.append_log, "全部成功，可以打开输出文件夹查看了。")
            else:
                self.safe(self.append_log,
                          f"有 {stats['fail']} 张失败，详见上方日志。")
        except Exception as e:
            self.safe(self.append_log, f"[错误] {type(e).__name__}: {e}")
        finally:
            self.safe(self._finish)

    def _finish(self):
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.pbar.set(1.0)

    def stop(self):
        if self.pipeline:
            self.pipeline.stop()
        self.stop_btn.configure(state="disabled")


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
