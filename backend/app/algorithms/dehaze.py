"""去雾：暗通道先验（He 2009）+ 引导滤波细化透射率。

透射率图本身是低频的，在 1/2 或 1/4 分辨率上估计再上采样，
既省时间又不影响观感（与 Fast Guided Filter 思路一致）。
"""

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .filters import guided_filter

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

WINDOW = 15
T0 = 0.1
MAX_MAP_SIDE = 512


def _min1d(values: np.ndarray, radius: int, axis: int) -> np.ndarray:
    radius = max(1, int(radius))
    pad = [(0, 0)] * values.ndim
    pad[axis] = (radius, radius)
    padded = np.pad(values, pad, mode="edge")
    window = sliding_window_view(padded, 2 * radius + 1, axis=axis)
    return window.min(axis=-1)


def min_filter(values: np.ndarray, radius: int) -> np.ndarray:
    """可分离最小值滤波：滑动窗口视图 + reduce，比逐次 np.minimum 快数倍。"""
    return _min1d(_min1d(values, radius, axis=0), radius, axis=1)


def dark_channel(img: np.ndarray, radius: int = WINDOW) -> np.ndarray:
    """暗通道 = 各通道最小值，再做局部最小值滤波。"""
    return min_filter(np.min(img, axis=2), radius)


def atmospheric_light(img: np.ndarray, dark: np.ndarray) -> np.ndarray:
    """取暗通道最亮的 0.1% 像素，回到原图求平均颜色。"""
    flat = dark.ravel()
    count = max(1, int(flat.size * 0.001))
    idx = np.argpartition(flat, -count)[-count:]
    pixels = img.reshape(-1, 3)[idx]
    light = pixels.mean(axis=0)
    return np.clip(light, 0.05, 0.99).astype(np.float32)


def _upsample(field: np.ndarray, height: int, width: int) -> np.ndarray:
    ys = np.minimum((np.arange(height) * field.shape[0]) // height, field.shape[0] - 1)
    xs = np.minimum((np.arange(width) * field.shape[1]) // width, field.shape[1] - 1)
    return field[ys][:, xs]


def dehaze(img: np.ndarray, strength: float) -> np.ndarray:
    """strength ∈ [0,1] 映射到 ω ∈ [0, 0.95]。"""
    if strength <= 0:
        return img
    omega = 0.95 * float(np.clip(strength, 0.0, 1.0))

    height, width = img.shape[:2]
    stride = max(1, int(np.ceil(max(height, width) / MAX_MAP_SIDE)))
    small = img[::stride, ::stride]

    dark = dark_channel(small, WINDOW)
    light = atmospheric_light(small, dark)

    normalized = small / light
    transmission_small = 1.0 - omega * min_filter(np.min(normalized, axis=2), WINDOW)
    transmission_small = np.clip(transmission_small, 0.05, 1.0).astype(np.float32)

    # 引导滤波细化，去掉块噪声
    gray_small = (small @ LUMA).astype(np.float32)
    radius = max(4, 40 // stride)
    transmission_small = guided_filter(gray_small, transmission_small, radius=radius, eps=1e-3)
    transmission_small = np.clip(transmission_small, T0, 1.0)

    transmission = _upsample(transmission_small, height, width)[..., None]
    recovered = (img - light) / transmission + light
    return np.clip(recovered, 0.0, 1.0).astype(np.float32)
