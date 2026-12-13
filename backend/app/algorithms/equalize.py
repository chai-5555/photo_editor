"""直方图均衡化：全局 HE 与自实现的 CLAHE（分块 + 裁剪 + 双线性插值）。

两条路径都在 HSV 的 V 通道上进行，避免直接对 RGB 三通道分别均衡造成偏色。
"""

import numpy as np

TILES = 8


def hist_lut(values_u8: np.ndarray, clip_limit: float = 0.0) -> np.ndarray:
    """由 uint8 通道统计累积分布并生成 256 级映射表。"""
    hist = np.bincount(values_u8.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    if total <= 0:
        return np.arange(256, dtype=np.float32)

    if clip_limit and clip_limit > 0:
        limit = max(1.0, clip_limit * total / 256.0)
        excess = np.maximum(hist - limit, 0.0).sum()
        hist = np.minimum(hist, limit) + excess / 256.0

    cdf = np.cumsum(hist)
    cdf_min = cdf[0]
    span = total - cdf_min
    if span <= 0:
        return np.arange(256, dtype=np.float32)
    return np.clip((cdf - cdf_min) / span * 255.0, 0.0, 255.0).astype(np.float32)


def clahe_channel(values_u8: np.ndarray, clip_limit: float = 2.0, tiles: int = TILES) -> np.ndarray:
    """限制对比度自适应直方图均衡：分块求 LUT，再按块中心双线性插值。"""
    height, width = values_u8.shape
    tile_h = int(np.ceil(height / tiles))
    tile_w = int(np.ceil(width / tiles))

    luts = np.zeros((tiles, tiles, 256), dtype=np.float32)
    for ty in range(tiles):
        y0, y1 = ty * tile_h, min(height, (ty + 1) * tile_h)
        if y0 >= y1:
            continue
        for tx in range(tiles):
            x0, x1 = tx * tile_w, min(width, (tx + 1) * tile_w)
            if x0 >= x1:
                continue
            block = values_u8[y0:y1, x0:x1]
            hist = np.bincount(block.ravel(), minlength=256).astype(np.float64)
            limit = max(1.0, clip_limit * block.size / 256.0)
            excess = np.maximum(hist - limit, 0.0).sum()
            hist = np.minimum(hist, limit) + excess / 256.0
            cdf = np.cumsum(hist)
            span = block.size - cdf[0]
            luts[ty, tx] = (
                np.clip((cdf - cdf[0]) / span * 255.0, 0.0, 255.0) if span > 0 else np.arange(256)
            )
    # 空块（理论上不会发生）用恒等表兜底
    zero = np.all(luts == 0, axis=-1)
    luts[zero] = np.arange(256, dtype=np.float32)

    # 每个像素取最近四个块中心做双线性插值
    ys = np.clip((np.arange(height) + 0.5) / tile_h - 0.5, 0, tiles - 1)
    xs = np.clip((np.arange(width) + 0.5) / tile_w - 0.5, 0, tiles - 1)
    y0 = np.floor(ys).astype(np.intp)
    x0 = np.floor(xs).astype(np.intp)
    y1 = np.minimum(y0 + 1, tiles - 1)
    x1 = np.minimum(x0 + 1, tiles - 1)
    wy = (ys - y0).astype(np.float32)[:, None]
    wx = (xs - x0).astype(np.float32)[None, :]

    v = values_u8
    out = (
        (1 - wy) * (1 - wx) * luts[y0[:, None], x0[None, :], v]
        + (1 - wy) * wx * luts[y0[:, None], x1[None, :], v]
        + wy * (1 - wx) * luts[y1[:, None], x0[None, :], v]
        + wy * wx * luts[y1[:, None], x1[None, :], v]
    )
    return out.astype(np.float32)


def equalize_v(v: np.ndarray, strength: float, use_clahe: bool, clip_limit: float) -> np.ndarray:
    """对 V 通道做均衡，并按 strength 与原图混合。"""
    if strength <= 0:
        return v
    v_u8 = (np.clip(v, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    if use_clahe:
        mapped = clahe_channel(v_u8, clip_limit) / 255.0
    else:
        mapped = hist_lut(v_u8)[v_u8] / 255.0
    return (v + (mapped - v) * np.float32(strength)).astype(np.float32)
