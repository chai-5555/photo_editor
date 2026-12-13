"""空域滤波：可分离高斯、盒式滤波、USM 锐化、导向滤波。

全部用 numpy 实现，不依赖 OpenCV 的滤波函数，便于在报告中逐行解释。
"""

import numpy as np


def gaussian_kernel(sigma: float) -> np.ndarray:
    radius = max(1, int(round(sigma * 3.0)))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    kernel = np.exp(-(x**2) / (2.0 * sigma * sigma))
    return kernel / kernel.sum()


def _convolve_axis(img: np.ndarray, kernel: np.ndarray, axis: int) -> np.ndarray:
    """沿单一轴做线性卷积（边界 reflect），利用切片累加避免 Python 逐像素循环。"""
    radius = len(kernel) // 2
    pad = [(0, 0)] * img.ndim
    pad[axis] = (radius, radius)
    padded = np.pad(img, pad, mode="reflect")
    out = np.zeros_like(img)
    for i, weight in enumerate(kernel):
        sl = [slice(None)] * img.ndim
        sl[axis] = slice(i, i + img.shape[axis])
        out += np.float32(weight) * padded[tuple(sl)]
    return out


def gaussian_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    """可分离高斯模糊：先横后竖，复杂度 O(N·r)。"""
    if sigma <= 0:
        return img
    kernel = gaussian_kernel(sigma)
    out = _convolve_axis(img, kernel, axis=1)
    return _convolve_axis(out, kernel, axis=0)


def _box2d(img2d: np.ndarray, radius: int) -> np.ndarray:
    """单通道盒式滤波。2D 数组的 cumsum 是连续的，比 3D 跨步快约 3 倍。"""
    height, width = img2d.shape
    k = 2 * radius + 1
    padded = np.pad(img2d, radius, mode="reflect")
    integral = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    integral = np.pad(integral, ((1, 0), (1, 0)), mode="constant")

    total = (
        integral[k : k + height, k : k + width]
        - integral[0:height, k : k + width]
        - integral[k : k + height, 0:width]
        + integral[0:height, 0:width]
    )
    return (total / (k * k)).astype(np.float32)


def box_filter(img: np.ndarray, radius: int) -> np.ndarray:
    """盒式滤波，用积分图实现 O(N)，与半径无关。支持 2D（单通道）与 3D（多通道）。"""
    if radius <= 0:
        return img
    if img.ndim == 2:
        return _box2d(np.ascontiguousarray(img), radius)

    out = np.empty_like(img)
    for c in range(img.shape[2]):
        out[..., c] = _box2d(np.ascontiguousarray(img[..., c]), radius)
    return out


def unsharp_mask(img: np.ndarray, sigma: float, amount: float, threshold: float = 0.0) -> np.ndarray:
    """USM：原图 + 强度 × 高频分量。"""
    if amount <= 0:
        return img
    low = gaussian_blur(img, sigma)
    high = img - low
    if threshold > 0:
        mask = np.abs(high) > threshold
        high = high * mask
    return np.clip(img + np.float32(amount) * high, 0.0, 1.0).astype(np.float32)


def guided_filter(guide: np.ndarray, src: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """导向滤波（He 2010）：O(N)，用盒式滤波求局部均值与方差。"""
    mean_i = box_filter(guide, radius)
    mean_p = box_filter(src, radius)
    corr_i = box_filter(guide * guide, radius)
    corr_ip = box_filter(guide * src, radius)

    var_i = corr_i - mean_i * mean_i
    cov_ip = corr_ip - mean_i * mean_p

    a = cov_ip / (var_i + np.float32(eps))
    b = mean_p - a * mean_i

    mean_a = box_filter(a, radius)
    mean_b = box_filter(b, radius)
    return (mean_a * guide + mean_b).astype(np.float32)


def _guided_coeffs(img: np.ndarray, radius: int, eps: float) -> tuple[np.ndarray, np.ndarray]:
    """自导向滤波的线性系数 (mean_a, mean_b)：q = mean_a·I + mean_b。"""
    mean = box_filter(img, radius)
    corr = box_filter(img * img, radius)
    var = corr - mean * mean
    a = var / (var + np.float32(eps))
    b = mean - a * mean
    return box_filter(a, radius), box_filter(b, radius)


def _nearest_upsample(arr: np.ndarray, factor: int, height: int, width: int) -> np.ndarray:
    ys = np.minimum(np.arange(height) // factor, arr.shape[0] - 1)
    xs = np.minimum(np.arange(width) // factor, arr.shape[1] - 1)
    return arr[ys][:, xs]


def guided_filter_self(img: np.ndarray, radius: int, eps: float, subsample: int = 4) -> np.ndarray:
    """导向图取自身的特例（cov == var）。

    大图走 Fast Guided Filter：系数在 1/4 分辨率上估计再最近邻上采样，
    系数本身是平滑的，精度损失很小，耗时下降约一个数量级。
    """
    height, width = img.shape[:2]
    if subsample > 1 and min(height, width) >= 256:
        small = np.ascontiguousarray(img[::subsample, ::subsample])
        mean_a, mean_b = _guided_coeffs(small, max(1, radius // subsample), eps)
        mean_a = _nearest_upsample(mean_a, subsample, height, width)
        mean_b = _nearest_upsample(mean_b, subsample, height, width)
    else:
        mean_a, mean_b = _guided_coeffs(img, radius, eps)
    return (mean_a * img + mean_b).astype(np.float32)


def denoise(img: np.ndarray, strength: float) -> np.ndarray:
    """保边平滑：自导向滤波后按强度混合，保留边缘。"""
    if strength <= 0:
        return img
    s = float(np.clip(strength, 0.0, 1.0))
    radius = 2 + int(round(3 * s))
    eps = 0.004 + 0.05 * s
    smoothed = guided_filter_self(img, radius, eps)
    return np.clip(img + (smoothed - img) * np.float32(s), 0.0, 1.0).astype(np.float32)


def clarity(img: np.ndarray, amount: float, radius: int = 24) -> np.ndarray:
    """局部对比度：减去大半径低频，按比例加回。"""
    if abs(amount) < 1e-4:
        return img
    low = box_filter(img, radius)
    return np.clip(img + np.float32(amount) * (img - low), 0.0, 1.0).astype(np.float32)
