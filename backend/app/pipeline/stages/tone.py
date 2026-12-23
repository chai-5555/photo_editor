"""点运算：曝光、亮度、对比度、光感、高光/阴影、饱和度。

全部为逐像素变换，复杂度 O(N)，用 numpy 向量化实现。
"""

import numpy as np

from ...schemas import Ops

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def active(ops: Ops) -> bool:
    b = ops.basic
    return any(
        (
            b.exposure,
            b.brightness,
            b.light,
            b.contrast,
            b.highlights,
            b.shadows,
            b.saturation,
            b.vibrance,
        )
    )


def signature(ops: Ops) -> str:
    return ops.basic.model_dump_json()


def apply(img: np.ndarray, ops: Ops) -> np.ndarray:
    b = ops.basic

    # 曝光：线性倍增 2^EV；亮度：加常数；对比度：以 0.5 为中心拉伸
    exposure_gain = 2.0 ** (b.exposure / 100.0)
    brightness_offset = b.brightness / 100.0 * 0.5
    contrast = 1.0 + b.contrast / 100.0 * 0.5

    out = img * np.float32(exposure_gain)
    out += np.float32(brightness_offset)
    out = (out - 0.5) * np.float32(contrast) + 0.5

    # 光感：按通道做 Gamma 校正。先限制到 [0, 1]，避免负数的分数次幂。
    if b.light:
        gamma = 2.0 ** (0.6 * b.light / 100.0)
        np.clip(out, 0.0, 1.0, out=out)
        np.power(out, np.float32(1.0 / gamma), out=out)

    # 高光 / 阴影：按亮度加权，避免整体漂移
    if b.highlights or b.shadows:
        lum = np.clip(out @ LUMA, 0.0, 1.0)
        w_shadow = (1.0 - lum) ** 2
        w_highlight = lum**2
        delta = (b.shadows / 100.0 * 0.22) * w_shadow * (1.0 - lum)
        delta = delta + (b.highlights / 100.0 * 0.22) * w_highlight
        out = out + delta[..., None]

    # 饱和度 / 鲜艳度：与灰度做线性混合，保持亮度
    if b.saturation or b.vibrance:
        gray = (out @ LUMA)[..., None]
        # -100 完全去色、+100 翻倍；鲜艳度在此基础上小幅加权
        k = max(0.0, 1.0 + b.saturation / 100.0 + b.vibrance / 100.0 * 0.25)
        out = gray + (out - gray) * np.float32(k)

    return np.clip(out, 0.0, 1.0).astype(np.float32)


STAGE = {
    "name": "tone",
    "active": active,
    "signature": signature,
    "apply": apply,
}
