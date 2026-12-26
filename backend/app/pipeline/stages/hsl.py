"""HSL 阶段：8 个色相区间分别调整色相 / 饱和度 / 明度。

关键在权重函数：每个区间用余弦窗衰减，相邻区间平滑过渡，避免调色出现色带。
"""

import numpy as np

from ...algorithms import colorspace
from ...schemas import Ops

CENTERS = {
    "red": 0.0,
    "orange": 30.0,
    "yellow": 60.0,
    "green": 120.0,
    "cyan": 180.0,
    "blue": 220.0,
    "purple": 280.0,
    "magenta": 320.0,
}

SPREAD = 45.0  # 每个区间的影响半宽（度）


def active(ops: Ops) -> bool:
    h = ops.hsl
    values = list(h.hue.values()) + list(h.saturation.values()) + list(h.luminance.values())
    return any(abs(v) > 0 for v in values)


def signature(ops: Ops) -> str:
    return ops.hsl.model_dump_json()


def hue_weight(hue: np.ndarray, center: float) -> np.ndarray:
    """环形距离 + 余弦窗。"""
    distance = np.abs(((hue - center + 180.0) % 360.0) - 180.0)
    weight = np.cos(np.deg2rad(90.0 * np.minimum(distance, SPREAD) / SPREAD))
    return np.where(distance < SPREAD, weight, 0.0).astype(np.float32)


def apply(img: np.ndarray, ops: Ops) -> np.ndarray:
    if not active(ops):
        return img
    h, s, lightness = colorspace.rgb_to_hsl(img)

    dh = np.zeros_like(h)
    ds = np.zeros_like(h)
    dl = np.zeros_like(h)

    # 所有色区使用调整前的色相计算权重，先叠加，再一次性调整。
    for key, center in CENTERS.items():
        hue_shift = ops.hsl.hue.get(key, 0)
        sat_shift = ops.hsl.saturation.get(key, 0)
        lum_shift = ops.hsl.luminance.get(key, 0)
        if not (hue_shift or sat_shift or lum_shift):
            continue
        w = hue_weight(h, center)
        dh += w * float(hue_shift)
        ds += w * (sat_shift / 100.0)
        dl += w * (lum_shift / 100.0)

    # 无彩色的 H=0 只是占位，不属于红色区。未命中的像素也保留原值。
    unchanged = (s == 0) | ((dh == 0) & (ds == 0) & (dl == 0))
    h2 = h + dh  # hsl_to_rgb 中统一按 360° 取模
    s2 = np.clip(s * (1.0 + ds), 0.0, 1.0)

    # 正向走向白色，负向走向黑色。色区重叠时最多走完剩余距离。
    np.clip(dl, -1.0, 1.0, out=dl)
    distance = np.where(dl >= 0, 1.0 - lightness, lightness)
    lightness2 = lightness + distance * dl
    rgb = colorspace.hsl_to_rgb(h2, s2, lightness2)
    np.copyto(rgb, img, where=unchanged[..., None])
    return rgb


STAGE = {
    "name": "hsl",
    "active": active,
    "signature": signature,
    "apply": apply,
}
