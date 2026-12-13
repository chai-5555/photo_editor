"""色调曲线：把 RGB / R / G / B 四组控制点编译成三张 256 级 LUT 后查表。

先应用 RGB 曲线，再按通道应用各自的曲线，即 LUT_c = f_c(f_rgb(i))。
"""

import numpy as np

from ...algorithms import curve as curve_algo
from ...schemas import Ops

IDENTITY = [(0.0, 0.0), (1.0, 1.0)]


def _points(ops: Ops, key: str) -> list[tuple[float, float]]:
    pts = ops.curve.points.get(key)
    if not pts:
        return IDENTITY
    return [(p.x, p.y) for p in pts]


def active(ops: Ops) -> bool:
    keys = ("rgb", "r", "g", "b")
    return any(not curve_algo.is_identity(_points(ops, k)) for k in keys)


def signature(ops: Ops) -> str:
    return ops.curve.model_dump_json()


def build_channel_luts(ops: Ops) -> np.ndarray:
    """返回形状 (3, 256) 的 float32 LUT：先 RGB 再单通道复合。"""
    base = curve_algo.build_lut(_points(ops, "rgb"))
    out = np.empty((3, 256), dtype=np.float32)
    base_idx = np.clip((base * 255.0 + 0.5), 0.0, 255.0).astype(np.intp)

    for idx, key in enumerate(("r", "g", "b")):
        if curve_algo.is_identity(_points(ops, key)):
            out[idx] = base
        else:
            channel = curve_algo.build_lut(_points(ops, key))
            out[idx] = channel[base_idx]
    return out


def apply(img: np.ndarray, ops: Ops) -> np.ndarray:
    luts = build_channel_luts(ops)
    identity = np.arange(256, dtype=np.float32) / 255.0
    out = img.copy()
    for c in range(3):
        # 恒等通道直接跳过，避免多一次 8bit 量化损失
        if np.allclose(luts[c], identity, atol=1e-6):
            continue
        idx = curve_algo.to_lut_index(img[..., c])
        out[..., c] = luts[c][idx]
    return out.astype(np.float32)


STAGE = {
    "name": "curve",
    "active": active,
    "signature": signature,
    "apply": apply,
}
