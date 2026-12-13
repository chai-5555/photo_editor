"""颜色空间转换：RGB ⇄ HSV（纯 numpy 实现，不依赖 OpenCV）。"""

import numpy as np


def rgb_to_hsv(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """float32 RGB [0,1] → (H 角度 [0,360), S [0,1], V [0,1])。

    分支全部用 np.where 计算而不是布尔索引，避免 fancy indexing 的开销。
    """
    r = img[..., 0]
    g = img[..., 1]
    b = img[..., 2]

    maxc = np.maximum(np.maximum(r, g), b)
    minc = np.minimum(np.minimum(r, g), b)
    delta = maxc - minc
    active = delta > 1e-8
    safe = np.where(active, delta, np.float32(1.0))

    is_r = maxc == r
    is_g = (~is_r) & (maxc == g)

    h = np.where(
        is_r,
        ((g - b) / safe) % 6.0,
        np.where(is_g, (b - r) / safe + 2.0, (r - g) / safe + 4.0),
    )
    h = np.where(active, h * 60.0, np.float32(0.0))

    s = np.where(maxc > 1e-8, delta / np.where(maxc > 1e-8, maxc, np.float32(1.0)), np.float32(0.0))
    return h.astype(np.float32), s.astype(np.float32), maxc.astype(np.float32)


def hsv_to_rgb(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """(H 角度, S, V) → float32 RGB [0,1]。"""
    hh = np.mod(h, 360.0) / 60.0
    i = np.floor(hh).astype(np.int32) % 6
    f = hh - np.floor(hh)

    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))

    r = np.select([i == 0, i == 1, i == 2, i == 3, i == 4], [v, q, p, p, t], default=v)
    g = np.select([i == 0, i == 1, i == 2, i == 3, i == 4], [t, v, v, q, p], default=p)
    b = np.select([i == 0, i == 1, i == 2, i == 3, i == 4], [p, p, t, v, v], default=q)

    return np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0).astype(np.float32)
