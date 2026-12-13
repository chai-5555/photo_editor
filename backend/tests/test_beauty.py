"""局部美颜的测试：重点验证"掩膜外一个像素都不变"。"""

import numpy as np

from app.algorithms import beauty


BOX = {"x": 0.3, "y": 0.2, "w": 0.4, "h": 0.45}


def make_image(size: int = 96) -> np.ndarray:
    rng = np.random.default_rng(0)
    img = rng.random((size, size, 3)).astype(np.float32) * 0.6 + 0.2
    return img


def test_mask_is_zero_outside_ellipse():
    mask, _ = beauty.ellipse_mask(96, 96, BOX)
    assert mask[0, 0] == 0.0
    assert mask[-1, -1] == 0.0
    center = mask[48, 48]
    assert center > 0.95


def test_mask_is_monotonic_from_center_to_edge():
    mask, _ = beauty.ellipse_mask(96, 96, BOX)
    row = mask[48, :]
    left = row[:48]
    assert np.all(np.diff(left) >= -1e-6), "从中心向外应单调衰减"


def test_outside_mask_pixels_are_bitwise_unchanged():
    img = make_image()
    out, mask = beauty.beautify(img, BOX, smooth=0.8, whiten=0.8, slim=0.8, return_mask=True)
    outside = mask <= 0.0
    assert outside.any()
    assert np.array_equal(out[outside], img[outside]), "掩膜外像素必须完全不变"


def test_smoothing_reduces_local_variance_inside_mask():
    rng = np.random.default_rng(3)
    img = 0.5 + rng.normal(0, 0.08, (96, 96, 3)).astype(np.float32)
    mask, _ = beauty.ellipse_mask(96, 96, BOX)
    out = beauty.smooth_face(img, mask, 0.9)
    inside = mask > 0.9
    assert out[inside].std() < img[inside].std()


def test_whitening_brightens_inside_mask():
    img = np.full((96, 96, 3), 0.35, dtype=np.float32)
    mask, _ = beauty.ellipse_mask(96, 96, BOX)
    out = beauty.whiten_face(img, mask, 0.8)
    inside = mask > 0.9
    assert out[inside].mean() > img[inside].mean()


def test_slim_warp_only_moves_inside_mask():
    img = make_image()
    mask, geometry = beauty.ellipse_mask(96, 96, BOX)
    out = beauty.slim_face(img, mask, geometry, 1.0)
    outside = mask <= 0.0
    assert np.array_equal(out[outside], img[outside])
    assert not np.array_equal(out, img)


def test_beautify_with_zero_strength_is_identity():
    img = make_image()
    out, _ = beauty.beautify(img, BOX, smooth=0.0, whiten=0.0, slim=0.0, return_mask=True)
    assert np.array_equal(out, img)
