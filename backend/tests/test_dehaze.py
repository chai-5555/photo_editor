"""去雾算法的测试。"""

import numpy as np

from app.algorithms import dehaze


def test_min_filter_takes_local_minimum():
    values = np.array([[0.5, 0.9, 0.5], [0.9, 0.95, 0.9], [0.5, 0.9, 0.5]], dtype=np.float32)
    out = dehaze.min_filter(values, 1)
    assert abs(float(out[1, 1]) - 0.5) < 1e-6


def test_dark_channel_of_constant_image():
    img = np.full((16, 16, 3), [0.8, 0.6, 0.4], dtype=np.float32)
    dark = dehaze.dark_channel(img, 3)
    assert np.allclose(dark, 0.4, atol=1e-6)


def test_zero_strength_is_noop():
    img = np.random.default_rng(0).random((32, 32, 3)).astype(np.float32)
    out = dehaze.dehaze(img, 0.0)
    assert np.array_equal(out, img)


def test_dehaze_recovers_contrast_from_haze():
    rng = np.random.default_rng(1)
    scene = 0.15 + 0.5 * rng.random((64, 64, 3)).astype(np.float32)
    hazy = np.clip(scene * 0.35 + 0.62, 0, 1)

    out = dehaze.dehaze(hazy, 0.9)
    assert out.std() > hazy.std() * 1.3, "去雾后对比度应明显提升"
    assert 0.0 <= out.min() and out.max() <= 1.0


def test_dehaze_preserves_shape_and_dtype():
    img = np.random.default_rng(2).random((48, 64, 3)).astype(np.float32)
    out = dehaze.dehaze(img, 0.5)
    assert out.shape == img.shape
    assert out.dtype == np.float32


def test_atmospheric_light_is_plausible():
    img = np.full((16, 16, 3), 0.7, dtype=np.float32)
    dark = dehaze.dark_channel(img, 3)
    light = dehaze.atmospheric_light(img, dark)
    assert light.shape == (3,)
    assert np.all(light > 0.05) and np.all(light <= 0.99)
