"""局部美颜：椭圆掩膜 + 羽化 + 保边平滑 + 美白 + 瘦脸。

两个关键点：
1. 只在人脸框的外接矩形（ROI）里计算，大图上避免全图运算；
2. 掩膜外像素必须逐位不变——所有步骤都用 np.where(mask > 0, 处理结果, 原图) 合成。
"""

import numpy as np

from .filters import guided_filter_self

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def ellipse_mask_local(
    height: int,
    width: int,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    feather: float = 0.3,
) -> np.ndarray:
    """在给定坐标系里生成椭圆掩膜，椭圆外恒为 0。"""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    distance = np.sqrt(((xx - cx) / max(rx, 1e-3)) ** 2 + ((yy - cy) / max(ry, 1e-3)) ** 2)
    t = np.clip((1.0 - distance) / feather, 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)  # smoothstep 羽化


def ellipse_geometry(height: int, width: int, box: dict[str, float], expand: float = 1.25):
    cx = (float(box.get("x", 0.0)) + float(box.get("w", 0.0)) / 2.0) * width
    cy = (float(box.get("y", 0.0)) + float(box.get("h", 0.0)) / 2.0) * height
    rx = max(6.0, float(box.get("w", 0.2)) / 2.0 * width * expand)
    ry = max(6.0, float(box.get("h", 0.2)) / 2.0 * height * expand)
    return cx, cy, rx, ry


def ellipse_mask(height: int, width: int, box: dict[str, float], expand: float = 1.25, feather: float = 0.3):
    cx, cy, rx, ry = ellipse_geometry(height, width, box, expand)
    return ellipse_mask_local(height, width, cx, cy, rx, ry, feather), (cx, cy, rx, ry)


def smooth_face(img: np.ndarray, mask: np.ndarray, strength: float) -> np.ndarray:
    """导向滤波磨皮：低频更平滑、高频保留，避免"塑料脸"。"""
    if strength <= 0:
        return img
    smoothed = guided_filter_self(img, radius=4, eps=0.02 + 0.03 * strength)
    alpha = (mask * (0.75 * strength))[..., None]
    blended = img + (smoothed - img) * alpha
    return np.where(mask[..., None] > 0, blended, img).astype(np.float32)


def whiten_face(img: np.ndarray, mask: np.ndarray, strength: float) -> np.ndarray:
    """美白：gamma 提亮，限制在掩膜内。"""
    if strength <= 0:
        return img
    gamma = 1.0 / (1.0 + 0.55 * strength)
    lifted = np.power(np.clip(img, 1e-6, 1.0), gamma)
    alpha = (mask * 0.85)[..., None]
    blended = img + (lifted - img) * alpha
    return np.where(mask[..., None] > 0, blended, img).astype(np.float32)


def _bilinear(img: np.ndarray, src_x: np.ndarray, src_y: np.ndarray) -> np.ndarray:
    height, width = img.shape[:2]
    x0 = np.clip(np.floor(src_x).astype(np.int32), 0, width - 1)
    y0 = np.clip(np.floor(src_y).astype(np.int32), 0, height - 1)
    x1 = np.clip(x0 + 1, 0, width - 1)
    y1 = np.clip(y0 + 1, 0, height - 1)
    wx = (src_x - x0)[..., None].astype(np.float32)
    wy = (src_y - y0)[..., None].astype(np.float32)

    top = img[y0, x0] * (1.0 - wx) + img[y0, x1] * wx
    bottom = img[y1, x0] * (1.0 - wx) + img[y1, x1] * wx
    return (top * (1.0 - wy) + bottom * wy).astype(np.float32)


def slim_face(
    img: np.ndarray,
    mask: np.ndarray,
    geometry: tuple[float, float, float, float],
    strength: float,
) -> np.ndarray:
    """瘦脸：以脸中心为圆心的局部反向映射，影响半径严格小于掩膜半径。"""
    if strength <= 0:
        return img
    cx, cy, rx, ry = geometry
    radius = min(rx, ry) * 0.9
    if radius <= 2:
        return img
    amount = 0.08 * float(np.clip(strength, 0.0, 1.0))

    height, width = img.shape[:2]
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    dx = xx - cx
    dy = yy - cy
    distance = np.sqrt(dx * dx + dy * dy)

    inside = distance < radius
    scale = np.ones_like(distance)
    shrink = 1.0 - amount * (1.0 - distance[inside] / radius) ** 2
    scale[inside] = 1.0 / np.maximum(shrink, 1e-3)

    warped = _bilinear(img, cx + dx * scale, cy + dy * scale)
    return np.where(mask[..., None] > 0, warped, img).astype(np.float32)


def beautify(
    img: np.ndarray,
    box: dict[str, float],
    smooth: float,
    whiten: float,
    slim: float,
    return_mask: bool = False,
):
    """完整美颜流程。只处理人脸外接矩形，返回 (结果, 可选的全图 mask)。"""
    height, width = img.shape[:2]
    cx, cy, rx, ry = ellipse_geometry(height, width, box)

    margin = 4
    x0 = max(0, int(np.floor(cx - rx)) - margin)
    x1 = min(width, int(np.ceil(cx + rx)) + margin)
    y0 = max(0, int(np.floor(cy - ry)) - margin)
    y1 = min(height, int(np.ceil(cy + ry)) + margin)
    if x1 - x0 < 8 or y1 - y0 < 8:
        empty = np.zeros((height, width), dtype=np.float32) if return_mask else None
        return img, empty

    roi_width = x1 - x0
    roi_height = y1 - y0
    local_geometry = (cx - x0, cy - y0, rx, ry)
    mask = ellipse_mask_local(roi_height, roi_width, *local_geometry)

    roi = img[y0:y1, x0:x1]
    roi = slim_face(roi, mask, local_geometry, slim)
    roi = smooth_face(roi, mask, smooth)
    roi = whiten_face(roi, mask, whiten)

    out = img.copy()
    out[y0:y1, x0:x1] = roi

    if not return_mask:
        return out, None

    full_mask = np.zeros((height, width), dtype=np.float32)
    full_mask[y0:y1, x0:x1] = mask
    return out, full_mask
