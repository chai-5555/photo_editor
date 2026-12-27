"""几何变换：旋转、镜像、裁剪（比例或归一化矩形）。"""

import numpy as np

from ...schemas import CropOps, Ops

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


def crop_bounds(width: int, height: int, crop: CropOps) -> tuple[int, int, int, int]:
    """旋转和翻转完成后的有效裁剪边界，像素裁剪与人脸坐标共用。"""
    x0, y0, x1, y1 = 0, 0, width, height
    if crop.rect and len(crop.rect) == 4:
        x, y, w, h = crop.rect
        x0 = round(max(0.0, min(1.0, x)) * width)
        y0 = round(max(0.0, min(1.0, y)) * height)
        x1 = round(max(0.0, min(1.0, x + w)) * width)
        y1 = round(max(0.0, min(1.0, y + h)) * height)
        if x1 - x0 < 8 or y1 - y0 < 8:
            x0, y0, x1, y1 = 0, 0, width, height

    ratio = RATIOS.get(crop.ratio)
    w, h = x1 - x0, y1 - y0
    if ratio and abs(w / h - ratio) >= 1e-3:
        if w / h > ratio:
            new_w = max(1, round(h * ratio))
            x0 += (w - new_w) // 2
            x1 = x0 + new_w
        else:
            new_h = max(1, round(w / ratio))
            y0 += (h - new_h) // 2
            y1 = y0 + new_h
    return x0, y0, x1, y1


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

    x0, y0, x1, y1 = crop_bounds(img.shape[1], img.shape[0], c)
    return np.ascontiguousarray(img[y0:y1, x0:x1], dtype=np.float32)


STAGE = {
    "name": "geometry",
    "active": active,
    "signature": signature,
    "apply": apply,
}
