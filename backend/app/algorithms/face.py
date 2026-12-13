"""人脸检测：OpenCV Haar 级联。

检测器是唯一允许使用的 OpenCV 高层接口（没有纯 numpy 的等价实现），
其余像素运算仍在 numpy 中完成。
"""

from pathlib import Path

import cv2
import numpy as np

# OpenCV 内部线程池与 FastAPI 的线程池叠加时会互相等待，
# 这里固定单线程：检测本身只有几十毫秒，稳定性比那点并行更重要。
cv2.setNumThreads(1)

_CASCADE: cv2.CascadeClassifier | None = None


def _cascade() -> cv2.CascadeClassifier:
    global _CASCADE
    if _CASCADE is None:
        root = Path(cv2.data.haarcascades) if hasattr(cv2, "data") else Path(".")
        model = root / "haarcascade_frontalface_default.xml"
        _CASCADE = cv2.CascadeClassifier(str(model))
    return _CASCADE


def warmup() -> None:
    """在服务启动时预加载模型，避免第一次请求变慢或在线程里初始化。"""
    _cascade()


def available() -> bool:
    detector = _cascade()
    return not detector.empty()


def detect_faces(
    img: np.ndarray,
    scale_factor: float = 1.12,
    min_neighbors: int = 5,
    min_size: int = 48,
) -> list[dict]:
    """输入 float32 RGB [0,1]，返回归一化人脸框（按面积从大到小）。"""
    detector = _cascade()
    if detector.empty():
        return []

    height, width = img.shape[:2]
    bgr = (np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)[..., ::-1]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    boxes = detector.detectMultiScale(
        gray,
        scaleFactor=scale_factor,
        minNeighbors=min_neighbors,
        minSize=(min_size, min_size),
    )
    faces = [
        {
            "x": round(float(x) / width, 4),
            "y": round(float(y) / height, 4),
            "w": round(float(w) / width, 4),
            "h": round(float(h) / height, 4),
            "score": 0.99,
        }
        for (x, y, w, h) in boxes
    ]
    return sorted(faces, key=lambda item: item["w"] * item["h"], reverse=True)
