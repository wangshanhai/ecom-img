# -*- coding: utf-8 -*-
"""
多线程分片下载模型（应对 GitHub 单连接限速）。

    .venv\\Scripts\\python.exe tools\\pull_model.py [model]

默认下载 isnet-general-use，落到 rembg 期望的路径。
"""
from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
os.environ["U2NET_HOME"] = str(ROOT)

import requests  # noqa: E402
from rembg.sessions import sessions_class  # noqa: E402

BASE = "https://github.com/danielgatis/rembg/releases/download/v0.0.0"
MIRRORS = [
    "https://gh-proxy.com/" + BASE,
    BASE,
    "https://ghproxy.net/" + BASE,
]

THREADS = 12
CHUNK = 1 << 20


def find_session(name: str):
    for c in sessions_class:
        if c.name() == name:
            return c
    return None


def probe(total_retry=1):
    """找一个可用且较快的镜像，返回 (url, size)。"""
    best = None
    fname = f"{MODEL}.onnx"          # 远端资源带 .onnx 后缀
    for m in MIRRORS:
        url = f"{m}/{fname}"
        try:
            r = requests.head(url, timeout=15, allow_redirects=True)
            if r.status_code not in (200, 206):
                print(f"  {m[:34]:<36} HTTP {r.status_code}  {url[-40:]}")
                continue
            size = int(r.headers.get("Content-Length", 0))
            print(f"  {m[:34]:<36} OK  {size/1048576:.1f}MB")
            if size and (best is None or size == best[1]):
                best = (url, size)
                break
        except Exception as e:
            print(f"  {m[:34]:<36} {type(e).__name__}")
    return best


def download(url: str, size: int, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(out.suffix + ".part")
    if part.exists():
        part.unlink()

    n = THREADS
    step = size // n + 1
    ranges = [(i * step, min(size - 1, (i + 1) * step - 1)) for i in range(n)]

    got = [0] * n
    t0 = time.time()

    def worker(i: int) -> None:
        s, e = ranges[i]
        for attempt in range(3):
            try:
                r = requests.get(url, headers={"Range": f"bytes={s}-{e}"},
                                 stream=True, timeout=60, allow_redirects=True)
                if r.status_code not in (200, 206):
                    raise RuntimeError(f"HTTP {r.status_code}")
                with open(part, "r+b" if part.exists() else "w+b") as f:
                    f.seek(s)
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                        got[i] += len(chunk)
                return
            except Exception:
                if attempt == 2:
                    raise

    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(worker, range(n)))

    total = part.stat().st_size
    if total != size:
        print(f"  警告：文件大小 {total} != 期望 {size}")
    part.replace(out)
    dt = time.time() - t0
    print(f"  下载完成 {total/1048576:.1f}MB / {dt:.0f}s = {total/1024/dt:.0f} KB/s")


def main() -> int:
    global MODEL
    MODEL = sys.argv[1] if len(sys.argv) > 1 else "isnet-general-use"

    cls = find_session(MODEL)
    if cls is None:
        print(f"[错误] rembg 里没有这个模型：{MODEL}")
        return 1
    target = Path(os.path.join(cls.model_dir(), f"{cls.name()}.onnx"))
    print(f"模型    : {MODEL}")
    print(f"目标路径: {target}")
    print(f"已存在  : {target.exists()}")

    if target.exists() and target.stat().st_size > 1024 * 1024:
        print("已经下载过，跳过。")
        return 0

    print("\n探测下载源…")
    found = probe()
    if not found:
        print("[错误] 所有镜像都不可用")
        return 1
    url, size = found
    print(f"\n开始多线程下载（{THREADS} 线程）…")
    download(url, size, target)
    ok = target.exists() and target.stat().st_size == size
    print("结果:", "成功" if ok else "失败")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
