"""几何变换：旋转、镜像、裁剪（比例或归一化矩形）。"""

from typing import Callable

import numpy as np

from ...schemas import Ops

RATIOS = {
    "1:1": 1.0,
    "4:3": 4 / 3,
    "3:4": 3 / 4,
    "16:9": 16 / 9,
    "9:16": 9 / 16,
}


def active(ops: Ops) -> bool:
    c = ops.crop
    return bool(
        c.rotate % 360
        or c.flipH
        or c.flipV
        or c.rect
        or c.ratio in RATIOS
    )


def signature(ops: Ops) -> str:
    return ops.crop.model_dump_json()


def _center_crop_to_ratio(img: np.ndarray, ratio: float) -> np.ndarray:
    h, w = img.shape[:2]
    current = w / h
    if abs(current - ratio) < 1e-3:
        return img
    if current > ratio:  # 太宽 → 裁左右
        new_w = max(1, int(round(h * ratio)))
        x0 = (w - new_w) // 2
        return img[:, x0 : x0 + new_w]
    new_h = max(1, int(round(w / ratio)))
    y0 = (h - new_h) // 2
    return img[y0 : y0 + new_h, :]


def _crop_rect(img: np.ndarray, rect: list[float]) -> np.ndarray:
    """归一化 [x, y, w, h] → 像素裁剪。"""
    h, w = img.shape[:2]
    x, y, rw, rh = rect
    x0 = int(round(max(0.0, min(1.0, x)) * w))
    y0 = int(round(max(0.0, min(1.0, y)) * h))
    x1 = int(round(max(0.0, min(1.0, x + rw)) * w))
    y1 = int(round(max(0.0, min(1.0, y + rh)) * h))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return img
    return img[y0:y1, x0:x1]


def apply(img: np.ndarray, ops: Ops) -> np.ndarray:
    c = ops.crop
    rotate = int(c.rotate) % 360
    if rotate not in (0, 90, 180, 270):
        rotate = 0

    # 旋转（顺时针）：np.rot90 默认逆时针，k 取负
    if rotate == 90:
        img = np.rot90(img, k=-1)
    elif rotate == 180:
        img = np.rot90(img, k=2)
    elif rotate == 270:
        img = np.rot90(img, k=1)

    if c.flipH:
        img = img[:, ::-1]
    if c.flipV:
        img = img[::-1, :]

    if c.rect and len(c.rect) == 4:
        img = _crop_rect(img, c.rect)

    ratio = RATIOS.get(c.ratio)
    if ratio:
        img = _center_crop_to_ratio(img, ratio)

    return np.ascontiguousarray(img, dtype=np.float32)


STAGE = {
    "name": "geometry",
    "active": active,
    "signature": signature,
    "apply": apply,
}
