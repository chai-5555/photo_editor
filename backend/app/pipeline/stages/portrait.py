"""人像阶段：原图人脸框跟随构图，分区处理每一张可见的脸。"""

import json

from ...algorithms import beauty
from ...schemas import Ops
from .geometry import crop_bounds


def _original_faces(ops: Ops) -> list[dict]:
    p = ops.portrait
    if p.faces:
        return [box.model_dump(exclude_none=True) for box in p.faces]
    # 兼容旧版只保存一个人脸框的请求。
    if p.detected and ops.advanced.faceBox:
        return [ops.advanced.faceBox]
    return []


def visible_faces(ops: Ops, source_shape: tuple[int, int]) -> list[dict]:
    """用同一套旋转、翻转、裁剪坐标变换映射人脸框和轮廓。"""
    faces = _original_faces(ops)
    if not faces:
        return []
    height, width = source_shape
    crop = ops.crop
    angle = crop.rotate % 360
    if angle in (90, 270):
        width, height = height, width
    left, top, right, bottom = crop_bounds(width, height, crop)

    def project(x, y):
        if angle == 90:
            x, y = 1 - y, x
        elif angle == 180:
            x, y = 1 - x, 1 - y
        elif angle == 270:
            x, y = y, 1 - x
        if crop.flipH:
            x = 1 - x
        if crop.flipV:
            y = 1 - y
        return (x * width - left) / (right - left), (y * height - top) / (bottom - top)

    result = []
    for box in faces:
        x, y, w, h = (box.get(k, 0.0) for k in ("x", "y", "w", "h"))
        cx, cy = project(x + w / 2, y + h / 2)
        if w <= 0 or h <= 0 or not (0 <= cx < 1 and 0 <= cy < 1):
            continue
        # 保留越界的坐标，绘制和生成掩膜时才裁掉画面外的部分。
        x0, y0 = project(x, y)
        x1, y1 = project(x + w, y + h)
        mapped = {"x": min(x0, x1), "y": min(y0, y1), "w": abs(x1 - x0), "h": abs(y1 - y0)}
        if box.get("outline"):
            mapped["outline"] = [project(px, py) for px, py in box["outline"]]
        result.append(mapped)
    return result


def active(ops: Ops) -> bool:
    p = ops.portrait
    return bool((p.faces or (p.detected and ops.advanced.faceBox)) and (p.smooth or p.whiten or p.slim))


def signature(ops: Ops) -> str:
    p = ops.portrait
    return json.dumps([_original_faces(ops), p.smooth, p.whiten, p.slim], sort_keys=True)


def apply(img, ops: Ops, boxes=None):
    if boxes is None:
        boxes = visible_faces(ops, img.shape[:2])
    p = ops.portrait
    return beauty.beautify_faces(
        img, boxes, smooth=p.smooth / 100, whiten=p.whiten / 100, slim=p.slim / 100,
        rotate=ops.crop.rotate, flip_h=ops.crop.flipH, flip_v=ops.crop.flipV,
    )


STAGE = {
    "name": "portrait",
    "active": active,
    "signature": signature,
    "apply": apply,
}
