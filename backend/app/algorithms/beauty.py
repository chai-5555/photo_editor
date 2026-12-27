"""根据检测到的面部轮廓生成掩膜，逐张脸做局部瘦脸、磨皮和美白。"""

import cv2
import numpy as np

from .filters import guided_filter_self


def contour_mask_local(height: int, width: int, points: np.ndarray, feather_px: float) -> np.ndarray:
    """以像素中心判断是否在多边形内，沿轮廓向内羽化，外部权重始终为 0。"""
    # 逐行找到与轮廓的交点。每跨过一次边界，就在“脸外”和“脸内”之间切换。
    crossings = np.zeros((height, width + 1), dtype=np.uint8)
    for (x0, y0), (x1, y1) in zip(points, np.roll(points, -1, axis=0)):
        start = max(0, int(np.ceil(min(y0, y1) - 0.5)))
        end = min(height, int(np.ceil(max(y0, y1) - 0.5)))
        if start >= end:
            continue
        rows = np.arange(start, end)
        x = x0 + (rows + 0.5 - y0) * (x1 - x0) / (y1 - y0)
        cols = np.clip(np.ceil(x - 0.5), 0, width).astype(np.intp)
        crossings[rows, cols] ^= 1
    inside = np.bitwise_xor.accumulate(crossings[:, :width], axis=1)

    # 到最近外部像素的距离决定权重。只在内部做平滑过渡，避免背景被美白。
    distance = cv2.distanceTransform(inside, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    t = np.clip((distance - 0.5) / max(feather_px, 1.0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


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


def ellipse_geometry(height: int, width: int, box: dict[str, float], expand: float = 1.0):
    # 矩形坐标以像素边界为基准，采样网格的整数索引对应像素中心。
    cx = (box["x"] + box["w"] / 2.0) * width - 0.5
    cy = (box["y"] + box["h"] / 2.0) * height - 0.5
    # 椭圆内接于检测框，留出边缘，避免扩到衣领和背景。
    rx = float(box["w"]) * width * 0.46 * expand
    ry = float(box["h"]) * height * 0.46 * expand
    return cx, cy, rx, ry


def ellipse_mask(height: int, width: int, box: dict[str, float], expand: float = 1.0, feather: float = 0.3):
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
    src_x = np.clip(src_x, 0, width - 1)
    src_y = np.clip(src_y, 0, height - 1)
    x0 = np.floor(src_x).astype(np.int32)
    y0 = np.floor(src_y).astype(np.int32)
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
    *,
    rotate: int = 0,
    flip_h: bool = False,
    flip_v: bool = False,
) -> np.ndarray:
    """沿脸颊水平方向反向采样，避开眼睛和中线。构图变换后，脸颊方向同步变化。"""
    if strength <= 0:
        return img
    cx, cy, rx, ry = geometry
    yy, xx = np.indices(img.shape[:2], dtype=np.float32)
    u, v = (xx - cx) / rx, (yy - cy) / ry
    angle = rotate % 360
    sideways = angle in (90, 270)
    across = v if sideways else u
    down = u if sideways else v
    if angle in (90, 180):
        down = -down
    if (sideways and flip_h) or (not sideways and flip_v):
        down = -down

    # 两侧脸颊的权重最高，向上、向下和向脸部中央平滑减弱。
    cheek = np.exp(-((np.abs(across) - 0.62) / 0.32) ** 2 - ((down - 0.28) / 0.42) ** 2)
    offset = 0.12 * strength * cheek * mask * across
    src_x = xx if sideways else xx + offset * rx
    src_y = yy + offset * ry if sideways else yy
    return _bilinear(img, src_x, src_y)


def beautify_faces(
    img: np.ndarray,
    boxes: list[dict],
    smooth: float,
    whiten: float,
    slim: float,
    *,
    rotate: int = 0,
    flip_h: bool = False,
    flip_v: bool = False,
    return_mask: bool = False,
):
    """所有脸都从同一张输入图取像素。重叠位置使用较大的掩膜权重，避免重复美颜。"""
    height, width = img.shape[:2]
    out = img.copy()
    weights = np.zeros((height, width), dtype=np.float32) if return_mask or len(boxes) > 1 else None

    for box in boxes:
        # 保留原有瘦脸所用的中心和尺度，掩膜单独使用真实轮廓。
        cx, cy, rx, ry = ellipse_geometry(height, width, box)
        outline = box.get("outline")
        if outline is not None:
            # 消除旋转、镜像产生的浮点尾差，避免恰在整数边界的坐标被取整到相邻像素。
            points = np.round(np.asarray(outline, dtype=np.float64) * (width, height), 8)
            # 留一圈外部像素用于测距，不截断额头、脸颊和下巴。
            left, top = points.min(axis=0)
            right, bottom = points.max(axis=0)
            x0, y0 = max(0, int(np.floor(left)) - 1), max(0, int(np.floor(top)) - 1)
            x1, y1 = min(width, int(np.ceil(right)) + 1), min(height, int(np.ceil(bottom)) + 1)
        else:
            # 兼容只有矩形框、没有关键点的旧版请求。
            x0, y0 = max(0, int(np.floor(cx - rx))), max(0, int(np.floor(cy - ry)))
            x1, y1 = min(width, int(np.ceil(cx + rx)) + 1), min(height, int(np.ceil(cy + ry)) + 1)
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue

        geometry = (cx - x0, cy - y0, rx, ry)
        if outline is not None:
            mask = contour_mask_local(y1 - y0, x1 - x0, points - (x0, y0), 0.3 * min(rx, ry))
        else:
            mask = ellipse_mask_local(y1 - y0, x1 - x0, *geometry)
        region = np.s_[y0:y1, x0:x1]
        roi = slim_face(img[region], mask, geometry, slim, rotate=rotate, flip_h=flip_h, flip_v=flip_v)
        roi = smooth_face(roi, mask, smooth)
        roi = whiten_face(roi, mask, whiten)

        if weights is None:
            use = mask > 0
        else:
            use = mask > weights[region]
            np.maximum(weights[region], mask, out=weights[region])
        np.copyto(out[region], roi, where=use[..., None])

    return (out, weights) if return_mask else out


def beautify(img, box, smooth, whiten, slim, return_mask=False):
    """保留单人调用方式，第二项为可选的全图掩膜。"""
    if return_mask:
        return beautify_faces(img, [box], smooth, whiten, slim, return_mask=True)
    return beautify_faces(img, [box], smooth, whiten, slim), None
