"""色彩阶段（白平衡与预设滤镜）的测试。"""

import numpy as np

from app.pipeline.stages import color
from app.schemas import ColorOps, Ops


def make_ops(**kwargs) -> Ops:
    return Ops(color=ColorOps(**kwargs))


def test_noop():
    img = np.random.default_rng(0).random((16, 16, 3)).astype(np.float32)
    out = color.apply(img, make_ops())
    assert np.allclose(out, img, atol=1e-6)


def test_warm_temperature_raises_red_and_lowers_blue():
    img = np.full((8, 8, 3), 0.5, dtype=np.float32)
    out = color.apply(img, make_ops(temperature=100))
    assert out[..., 0].mean() > 0.5
    assert out[..., 2].mean() < 0.5


def test_cool_temperature_is_opposite():
    img = np.full((8, 8, 3), 0.5, dtype=np.float32)
    out = color.apply(img, make_ops(temperature=-100))
    assert out[..., 0].mean() < 0.5
    assert out[..., 2].mean() > 0.5


def test_tint_shifts_green_magenta():
    img = np.full((8, 8, 3), 0.5, dtype=np.float32)
    magenta = color.apply(img, make_ops(tint=100))
    green = color.apply(img, make_ops(tint=-100))
    assert magenta[..., 1].mean() < green[..., 1].mean()


def test_brightness_is_roughly_preserved():
    img = np.full((8, 8, 3), 0.5, dtype=np.float32)
    out = color.apply(img, make_ops(temperature=80))
    assert abs(out.mean() - 0.5) < 0.06


def test_mono_filter_removes_color():
    img = np.full((8, 8, 3), [0.8, 0.3, 0.2], dtype=np.float32)
    out = color.apply(img, make_ops(filterId="mono", filterStrength=100))
    assert np.allclose(out[..., 0], out[..., 1], atol=1e-5)
    assert np.allclose(out[..., 1], out[..., 2], atol=1e-5)


def test_fade_filter_lifts_black():
    img = np.full((8, 8, 3), 0.02, dtype=np.float32)
    out = color.apply(img, make_ops(filterId="fade", filterStrength=100))
    assert out.mean() > img.mean()


def test_preset_strength_scales():
    img = np.full((8, 8, 3), [0.8, 0.3, 0.2], dtype=np.float32)
    weak = color.apply(img, make_ops(filterId="mono", filterStrength=20))
    assert weak[..., 0].mean() - weak[..., 1].mean() > 0.05
    assert not np.allclose(weak[..., 0], weak[..., 2], atol=1e-3)


def test_active_flag():
    assert not color.active(make_ops())
    assert color.active(make_ops(temperature=10))
    assert color.active(make_ops(filterId="film", filterStrength=50))
    assert not color.active(make_ops(filterId="film", filterStrength=0))
