# -*- coding: utf-8 -*-
"""
电商图片批量处理 —— 入口。

图形界面（默认）：
    python main.py

命令行（供 RPA 或高级用户调用）：
    python main.py --cli --src ./原图 --dst ./成品 \
        --platforms taobao,pdd --bg white
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 控制台编码兜底（GBK 控制台里中文不会崩）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 保证以脚本方式运行时能找到包
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.config import JobConfig, setup_model_home  # noqa: E402

# 必须在 import rembg 之前把模型目录指到内置目录
setup_model_home()


# ------------------------------------------------------------------ CLI
def run_cli(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="电商图片批量处理（命令行模式）")
    ap.add_argument("--src", required=True, help="原始图片文件夹")
    ap.add_argument("--dst", required=True, help="输出文件夹")
    ap.add_argument("--platforms", default="", help="平台，逗号分隔：taobao,pdd,douyin,jd,amazon")
    ap.add_argument("--bg", default="white", help="white / transparent / #RRGGBB")
    ap.add_argument("--no-matting", action="store_true", help="不抠图")
    ap.add_argument("--model", default="isnet-general-use", help="抠图模型")
    ap.add_argument("--no-pad-square", action="store_true",
                    help="关闭方形补边（非方图会变形，不建议）")
    ap.add_argument("--post-process", action="store_true",
                    help="开启边缘后处理（边缘更硬更干净，但会让玻璃/风挡等半透明物体消失）")
    ap.add_argument("--alpha-cut", type=int, default=96,
                    help="低 alpha 雾状残影清理阈值，0=关闭（默认 96）")
    ap.add_argument("--feather", type=float, default=0.5, help="边缘羽化半径，0=不羽化")
    ap.add_argument("--format", default="jpg", choices=["jpg", "png", "webp"])
    ap.add_argument("--quality", type=int, default=92)
    ap.add_argument("--target-kb", type=int, default=0)
    ap.add_argument("--rename", default="{name}_{platform}")
    ap.add_argument("--watermark", default="")
    ap.add_argument("--wm-pos", default="br", choices=["tl", "tc", "tr", "bl", "bc", "br", "c"])
    ap.add_argument("--wm-opacity", type=float, default=0.35)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args(argv)

    from core.pipeline import Pipeline, Reporter

    bg = None if a.bg.lower() in ("transparent", "none", "") else (
        "#FFFFFF" if a.bg.lower() == "white" else a.bg)

    cfg = JobConfig(
        src_dir=a.src, dst_dir=a.dst,
        matting=not a.no_matting, model=a.model,
        pad_square=not a.no_pad_square,
        post_process=a.post_process,
        alpha_cut=a.alpha_cut,
        feather=a.feather,
        bg=bg,
        platforms=[p.strip() for p in a.platforms.split(",") if p.strip()],
        format=a.format, quality=a.quality,
        target_kb=(a.target_kb or None),
        rename=a.rename,
        watermark_text=(a.watermark or None),
        wm_pos=a.wm_pos, wm_opacity=a.wm_opacity,
        workers=a.workers, resume=a.resume,
    )

    class ConsoleReporter(Reporter):
        def log(self, msg: str) -> None:
            print(msg, flush=True)

        def progress(self, done: int, total: int, current: str) -> None:
            bar = int(30 * done / max(1, total))
            print(f"\r[{'#' * bar}{'.' * (30 - bar)}] {done}/{total} {current[:28]:<28}",
                  end="", flush=True)

    try:
        stats = Pipeline(cfg, ConsoleReporter()).run()
    except Exception as e:
        print(f"\n[错误] {e}")
        return 1
    print()
    if stats["fail"]:
        print("失败清单：")
        for f in stats["fails"]:
            print("  -", f)
    return 0 if stats["fail"] == 0 else 2


# ------------------------------------------------------------------ GUI
def hide_console() -> None:
    """GUI 模式下隐藏黑框（打包成 exe 后仍然保留命令行能力）。"""
    try:
        import ctypes

        hwnd = ctypes.windll.kernel32.GetConsoleWindow()  # type: ignore[attr-defined]
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)      # SW_HIDE
    except Exception:
        pass


def run_gui() -> int:
    try:
        from gui.app import main as gui_main
    except ModuleNotFoundError as e:
        print(f"[错误] 缺少依赖：{e.name}")
        print("请先运行：pip install -r requirements.txt")
        return 1
    hide_console()
    gui_main()
    return 0


if __name__ == "__main__":
    if "--cli" in sys.argv:
        i = sys.argv.index("--cli")
        raise SystemExit(run_cli(sys.argv[i + 1:]))
    raise SystemExit(run_gui())
