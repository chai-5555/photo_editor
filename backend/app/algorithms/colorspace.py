"""使用 NumPy 实现 RGB 与 HSL、HSV 的双向转换。"""

import numpy as np


def _hue_and_range(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """根据最大通道求色相，返回 H、最大值、最小值和通道差。无彩色的 H 用 0 占位。"""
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
    return h, maxc, minc, delta


def rgb_to_hsl(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """RGB [0,1] → 色相 H [0,360°)、饱和度 S [0,1]、明度 L [0,1]。"""
    hue, maxc, minc, delta = _hue_and_range(img)
    lightness = (maxc + minc) * 0.5
    # 分母为 1 - |2L - 1|。分段计算以减小接近纯黑、纯白时的舍入误差。
    max_chroma = np.where(lightness <= 0.5, maxc + minc, (1.0 - maxc) + (1.0 - minc))
    saturation = np.divide(delta, max_chroma, out=np.zeros_like(delta), where=max_chroma > 0)
    return (
        np.mod(hue, 360.0).astype(np.float32, copy=False),
        saturation.astype(np.float32, copy=False),
        lightness.astype(np.float32, copy=False),
    )


def hsl_to_rgb(h: np.ndarray, s: np.ndarray, lightness: np.ndarray) -> np.ndarray:
    """按色相所在的六个 60° 区间，确定最大、最小和线性插值通道。"""
    chroma = (1.0 - np.abs(2.0 * lightness - 1.0)) * s
    high = lightness + chroma * 0.5
    low = lightness - chroma * 0.5

    position = np.mod(h, 360.0) / 60.0
    t, whole = np.modf(position)
    # 接近 0 的负角度取模后可能舍入成 360°，第六区的终点也要回到红色。
    sector = whole.astype(np.int32) % 6
    rising = low + chroma * t
    falling = high - chroma * t

    # 从红→黄开始，依次经过绿、青、蓝、品红，最后回到红。
    cases = [sector == i for i in range(5)]
    r = np.select(cases, [high, falling, low, low, rising], default=high)
    g = np.select(cases, [rising, high, high, falling, low], default=low)
    b = np.select(cases, [low, low, rising, high, high], default=falling)
    rgb = np.stack([r, g, b], axis=-1)
    return np.clip(rgb, 0.0, 1.0, out=rgb).astype(np.float32, copy=False)


def rgb_to_hsv(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """float32 RGB [0,1] → (H 角度 [0,360), S [0,1], V [0,1])。"""
    h, maxc, _, delta = _hue_and_range(img)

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
