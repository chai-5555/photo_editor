"""直方图均衡与 CLAHE 的测试。"""

import numpy as np

from app.algorithms import equalize


def test_hist_lut_on_uniform_image():
    flat = np.full((32, 32), 128, dtype=np.uint8)
    lut = equalize.hist_lut(flat)
    # 单一灰度级：所有输入映射到同一个输出，不应产生 NaN
    assert np.isfinite(lut).all()
    assert len(lut) == 256


def test_hist_lut_on_ramp_is_near_identity():
    ramp = np.tile(np.arange(256, dtype=np.uint8), (16, 1))
    lut = equalize.hist_lut(ramp)
    assert np.allclose(lut, np.arange(256), atol=3)


def test_equalize_increases_contrast_of_low_contrast_image():
    rng = np.random.default_rng(0)
    base = 0.45 + 0.1 * rng.random((64, 64)).astype(np.float32)
    v = base
    out = equalize.equalize_v(v, 1.0, False, 2.0)
    assert out.std() > v.std()
    assert out.min() >= 0.0 and out.max() <= 1.0


def test_equalize_with_zero_strength_is_noop():
    rng = np.random.default_rng(1)
    v = rng.random((32, 32)).astype(np.float32)
    out = equalize.equalize_v(v, 0.0, False, 2.0)
    assert np.allclose(out, v)


def test_strength_controls_effect():
    rng = np.random.default_rng(2)
    v = 0.4 + 0.2 * rng.random((64, 64)).astype(np.float32)
    weak = equalize.equalize_v(v, 0.3, False, 2.0)
    strong = equalize.equalize_v(v, 1.0, False, 2.0)
    assert np.abs(strong - v).mean() > np.abs(weak - v).mean()


def test_clahe_keeps_constant_image():
    flat = np.full((64, 64), 90, dtype=np.uint8)
    out = equalize.clahe_channel(flat, 2.0)
    assert np.allclose(out, out[0, 0])
    assert np.isfinite(out).all()


def test_clahe_tiles_are_interpolated_not_blocky():
    """块边界两侧的映射应连续：检查相邻列差分的最大值。"""
    ramp = np.tile(np.linspace(0, 255, 128, dtype=np.uint8), (128, 1))
    out = equalize.clahe_channel(ramp, 2.0)
    diffs = np.abs(np.diff(out, axis=1))
    assert diffs.max() < 40, "块边界出现跳变，说明没有做插值"


def test_clahe_output_range():
    rng = np.random.default_rng(3)
    img = (rng.random((96, 128)) * 255).astype(np.uint8)
    out = equalize.clahe_channel(img, 2.0)
    assert out.min() >= 0 and out.max() <= 255
