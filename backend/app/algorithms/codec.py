"""图像编解码与缩放。

注意：Windows 上 cv2.imread / imwrite 不支持非 ASCII 路径，
统一走 np.fromfile + cv2.imdecode / cv2.imencode + tofile。
"""

import cv2
import numpy as np


def decode_bytes(data: bytes) -> np.ndarray:
    """bytes -> float32 RGB，范围 [0, 1]，形状 HxWx3。"""
    buf = np.frombuffer(data, dtype=np.uint8)
    bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("图像解码失败")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return (rgb.astype(np.float32) / 255.0)


def decode_file(path) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)
    bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"图像解码失败: {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def to_uint8(img: np.ndarray) -> np.ndarray:
    return (np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def encode(img: np.ndarray, fmt: str = "jpeg", quality: int = 90) -> tuple[bytes, str]:
    """float32 RGB -> 编码字节 + content-type。"""
    bgr = to_uint8(img)[:, :, ::-1]
    fmt = fmt.lower()

    if fmt in ("jpg", "jpeg"):
        ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
        media = "image/jpeg"
    elif fmt == "png":
        ok, buf = cv2.imencode(".png", bgr, [int(cv2.IMWRITE_PNG_COMPRESSION), 3])
        media = "image/png"
    elif fmt == "webp":
        ok, buf = cv2.imencode(".webp", bgr, [int(cv2.IMWRITE_WEBP_QUALITY), int(quality)])
        media = "image/webp"
    else:
        raise ValueError(f"不支持的导出格式: {fmt}")

    if not ok:
        raise RuntimeError("图像编码失败")
    return buf.tobytes(), media


def resize_long_edge(img: np.ndarray, max_size: int) -> np.ndarray:
    """长边缩放到 max_size，短边等比；用 INTER_AREA 抗锯齿。"""
    h, w = img.shape[:2]
    longest = max(h, w)
    if max_size <= 0 or longest <= max_size:
        return img
    scale = max_size / float(longest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
