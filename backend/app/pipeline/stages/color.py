"""色彩阶段：白平衡（色温 / 色调）+ 预设滤镜。

预设滤镜不是"神秘配方"，而是若干基础变换的参数组合：
色温偏移、饱和度、对比度、黑位抬升。这样报告里可以逐项解释。
"""

import numpy as np

from ...schemas import Ops

# 参数单位与前端滑块一致（-100..100），lift 为 0..1 的黑位抬升
PRESETS: dict[str, dict[str, float]] = {
    "none": {"temp": 0, "tint": 0, "sat": 0, "contrast": 0, "lift": 0},
    "warm": {"temp": 55, "tint": 6, "sat": 10, "contrast": 0, "lift": 0},
    "cold": {"temp": -50, "tint": -6, "sat": 8, "contrast": 0, "lift": 0},
    "film": {"temp": 15, "tint": 0, "sat": -12, "contrast": -8, "lift": 0.03},
    "mono": {"temp": 0, "tint": 0, "sat": -100, "contrast": 12, "lift": 0},
    "fade": {"temp": 0, "tint": 0, "sat": -35, "contrast": -10, "lift": 0.08},
    "vivid": {"temp": 0, "tint": 0, "sat": 45, "contrast": 8, "lift": 0},
}

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _preset(filter_id: str) -> dict[str, float]:
    return PRESETS.get(filter_id, PRESETS["none"])


def active(ops: Ops) -> bool:
    c = ops.color
    if c.temperature or c.tint:
        return True
    preset = _preset(c.filterId)
    if c.filterId == "none" or c.filterStrength <= 0:
        return False
    return any(preset[key] for key in ("temp", "tint", "sat", "contrast", "lift"))


def signature(ops: Ops) -> str:
    return ops.color.model_dump_json()


def apply(img: np.ndarray, ops: Ops):
    c = ops.color
    preset = _preset(c.filterId)
    strength = 0.0 if c.filterId == "none" else max(0.0, min(1.0, c.filterStrength / 100.0))

    temp = c.temperature / 100.0 + preset["temp"] / 100.0 * strength
    tint = c.tint / 100.0 + preset["tint"] / 100.0 * strength
    sat = preset["sat"] * strength
    contrast = preset["contrast"] * strength
    lift = preset["lift"] * strength

    out = img

    # 白平衡：红/蓝反向偏移表示色温，绿/品红表示色调；整体做亮度归一
    if abs(temp) > 1e-6 or abs(tint) > 1e-6:
        r_gain = 1.0 + 0.25 * temp
        b_gain = 1.0 - 0.25 * temp
        g_gain = 1.0 - 0.18 * tint
        luma_gain = float(np.dot(LUMA, [r_gain, g_gain, b_gain]))
        scale = 1.0 / max(luma_gain, 1e-3)
        gains = np.array([r_gain, g_gain, b_gain], dtype=np.float32) * scale
        out = out * gains

    # 预设滤镜的饱和度 / 对比度 / 黑位
    if abs(sat) > 1e-6:
        gray = (out @ LUMA)[..., None]
        k = max(0.0, 1.0 + sat / 100.0)
        out = gray + (out - gray) * np.float32(k)

    if abs(contrast) > 1e-6:
        factor = 1.0 + contrast / 100.0 * 0.5
        out = (out - 0.5) * np.float32(factor) + 0.5

    if lift > 1e-6:
        out = out * np.float32(1.0 - lift) + np.float32(lift)

    return np.clip(out, 0.0, 1.0).astype(np.float32)


STAGE = {
    "name": "color",
    "active": active,
    "signature": signature,
    "apply": apply,
}
