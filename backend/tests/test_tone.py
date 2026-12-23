"""点运算阶段的单元测试。"""

import numpy as np
import pytest

from app.pipeline.stages import tone
from app.schemas import BasicOps, Ops


def make_ops(**kwargs) -> Ops:
    return Ops(basic=BasicOps(**kwargs))


def gradient() -> np.ndarray:
    values = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    return np.repeat(values[None, :, None], 3, axis=2)


def test_zero_params_is_identity():
    img = gradient()
    out = tone.apply(img, make_ops())
    assert np.allclose(out, img, atol=1e-6)


def test_exposure_doubles_at_plus_100():
    img = np.full((4, 4, 3), 0.25, dtype=np.float32)
    out = tone.apply(img, make_ops(exposure=100))
    assert np.allclose(out, 0.5, atol=1e-6)


@pytest.mark.parametrize(
    "brightness,expected",
    [
        (-100, [0.0, 0.0, 0.5]),
        (-50, [0.0, 0.25, 0.75]),
        (50, [0.25, 0.75, 1.0]),
        (100, [0.5, 1.0, 1.0]),
    ],
)
def test_brightness_adds_offset_and_clips(brightness, expected):
    img = np.array([[[0.0, 0.5, 1.0]]], dtype=np.float32)
    out = tone.apply(img, make_ops(brightness=brightness))
    assert np.allclose(out[0, 0], expected, atol=1e-6)


def test_brightness_is_added_after_exposure_before_contrast():
    img = np.array([[[0.1, 0.2, 0.3]]], dtype=np.float32)
    out = tone.apply(img, make_ops(exposure=100, brightness=20, contrast=100))
    # ×2 → +0.1 → 以 0.5 为中心把差值放大 1.5 倍
    assert np.allclose(out[0, 0], [0.2, 0.5, 0.8], atol=1e-6)


def test_contrast_keeps_midpoint():
    img = np.full((4, 4, 3), 0.5, dtype=np.float32)
    out = tone.apply(img, make_ops(contrast=100))
    assert np.allclose(out, 0.5, atol=1e-6)


def test_contrast_spreads_extremes():
    img = np.array([[[0.25, 0.25, 0.25], [0.75, 0.75, 0.75]]], dtype=np.float32)
    out = tone.apply(img, make_ops(contrast=80))
    assert out[0, 0, 0] < 0.25
    assert out[0, 1, 0] > 0.75


@pytest.mark.parametrize("light", [-100, -50, 50, 100])
def test_light_gamma_preserves_black_and_white(light):
    img = gradient()
    ops = make_ops(light=light)
    assert tone.active(ops)
    out = tone.apply(img, ops)
    gamma = 2 ** (0.6 * light / 100)
    assert np.allclose(out, img ** (1 / gamma), atol=1e-6)
    assert np.array_equal(out[:, [0, -1]], img[:, [0, -1]])


def test_light_clips_after_linear_tone_adjustments():
    img = np.array([[[0.0, 0.25, 1.0]]], dtype=np.float32)
    ops = make_ops(exposure=100, brightness=-10, contrast=100, light=100)
    # 先乘 2、减 0.05，再调对比度，得到 [-0.325, 0.425, 2.675]。
    with np.errstate(invalid="raise"):
        out = tone.apply(img, ops)
    assert np.allclose(out[0, 0], [0.0, 0.425 ** (2 ** -0.6), 1.0], atol=1e-6)


def test_saturation_minus_100_makes_gray():
    img = np.array([[[0.9, 0.2, 0.1]]], dtype=np.float32)
    out = tone.apply(img, make_ops(saturation=-100))
    assert np.allclose(out[0, 0, 0], out[0, 0, 1], atol=1e-5)
    assert np.allclose(out[0, 0, 1], out[0, 0, 2], atol=1e-5)


def test_output_in_range():
    img = np.random.default_rng(0).random((32, 32, 3)).astype(np.float32)
    out = tone.apply(img, make_ops(exposure=80, brightness=70, contrast=60, saturation=90))
    assert out.min() >= 0.0 and out.max() <= 1.0
    assert out.dtype == np.float32


@pytest.mark.parametrize("highlights,shadows", [(60, 0), (0, 60), (-60, -60)])
def test_highlights_shadows_stay_in_range(highlights, shadows):
    img = gradient()
    out = tone.apply(img, make_ops(highlights=highlights, shadows=shadows))
    assert out.min() >= 0.0 and out.max() <= 1.0


def test_shadows_lift_only_dark_area():
    img = gradient()
    out = tone.apply(img, make_ops(shadows=80))
    assert out[0, 30, 0] > img[0, 30, 0]
    assert abs(float(out[0, 240, 0]) - float(img[0, 240, 0])) < 0.02
