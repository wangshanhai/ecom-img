# -*- coding: utf-8 -*-
"""
PyInstaller 运行时钩子：为被剔除的 pymatting 安装桩模块。

pymatting 只用于 rembg 的 alpha_matting 功能（我们不用），
但它被 rembg/bg.py 在模块顶层导入，所以不能简单 --exclude，
否则打包后 `import rembg` 会直接失败。

这个钩子在程序启动最早期把桩塞进 sys.modules，
让导入通过；若真调用到相关函数，会抛出明确错误。

省下的体积：numba + llvmlite 约 120MB。
"""
import sys
import types


def _make(name: str, attrs: dict) -> types.ModuleType:
    mod = types.ModuleType(name)

    def _missing(attr):
        def _f(*args, **kwargs):
            raise RuntimeError(
                f"{name}.{attr} 不可用：精简打包已移除 pymatting，"
                f"仅 alpha_matting（软边抠图）需要它。"
            )
        return _f

    for a in attrs:
        setattr(mod, a, _missing(a))
    sys.modules[name] = mod
    return mod


try:
    import pymatting  # noqa: F401
except Exception:
    _make("pymatting", {})
    _make("pymatting.alpha", {})
    _make("pymatting.alpha.estimate_alpha_cf", {"estimate_alpha_cf": None})
    _make("pymatting.foreground", {})
    _make("pymatting.foreground.estimate_foreground_ml",
          {"estimate_foreground_ml": None})
    _make("pymatting.util", {})
    _make("pymatting.util.util", {"stack_images": None})
