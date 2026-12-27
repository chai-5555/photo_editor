"""MediaPipe Face Landmarker：检测原图中的人脸框和面部关键点。"""

from pathlib import Path
from threading import Lock

import cv2
import numpy as np

from .codec import to_uint8

# Google MediaPipe Face Landmarker (float16/1)，模型随项目提供，推理时无需联网。
# https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
_MODEL = Path(__file__).resolve().parents[1] / "models" / "face_landmarker.task"
_MAX_FACES = 16
_lock = Lock()
_landmarker = None
cv2.setNumThreads(1)


def _get_model():
    """在锁内调用。使用模型字节，避免 Windows 中文路径影响原生库加载。"""
    global _landmarker
    if _landmarker is None:
        import mediapipe as mp

        options = mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=_MODEL.read_bytes()),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_faces=_MAX_FACES,
        )
        _landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(options)
    return _landmarker


def warmup() -> None:
    with _lock:
        _get_model()


def available() -> bool:
    try:
        warmup()
        return True
    except (ImportError, OSError, RuntimeError, ValueError):
        return False


def close() -> None:
    global _landmarker
    with _lock:
        if _landmarker is not None:
            _landmarker.close()
            _landmarker = None


def _overlap(a, b) -> float:
    """两个矩形的交并比，用于合并重叠区域内的同一张脸。"""
    x, y, w, h = a
    u, v, p, q = b
    dx = max(0, min(x + w, u + p) - max(x, u))
    dy = max(0, min(y + h, v + q) - max(y, v))
    intersection = dx * dy
    return intersection / (w * h + p * q - intersection)


def _regions(width: int, height: int):
    """先看全图，再用重叠窗口补检合照中的小脸；每个方向最多取三块。"""
    yield 0, 0, width, height
    if min(width, height) < 128:
        return
    side = min(width, height, max(width, height) // 2)
    tw, th = max(side, width // 2), max(side, height // 2)

    def starts(length, size):
        span = length - size
        if span == 0:
            return (0,)
        return (0, span // 2, span) if span > size * 0.6 else (0, span)

    for y in starts(height, th):
        for x in starts(width, tw):
            yield x, y, tw, th


def _box(points, region, width: int, height: int):
    """局部关键点 → 整图像素坐标。跳过被窗口内部边界截断的脸。"""
    x, y, w, h = region
    xs = [pt.x for pt in points]
    ys = [pt.y for pt in points]
    left, right = min(xs), max(xs)
    top, bottom = min(ys), max(ys)
    if ((x > 0 and left < 0.01) or (x + w < width and right > 0.99)
            or (y > 0 and top < 0.01) or (y + h < height and bottom > 0.99)):
        return None
    x0, x1 = max(0.0, x + left * w), min(width, x + right * w)
    y0, y1 = max(0.0, y + top * h), min(height, y + bottom * h)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    return x0, y0, x1 - x0, y1 - y0


def detect_faces(img: np.ndarray) -> tuple[list[dict[str, float]], list[list[tuple[float, float]]]]:
    """按相同顺序返回美颜用的人脸框和预览用的二维关键点，坐标相对于整张原图。"""
    import mediapipe as mp

    height, width = img.shape[:2]
    rgb = to_uint8(img)
    accepted = []
    with _lock:
        model = _get_model()
        for region in _regions(width, height):
            x, y, w, h = region
            patch = np.ascontiguousarray(rgb[y:y+h, x:x+w])
            result = model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=patch))
            for points in result.face_landmarks:
                box = _box(points, region, width, height)
                if box and not any(_overlap(box, other) >= 0.4 for other, _ in accepted):
                    # 补检窗口的局部坐标要先平移回原图，再随人脸一起去重、排序。
                    landmarks = [((x + pt.x * w) / width, (y + pt.y * h) / height) for pt in points]
                    accepted.append((box, landmarks))
    accepted.sort(key=lambda item: (-item[0][2] * item[0][3], item[0][0], item[0][1]))
    selected = accepted[:_MAX_FACES]
    boxes = [
        {"x": x / width, "y": y / height, "w": w / width, "h": h / height}
        for (x, y, w, h), _ in selected
    ]
    return boxes, [landmarks for _, landmarks in selected]
