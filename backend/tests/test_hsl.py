"""HSL 分区调整的测试。"""

import colorsys

import numpy as np
import pytest

from app.algorithms import colorspace
from app.pipeline.stages import hsl
from app.schemas import HslOps, Ops


def test_hsv_roundtrip_is_identity():
    """保留直方图均衡化使用的 HSV 转换测试。"""
    rng = np.random.default_rng(0)
    img = rng.random((32, 32, 3)).astype(np.float32)
    h, s, v = colorspace.rgb_to_hsv(img)
    back = colorspace.hsv_to_rgb(h, s, v)
    assert np.abs(back - img).max() < 1e-5


def test_hsl_matches_reference_and_roundtrips():
    img = np.random.default_rng(14).random((32, 32, 3), dtype=np.float32)
    img[0, :4] = [[0, 0, 0], [1, 1, 1], [0.5, 0.5, 0.5], [0.8, 0.6, 0.4]]
    with np.errstate(divide="raise", invalid="raise"):
        hue, sat, light = colorspace.rgb_to_hsl(img)
        back = colorspace.hsl_to_rgb(hue, sat, light)

    # 标准库返回 H、L、S，且 H 的单位是圈。
    ref = np.array([colorsys.rgb_to_hls(*map(float, px)) for px in img.reshape(-1, 3)])
    actual = np.stack([hue / 360.0, light, sat], axis=-1)
    np.testing.assert_allclose(actual.reshape(-1, 3), ref, atol=1e-6)
    assert back.dtype == np.float32
    np.testing.assert_allclose(back, img, atol=1e-6)


def test_six_hue_sectors_and_wrap():
    hues = np.array([[-60, -1e-6, 0, 60, 120, 180, 240, 300, 360, 420]], dtype=np.float32)
    rgb = colorspace.hsl_to_rgb(hues, np.ones_like(hues), np.full_like(hues, 0.5))
    np.testing.assert_allclose(rgb[0], [
        [1, 0, 1], [1, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 1, 1],
        [0, 0, 1], [1, 0, 1], [1, 0, 0], [1, 1, 0],
    ], atol=1e-6)


def test_weight_is_one_at_center_and_zero_at_edge():
    hues = np.array([[0.0, 30.0, 200.0, 330.0, 45.0, 315.0]], dtype=np.float32)
    w = hsl.hue_weight(hues, 0.0)
    assert abs(float(w[0, 0]) - 1.0) < 1e-5
    # 距中心 30°，半宽 45° → cos(90° × 30/45) = cos(60°) = 0.5
    assert abs(float(w[0, 1]) - 0.5) < 1e-5
    np.testing.assert_allclose(w[0, 2:], [0.0, 0.5, 0.0, 0.0], atol=1e-6)


def test_noop_returns_same_image():
    img = np.random.default_rng(0).random((16, 16, 3)).astype(np.float32)
    out = hsl.apply(img, Ops(hsl=HslOps()))
    np.testing.assert_array_equal(out, img)


def test_red_hue_shift_turns_red_green():
    img = np.zeros((4, 4, 3), dtype=np.float32)
    img[..., 0] = 1.0  # 纯红
    ops = Ops(hsl=HslOps(hue={"red": 120}))
    out = hsl.apply(img, ops)
    np.testing.assert_allclose(out[0, 0], [0, 1, 0], atol=1e-6)


@pytest.mark.parametrize("amount", [-100, 100])
def test_achromatic_pixels_are_untouched(amount):
    gray = np.repeat(np.linspace(0, 1, 256, dtype=np.float32)[None, :, None], 3, axis=-1)
    ops = Ops(hsl=HslOps(hue={"red": 120}, saturation={"red": 80}, luminance={"red": amount}))
    np.testing.assert_array_equal(hsl.apply(gray, ops), gray)


def test_saturation_range_only_affects_that_hue():
    img = np.zeros((2, 2, 3), dtype=np.float32)
    img[0, 0] = [1.0, 0.0, 0.0]  # 红
    img[0, 1] = [0.0, 0.0, 1.0]  # 蓝
    out = hsl.apply(img, Ops(hsl=HslOps(saturation={"red": -100})))
    # 红被完全去饱和 → 变成灰色；蓝不受影响
    np.testing.assert_allclose(out[0, 0], [0.5, 0.5, 0.5], atol=1e-6)
    assert np.allclose(out[0, 1], [0.0, 0.0, 1.0], atol=1e-5)


@pytest.mark.parametrize("amount, expected", [
    (-100, [0, 0, 0]), (-50, [0.5, 0, 0]),
    (50, [1, 0.5, 0.5]), (100, [1, 1, 1]),
])
def test_red_lightness_toward_black_and_white(amount, expected):
    img = np.array([[[1, 0, 0], [0, 0, 1]]], dtype=np.float32)
    out = hsl.apply(img, Ops(hsl=HslOps(luminance={"red": amount})))
    np.testing.assert_allclose(out[0, 0], expected, atol=1e-6)
    np.testing.assert_array_equal(out[0, 1], img[0, 1])


def test_orange_weight_and_three_sliders():
    # 黄色距离橙色中心 30°，权重为 0.5。HSL 从 (60°, 0.5, 0.6) 变为 (90°, 0.625, 0.7)。
    img = np.array([[[0.8, 0.8, 0.4]]], dtype=np.float32)
    ops = Ops(hsl=HslOps(hue={"orange": 60}, saturation={"orange": 50}, luminance={"orange": 50}))
    np.testing.assert_allclose(hsl.apply(img, ops)[0, 0], [0.7, 0.8875, 0.5125], atol=1e-6)


def test_overlapping_ranges_use_original_hue_and_limit_adjustments():
    img = np.array([[[0.8, 0.6, 0.4]]], dtype=np.float32)
    ops = Ops(hsl=HslOps(hue={"red": 20, "orange": 30, "yellow": -10}))
    # 色相偏移量为 0.5 × 20 + 30 - 0.5 × 10 = 35°。
    expected = colorsys.hls_to_rgb(65 / 360, 0.6, 0.5)
    np.testing.assert_allclose(hsl.apply(img, ops)[0, 0], expected, atol=1e-6)
    for sign in (-1, 1):
        shifts = {key: sign * 100 for key in ("red", "orange", "yellow")}
        out = hsl.apply(img, Ops(hsl=HslOps(saturation=shifts)))
        target = [0.6, 0.6, 0.6] if sign < 0 else [1, 0.6, 0.2]
        np.testing.assert_allclose(out[0, 0], target, atol=1e-6)
        out = hsl.apply(img, Ops(hsl=HslOps(luminance=shifts)))
        np.testing.assert_allclose(out, 0 if sign < 0 else 1, atol=1e-6)


def test_smooth_transition_between_ranges():
    hues = np.linspace(0.0, 40.0, 41, dtype=np.float32)[None, :]
    img = colorspace.hsl_to_rgb(hues, np.ones_like(hues), np.full_like(hues, 0.5))
    out = hsl.apply(img, Ops(hsl=HslOps(saturation={"red": -100})))
    values = out[0, :, 0]
    steps = np.abs(np.diff(values))
    assert steps.max() < 0.35, "相邻色相应平滑过渡，不应出现硬边"
