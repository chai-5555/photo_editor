"""细节阶段：降噪（导向滤波）→ 清晰度（局部对比）→ 锐化（USM）。"""

import numpy as np

from ...algorithms import filters
from ...schemas import Ops


def active(ops: Ops) -> bool:
    d = ops.detail
    return bool(d.sharpen or d.denoise or d.clarity)


def signature(ops: Ops) -> str:
    return ops.detail.model_dump_json()


def apply(img: np.ndarray, ops: Ops):
    d = ops.detail
    out = img

    if d.denoise > 0:
        out = filters.denoise(out, d.denoise / 100.0)

    if d.clarity:
        height, width = out.shape[:2]
        radius = max(12, int(min(height, width) * 0.03))
        out = filters.clarity(out, d.clarity / 100.0 * 0.6, radius=radius)

    if d.sharpen > 0:
        sigma = 1.0 + d.sharpen / 100.0 * 1.2
        amount = d.sharpen / 100.0 * 0.9
        out = filters.unsharp_mask(out, sigma=sigma, amount=amount)

    return np.clip(out, 0.0, 1.0).astype(np.float32)


STAGE = {
    "name": "filter",
    "active": active,
    "signature": signature,
    "apply": apply,
}
