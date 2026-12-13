"""直方图统计。"""

import numpy as np


def rgb_histogram(img: np.ndarray, bins: int = 256) -> dict:
    """float32 RGB [0,1] → 三通道 256 桶计数。"""
    data = (np.clip(img, 0.0, 1.0) * (bins - 1) + 0.5).astype(np.uint8)
    out = {}
    for i, key in enumerate(("r", "g", "b")):
        out[key] = np.bincount(data[..., i].ravel(), minlength=bins).astype(int).tolist()
    return out


def summarize(img: np.ndarray) -> dict:
    """给报告用的统计量：均值、标准差、信息熵。"""
    lum = img @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    hist, _ = np.histogram(lum, bins=256, range=(0.0, 1.0))
    p = hist.astype(np.float64) / max(1, hist.sum())
    p = p[p > 0]
    entropy = float(-(p * np.log2(p)).sum())
    return {
        "mean": float(lum.mean()),
        "std": float(lum.std()),
        "entropy": entropy,
    }
