# -*- coding: utf-8 -*-
"""
抓取测试用商品图（本地测试素材）。

    .venv\\Scripts\\python.exe tools\\fetch_test_images.py [目标数量]

来源：百度图片搜索结果的 CDN 缓存图（约 500px）。
用途：**仅供本地功能测试**，不要对外分发或商用。
如需可商用素材，请用 Pexels / Unsplash 官方 API（需自备 Key）。

特性：
  - 12 个商品类目，混合「纯白底商品图」和「场景实物图」
  - 下载后校验：能否解码、最小边 >= 400、格式合法
  - 按内容 MD5 去重
  - 输出 manifest.csv 记录来源与尺寸
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "测试素材"
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 100
MIN_SIDE = 400

UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://image.baidu.com/",
}

# 类目 -> 查询词（一半白底商品图，一半场景实物图）
CATEGORIES: list[tuple[str, str]] = [
    ("运动鞋_实物", "运动鞋 实物拍摄"),
    ("运动鞋_白底", "运动鞋 白底 商品图"),
    ("女包_实物", "女包 产品摄影"),
    ("女包_白底", "手提包 白底图"),
    ("手表_静物", "手表 静物摄影"),
    ("耳机_产品", "蓝牙耳机 产品图"),
    ("香水_静物", "香水 静物 拍摄"),
    ("化妆品_场景", "化妆品 场景 产品图"),
    ("保温杯_实物", "保温杯 产品摄影"),
    ("双肩包_场景", "双肩包 场景 拍摄"),
    ("太阳镜_白底", "太阳镜 白底 商品"),
    ("玩具_实物", "毛绒玩具 实物拍摄"),
    ("数码_静物", "数码产品 静物"),
    ("家居_单品", "家居用品 产品图"),
]

SESSION = requests.Session()
SESSION.headers.update(UA)


def baidu_urls(query: str, rn: int = 60) -> list[str]:
    try:
        r = SESSION.get("https://image.baidu.com/search/acjson",
                        params={"tn": "resultjson_com", "ipn": "rj",
                                "word": query, "queryWord": query,
                                "pn": 0, "rn": rn}, timeout=25)
        data = json.loads(r.text).get("data", [])
    except Exception as e:
        print(f"    搜索失败 {type(e).__name__}")
        return []
    urls: list[str] = []
    for it in data:
        if not isinstance(it, dict):
            continue
        for k in ("middleURL", "thumbURL", "hoverURL"):
            u = it.get(k)
            if isinstance(u, str) and u.startswith("http"):
                urls.append(u)
                break
    return urls


def fetch_one(url: str):
    """返回 (bytes, (w,h), fmt) 或 None。"""
    try:
        r = SESSION.get(url, timeout=20)
        if r.status_code != 200 or len(r.content) < 15_000:
            return None
        im = Image.open(io.BytesIO(r.content))
        im.load()
        w, h = im.size
        if min(w, h) < MIN_SIDE:
            return None
        return r.content, (w, h), im.format
    except Exception:
        return None


def main() -> int:
    OUT.mkdir(exist_ok=True)
    seen: set[str] = set()
    manifest: list[dict] = []
    total = 0

    print(f"目标 {TARGET} 张，输出到 {OUT}\n")

    per_cat = max(4, TARGET // len(CATEGORIES) + 3)

    for cat_name, query in CATEGORIES:
        if total >= TARGET:
            break
        print(f"[{cat_name}] 查询「{query}」")
        urls = baidu_urls(query)
        print(f"    候选 {len(urls)}")
        if not urls:
            time.sleep(2)
            continue

        cat_dir = OUT / cat_name
        cat_dir.mkdir(exist_ok=True)
        got = 0

        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(fetch_one, urls[:per_cat * 4]))

        for url, res in zip(urls, results):
            if got >= per_cat or total >= TARGET:
                break
            if res is None:
                continue
            data, size, fmt = res
            md5 = hashlib.md5(data).hexdigest()
            if md5 in seen:
                continue
            seen.add(md5)

            ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp",
                   "GIF": "gif", "BMP": "bmp"}.get(fmt or "", "jpg")
            name = f"{cat_name}_{got + 1:02d}.{ext}"
            (cat_dir / name).write_bytes(data)
            manifest.append({"file": str((cat_dir / name).relative_to(OUT)),
                             "w": size[0], "h": size[1],
                             "kb": round(len(data) / 1024),
                             "source": url})
            got += 1
            total += 1

        print(f"    入库 {got} 张（累计 {total}）")
        time.sleep(1.2)          # 对搜索引擎友好一点

    with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["file", "w", "h", "kb", "source"])
        w.writeheader()
        w.writerows(manifest)

    print(f"\n完成：共 {total} 张")
    if manifest:
        ws = [m["w"] for m in manifest]
        hs = [m["h"] for m in manifest]
        print(f"尺寸范围: 宽 {min(ws)}–{max(ws)}  高 {min(hs)}–{max(hs)}")
        print(f"平均体积: {sum(m['kb'] for m in manifest) / len(manifest):.0f} KB")
    print(f"清单: {OUT / 'manifest.csv'}")
    return 0 if total >= TARGET * 0.9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
