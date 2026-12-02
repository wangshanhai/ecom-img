# -*- coding: utf-8 -*-
"""
打包成 Windows exe（onedir 模式）。

    .venv\\Scripts\\python.exe tools\\build_exe.py

产物：dist\\EcomImg\\  （exe + 依赖 + models + specs.yaml）
最后自动压缩成 dist\\EcomImg-win64.zip（文件名固定，便于 Release 直链下载）
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_INTERNAL = "EcomImg"          # 内部名（ASCII，避免打包工具对中文名的兼容问题）
APP_DISPLAY = "电商图片处理"
ZIP_NAME = "EcomImg-win64.zip"    # 固定名，Release 直链才能稳定指向最新版本


def run(cmd: list[str]) -> None:
    print("  $", " ".join(cmd[:6]), "..." if len(cmd) > 6 else "")
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        raise SystemExit(f"命令失败，退出码 {r.returncode}")


def main() -> int:
    py = sys.executable
    t0 = time.time()

    print("=== 1. 清理旧产物 ===")
    for d in (DIST, BUILD):
        if d.exists():
            shutil.rmtree(d)
            print(f"  已删除 {d.name}/")

    print("\n=== 2. 调用 PyInstaller ===")
    args = [
        py, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onedir",                 # 目录模式：启动快，便于放模型
        "--console",                # 保留控制台，GUI 模式内部隐藏
        "--name", APP_INTERNAL,
        "--collect-all", "customtkinter",
        "--collect-submodules", "rembg",
        "--collect-data", "rembg",
        "--collect-binaries", "onnxruntime",
        "--hidden-import", "rembg.sessions",
        # 剔除只服务 alpha_matting 的重依赖（numba + llvmlite 约 120MB）
        # 由 hooks/stub_pymatting.py 在运行时打桩，保证 import rembg 不失败
        "--exclude-module", "pymatting",
        "--exclude-module", "numba",
        "--exclude-module", "llvmlite",
        "--exclude-module", "tkinter.test",
        "--runtime-hook", str(ROOT / "hooks" / "stub_pymatting.py"),
        str(ROOT / "main.py"),
    ]
    run(args)

    print("\n=== 3. 后处理：改名 + 放资源 ===")
    app_dir = DIST / APP_INTERNAL
    if not app_dir.exists():
        raise SystemExit("找不到 dist 目录")

    exe_old = app_dir / f"{APP_INTERNAL}.exe"
    exe_new = app_dir / f"{APP_DISPLAY}.exe"
    if exe_old.exists():
        exe_old.rename(exe_new)
        print(f"  exe 改名 -> {exe_new.name}")

    for name in ("specs.yaml", "README.md"):
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, app_dir / name)
            print(f"  复制 {name}")

    # 模型（体积大，复制而非打包进 exe）
    m_src = ROOT / "models"
    m_dst = app_dir / "models"
    if m_src.exists() and any(m_src.rglob("*.onnx")):
        shutil.copytree(m_src, m_dst, dirs_exist_ok=True)
        mb = sum(f.stat().st_size for f in m_dst.rglob("*") if f.is_file()) / 1048576
        print(f"  复制 models/ ({mb:.0f} MB)")
    else:
        print("  [警告] 没找到模型文件，用户首次运行会尝试联网下载")

    # 启动说明
    (app_dir / "使用说明.txt").write_text(
        "双击「电商图片处理.exe」即可启动。\n"
        "所有图片都在本机处理，不会上传到任何服务器。\n"
        "请勿删除 models 目录（内置抠图模型），删除后首次运行会联网重新下载。\n"
        "也可用命令行调用：电商图片处理.exe --cli --src 原图 --dst 成品 --platforms taobao,pdd\n",
        encoding="utf-8-sig")

    print("\n=== 4. 统计体积 ===")
    files = [f for f in app_dir.rglob("*") if f.is_file()]
    total = sum(f.stat().st_size for f in files) / 1048576
    exe_mb = exe_new.stat().st_size / 1048576 if exe_new.exists() else 0
    print(f"  文件数 {len(files)}   总体积 {total:.0f} MB   exe 本体 {exe_mb:.1f} MB")

    print("\n=== 5. 压缩发布包 ===")
    zip_path = DIST / ZIP_NAME
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in app_dir.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(app_dir.parent))
    zmb = zip_path.stat().st_size / 1048576
    print(f"  {zip_path.name}  {zmb:.0f} MB")

    print(f"\n完成，总耗时 {time.time() - t0:.0f}s")
    print(f"产物目录: {app_dir}")
    print(f"发布包  : {zip_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
