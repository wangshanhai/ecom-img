<div align="center">

<img src="docs/assets/logo.png" width="96" alt="电商图片工具">

# 电商图片工具

抠图 · 白底 · 多平台规格 · 水印 · 压缩 —— 全部本地处理，图片不上传。

Windows 10 / 11 · 无需显卡 · 装好即离线运行

[**下载 Windows 版**](https://github.com/wangshanhai/ecom-img/releases/latest/download/EcomImg-win64.zip) · [落地页](https://wangshanhai.github.io/pages/ecom-img/) · [反馈问题](https://github.com/wangshanhai/ecom-img/issues)

![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Local](https://img.shields.io/badge/%E6%9C%AC%E5%9C%B0%E5%A4%84%E7%90%86-%E4%B8%8D%E4%B8%8A%E4%BC%A0-0FDC78)
![License](https://img.shields.io/badge/license-MIT-blue)

</div>

---

## 它解决什么问题

同一件商品，淘宝要 800×800 白底，拼多多要 750×750，抖音要 3:4 竖图，亚马逊要求主体完整、四周留白。

传统做法是「PS 抠图 → 导出 → 改尺寸 → 再导出」反复倒腾，几十张图能耗掉一下午。

这个工具把整条链路串起来：**选原图文件夹 → 勾平台 → 点开始**，剩下的抠图、白底、改尺寸、水印、压体积一次跑完，输出目录结构原样保留。

- **全本地**：模型跑在本机 CPU 上，不联网、不上传、不需要账号
- **配置化**：平台尺寸写在 `specs.yaml`，改一行就生效，不用改代码
- **可编排**：同一套逻辑提供命令行入口，能挂进 RPA、批处理、自动化脚本

## 效果

<table>
<tr>
<td width="50%"><img src="docs/assets/before-after.png" alt="抠图白底前后对比"><br><sub><b>AI 抠图 + 白底</b>：同一张竖版实拍图，处理前后</sub></td>
<td width="50%"><img src="docs/assets/detail.png" alt="细结构质量对比"><br><sub><b>细结构不糊</b>：轮辐、刹车盘孔位、排气管纹路完整保留</sub></td>
</tr>
</table>

<img src="docs/assets/sizes.png" alt="一套图一键出全部平台规格">

## 功能

| 能力 | 说明 |
|---|---|
| **AI 抠图** | 内置 ISNet 通用模型，单主体商品图效果好，白底图也不会误伤主体 |
| **一键白底 / 透明底** | 白底直出可上架；透明底输出 PNG（RGBA） |
| **多平台规格** | 淘宝/天猫、拼多多、抖音小店、京东、亚马逊，一次出全套 |
| **水印** | 支持中文，五个位置，白字加深色描边（白底深底都看得见） |
| **按体积压缩** | 填目标 KB，自动二分质量压到该体积以下 |
| **命名模板** | `{name}` `{platform}` `{index}` 自由组合 |
| **递归 + 并发** | 支持子文件夹分类目，输出保持同层级；多线程提速 |
| **断点续跑** | 中断后重跑自动跳过已完成的输出 |
| **命令行** | 一条命令跑完，返回码可用于流程判断 |

## 快速开始

### 方式一：下载现成包（普通用户）

1. 从 [Releases](https://github.com/wangshanhai/ecom-img/releases) 下载 `EcomImg-win64.zip`（约 238 MB）
2. 解压到任意英文路径目录
3. 双击 `电商图片处理.exe`

压缩包内已内置抠图模型，解压后**完全离线**可用。

### 方式二：源码运行（开发者）

双击 **`启动.bat`** —— 自动创建虚拟环境、装依赖、打开界面。

也可以手动来：

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py
```

### 关于抠图模型

模型存放于 `models\isnet-general-use\isnet-general-use.onnx`（约 170 MB），**不随仓库提交**。

首次运行若缺失会自动下载，但 GitHub 直连很慢。建议用自带的多线程脚本：

```bat
.venv\Scripts\python tools\pull_model.py isnet-general-use
```

实测：单线程约 50 KB/s，12 线程可到 **约 2 MB/s**（90 秒下完）。脚本自带 MD5 校验（`fc16ebd8b0c10d971d3513d564d01e29`）。

## 界面用法（三步）

<img src="docs/assets/app.png" alt="图形界面" width="620">

1. **① 原始图片在哪？** → 选原图文件夹（支持子目录）
2. **② 处理好的图放到哪？** → 选输出文件夹
3. **勾平台 → 点「开始处理」**

### 四种预设

| 预设 | 效果 |
|---|---|
| 一键白底图 | 抠图 + 纯白背景（最常用） |
| 一键透明底 | 抠图 + 透明背景 PNG |
| 一键多平台规格 | 抠图 + 白底 + 勾选的所有平台尺寸各出一份 |
| 自定义 | 完全按高级设置来 |

### 高级设置（折叠区）

- **水印文字**：留空不加，支持中文
- **水印位置**：右上 / 右下 / 左上 / 左下 / 居中
- **输出透明背景**：勾选后输出 RGBA
- **图片质量**：60–100
- **目标体积 KB**：填了会自动压到该体积以下（0 = 不限制）
- **命名模板**：`{name}` `{platform}` `{index}`
- **并发数**：建议等于 CPU 核数

## 命令行

```bat
.venv\Scripts\python main.py --cli --src "D:\商品原图" --dst "D:\成品" --platforms taobao,pdd --bg white
```

| 参数 | 说明 |
|---|---|
| `--src` | 原始图片文件夹（必填） |
| `--dst` | 输出文件夹（必填） |
| `--platforms` | 平台，逗号分隔：`taobao,pdd,douyin,jd,amazon` |
| `--bg` | `white` / `transparent` / `#RRGGBB` |
| `--no-matting` | 不抠图，只改尺寸 / 压缩 |
| `--model` | 抠图模型，默认 `isnet-general-use` |
| `--format` | `jpg` / `png` / `webp` |
| `--quality` | 1–100，默认 92 |
| `--target-kb` | 目标体积，0 表示不限制 |
| `--rename` | 命名模板，默认 `{name}_{platform}` |
| `--watermark` | 水印文字 |
| `--wm-pos` | `tl` `tc` `tr` `bl` `bc` `br` `c` |
| `--wm-opacity` | 0–1，默认 0.35 |
| `--workers` | 并发数，默认 4 |
| `--resume` | 断点续跑，跳过已存在的输出 |

返回码：`0` 全部成功 / `2` 有失败 / `1` 启动错误。

## 平台规格怎么改

打开 **`specs.yaml`** 直接改，不用改代码、不用重新打包：

```yaml
platforms:
  taobao:
    name: 淘宝/天猫
    size: [800, 800]
    mode: cover        # cover=裁剪铺满 / contain=留白 / stretch=拉伸
    bg: "#FFFFFF"
    format: jpg
    quality: 92
```

> 各平台尺寸规则会变，请以官方最新商品发布规则为准。规格是配置化的，改一行就生效。

## 抠图管线

抠图不是「一把梭」，默认走三步：

| 步骤 | 做什么 | 为什么 |
|---|---|---|
| **① 方形补边** | 非方图用「复制边缘像素」补成正方形，推理后裁回原尺寸 | rembg 内部会把输入统一缩放到 1024×1024，非方图会被**非等比拉伸**，模型判断力大幅下降。实测竖版商品图会「背景被吞进主体」「辐条等细结构丢失」。这是最大的质量提升点 |
| **② 低 alpha 清理** | alpha < 96 的像素归零 | 模型常在主体与背景交界留下 alpha 20~60 的雾状残影，放到白底上就是一片灰渍 |
| **③ 轻微羽化** | 对 alpha 做 0.5px 高斯模糊 | 消除阈值造成的锯齿 |

相关参数（命令行可调）：

```
--no-pad-square   关闭方形补边（不建议，非方图会变形）
--alpha-cut N     低 alpha 清理阈值，0=关闭，默认 96
--feather N       羽化半径，0=不羽化，默认 0.5
--post-process    开启形态学后处理（会让风挡/玻璃等半透明物体消失）
```

### 实测对比（一张 1170×1560 竖版摩托车图）

| 配置 | 后座灰块 | 辐条 | 风挡 | 结论 |
|---|---|---|---|---|
| 原始（无补边、无精修） | 大片灰块 | 糊掉 | 保住 | 不合格 |
| 仅方形补边 | 消失 | 保住 | 保住 | 可用 |
| 方形补边 + 形态学后处理 | 消失 | 保住 | **被吃掉** | 不可用 |
| 方形补边 + 低 alpha 清理 + 羽化 | 消失 | 保住 | 保住 | **最终采用** |

> `--post-process` 默认关闭：形态学后处理会把蒙版二值化，导致风挡、玻璃瓶、亚克力等半透明物体的本体消失（只剩一条轮廓）。

## 效果边界

模型对**单主体商品图**效果最好：

- ✅ 推荐：鞋子、包、手表、数码产品等单个主体，背景不是纯白
- ✅ 白底图也能处理，不会误伤主体
- ⚠️ 多主体静物（如香水 + 花瓶 + 水果同框）会**全部保留**，不会只保留一个物体
- ⚠️ 半透明物体（玻璃、纱）边缘可能不完美

如果需要「多主体只保留一个」，那属于交互式分割（点选目标），不在本项目范围内。

## 性能

4 核 CPU、`workers=4`：100 张 × 2 平台 = 200 个文件，**用时 146 秒**。按此推算 300 张约 7.3 分钟。

## 支持的输入格式

`.jpg .jpeg .png .webp .bmp .tif .tiff`

支持子文件夹：会递归扫描所有子目录，并在输出目录保持同样的层级结构。可以按类目分（如 `运动鞋/`、`女包/`），输出里也会分好。

## 项目结构

```text
ecom-img/
├── main.py               # 入口（GUI / CLI）
├── specs.yaml            # 平台规格表（可自行修改）
├── requirements.txt
├── 启动.bat              # 一键创建环境并启动
├── core/
│   ├── config.py         # 路径、配置、模型目录
│   ├── steps.py          # 图像处理原子步骤
│   └── pipeline.py       # 批量编排 + 并发 + 进度回调
├── gui/
│   └── app.py            # 图形界面（customtkinter）
├── hooks/
│   └── stub_pymatting.py # 打包时剔除 pymatting 的运行时桩
├── tests/
│   ├── verify_steps.py   # 核心逻辑自检（不需要 rembg）
│   └── e2e_test.py       # 端到端测试（合成图 → 抠图 → 校验）
├── tools/
│   ├── pull_model.py     # 多线程下载模型
│   ├── build_exe.py      # 打包 Windows 发布包
│   ├── fetch_test_images.py  # 抓取本地自测素材（可选）
│   └── matting_check.py  # 单图抠图诊断
└── docs/assets/          # README 配图
```

## 从源码打包 exe

```bat
.venv\Scripts\pip install pyinstaller
.venv\Scripts\python tools\build_exe.py
```

产物：

```text
dist\EcomImg\                 ← 发布目录（exe + 依赖 + 模型 + 规格表）
  ├─ 电商图片处理.exe          12.4 MB
  ├─ specs.yaml               平台规格（改这个即可）
  ├─ 使用说明.txt
  ├─ models\                  170 MB（内置抠图模型）
  └─ _internal\               193 MB（Python 运行时 + 依赖）
dist\EcomImg-win64.zip        238 MB  ← 发给用户的包
```

### 打包要点（踩过的坑）

| 事项 | 说明 |
|---|---|
| **模式选择** | 用 `--onedir` 而非 `--onefile`：启动快，且模型可外置 |
| **控制台** | 用 `--console` 打包，GUI 模式内部调 `ShowWindow(SW_HIDE)` 隐藏黑框，这样同一个 exe 既能双击用界面，也能被 RPA 用命令行调用 |
| **不能排除 `unittest`** | rembg 的依赖链需要它，排掉会导致启动即崩 |
| **剔除 pymatting 链** | `numba` + `llvmlite` 约 120MB，只服务 `alpha_matting`（本项目不用）。用 `hooks/stub_pymatting.py` 运行时打桩后可以安全排除，体积 494MB → 376MB |
| **模型外置** | 170MB 模型不打进 exe，放 `models/` 同目录，`app_root()` 在打包后会指向 exe 所在目录 |

### 体积构成

| 部分 | 体积 |
|---|---|
| 内置模型（isnet-general-use） | 170 MB |
| Python 运行时 + 依赖 | 193 MB |
| exe 本体 | 12 MB |
| **合计** | **376 MB**（压缩后 238 MB） |

再想瘦身可以尝试把 `scipy` / `skimage` 也改成懒加载（约再省 67MB），但它们被 rembg 主干引用，改动风险较高，暂不做。

## 本地自测素材（可选）

需要批量试跑时：

```bat
.venv\Scripts\python tools\fetch_test_images.py 100
```

会抓取 100 张商品图（10 个类目 × 10 张）到本地目录，**仅供本地功能测试**。

> ⚠️ 这类图片来自搜索引擎结果缓存，**不要对外分发或商用**，因此不进本仓库。需要可商用素材请用 Pexels / Unsplash 官方 API（需自备 Key）。

## 常见问题

<details>
<summary>提示「未找到本地模型，将尝试自动下载」？</summary>

首次运行正常，需要联网下载一次。下载完成后完全离线。嫌慢就用 `tools/pull_model.py` 多线程拉。
</details>

<details>
<summary>处理很慢？</summary>

抠图是 CPU 密集任务。把「并发数」调到 CPU 核数；或换轻量模型 `u2netp`（速度快但质量一般）。有独显的机器可以考虑换 onnxruntime-gpu，本项目默认走 CPU。
</details>

<details>
<summary>某几张图失败？</summary>

不会中断整批，失败的会在日志里列出文件名和原因。常见原因是图片损坏或格式异常。
</details>

<details>
<summary>透明底想输出 JPG？</summary>

JPG 不支持透明通道，程序会自动合成白底。要透明请选 PNG。
</details>

<details>
<summary>玻璃、风挡这类半透明物体丢了？</summary>

检查是否开了 `--post-process`。形态学后处理会把蒙版二值化，半透明区域会被削掉，默认关闭即可。
</details>

<details>
<summary>能处理多主体静物图吗？</summary>

能，但模型会保留**所有**主体，不会只留一个。需要点选分割请另找交互式工具。
</details>

## 赞赏

这个工具不收费，也没有广告。如果它帮你把一整批商品图一次处理完、省下一下午的重复劳动，愿意的话可以请我喝杯奶茶。

不着急，觉得有用再说。

<div align="center">
<img src="docs/assets/donate_qr.png" width="220" alt="微信赞赏码">
<br>
<sub>微信扫码赞赏</sub>
</div>

## 免责声明

- 平台尺寸规则会调整，`specs.yaml` 里的参数请以各平台官方最新商品发布规则为准
- 抠图效果受源图质量影响，重要商品建议人工过一遍再上架
- 本工具只在本机处理图片，不收集、不上传任何数据

## License

[MIT](LICENSE)
