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


def apply(img: np.ndarray, ops: Ops):
    h, s, v = colorspace.rgb_to_hsv(img)

    dh = np.zeros_like(h)
    ds = np.zeros_like(h)
    dv = np.zeros_like(h)

    for key, center in CENTERS.items():
        hue_shift = ops.hsl.hue.get(key, 0)
        sat_shift = ops.hsl.saturation.get(key, 0)
        lum_shift = ops.hsl.luminance.get(key, 0)
        if not (hue_shift or sat_shift or lum_shift):
            continue
        w = hue_weight(h, center)
        dh += w * float(hue_shift)
        ds += w * (sat_shift / 100.0)
        dv += w * (lum_shift / 100.0)

    h2 = h + dh
    s2 = np.clip(s * (1.0 + ds), 0.0, 1.0)
    v2 = np.clip(v * (1.0 + dv * 0.6), 0.0, 1.0)
    return colorspace.hsv_to_rgb(h2, s2, v2)


STAGE = {
    "name": "hsl",
    "active": active,
    "signature": signature,
    "apply": apply,
}
