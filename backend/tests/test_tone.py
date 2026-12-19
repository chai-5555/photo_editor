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


def test_brightness_gain():
    img = np.full((4, 4, 3), 0.2, dtype=np.float32)
    out = tone.apply(img, make_ops(brightness=100))
    assert np.allclose(out, 0.32, atol=1e-6)  # 0.2 * 1.6


def test_contrast_keeps_midpoint():
    img = np.full((4, 4, 3), 0.5, dtype=np.float32)
    out = tone.apply(img, make_ops(contrast=100))
    assert np.allclose(out, 0.5, atol=1e-6)


def test_contrast_spreads_extremes():
    img = np.array([[[0.25, 0.25, 0.25], [0.75, 0.75, 0.75]]], dtype=np.float32)
    out = tone.apply(img, make_ops(contrast=80))
    assert out[0, 0, 0] < 0.25
    assert out[0, 1, 0] > 0.75


def test_saturation_minus_100_makes_gray():
    img = np.array([[[0.9, 0.2, 0.1]]], dtype=np.float32)
    out = tone.apply(img, make_ops(saturation=-100))
    assert np.allclose(out[0, 0, 0], out[0, 0, 1], atol=1e-5)
    assert np.allclose(out[0, 0, 1], out[0, 0, 2], atol=1e-5)


def test_output_in_range():
    img = np.random.default_rng(0).random((32, 32, 3)).astype(np.float32)
    out = tone.apply(img, make_ops(exposure=80, brightness=70, contrast=60, saturation=90, light=50))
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


def test_light_positive_brightens_midtones_and_preserves_endpoints():
    img = np.array([[[0.0] * 3, [0.25] * 3, [0.5] * 3, [1.0] * 3]], dtype=np.float32)
    gamma = 2 ** (100 / 100 * 0.7)
    out = tone.apply(img, make_ops(light=100))
    assert np.allclose(out[0, 0], 0.0, atol=1e-6)
    assert np.allclose(out[0, 3], 1.0, atol=1e-6)
    assert np.allclose(out[0, 1], 0.25 ** (1 / gamma), atol=1e-5)
    assert np.allclose(out[0, 2], 0.5 ** (1 / gamma), atol=1e-5)
    assert np.allclose(tone.apply(img, make_ops(light=0)), img, atol=1e-6)


def test_light_negative_darkens_midtones():
    img = np.full((4, 4, 3), 0.5, dtype=np.float32)
    gamma = 2 ** (-100 / 100 * 0.7)
    out = tone.apply(img, make_ops(light=-100))
    assert np.allclose(out, 0.5 ** (1 / gamma), atol=1e-5)
    assert float(out.mean()) < 0.5


def test_light_clamps_to_range():
    img = gradient()
    assert np.allclose(tone.apply(img, make_ops(light=1000)), tone.apply(img, make_ops(light=100)))
    assert np.allclose(tone.apply(img, make_ops(light=-1000)), tone.apply(img, make_ops(light=-100)))


def test_light_activates_tone_stage():
    assert tone.active(make_ops(light=1))
    assert not tone.active(make_ops())
