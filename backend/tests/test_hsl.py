"""HSL 分区调整的测试。"""

import numpy as np

from app.algorithms import colorspace
from app.pipeline.stages import hsl


def test_hsv_roundtrip_is_identity():
    """颜色空间转换必须可逆，否则 HSL 阶段会整体偏色。"""
    rng = np.random.default_rng(0)
    img = rng.random((32, 32, 3)).astype(np.float32)
    h, s, v = colorspace.rgb_to_hsv(img)
    back = colorspace.hsv_to_rgb(h, s, v)
    assert np.abs(back - img).max() < 1e-5


def test_weight_is_one_at_center_and_zero_at_edge():
    hues = np.array([[0.0, 30.0, 200.0]], dtype=np.float32)
    w = hsl.hue_weight(hues, 0.0)
    assert abs(float(w[0, 0]) - 1.0) < 1e-5
    # 距中心 30°，半宽 45° → cos(90° × 30/45) = cos(60°) = 0.5
    assert abs(float(w[0, 1]) - 0.5) < 1e-5
    assert float(w[0, 2]) == 0.0


def test_noop_returns_same_image():
    img = np.random.default_rng(0).random((16, 16, 3)).astype(np.float32)
    from app.schemas import HslOps, Ops

    out = hsl.apply(img, Ops(hsl=HslOps()))
    assert np.allclose(out, img, atol=1e-5)


def test_red_hue_shift_turns_red_green():
    from app.schemas import HslOps, Ops

    img = np.zeros((4, 4, 3), dtype=np.float32)
    img[..., 0] = 1.0  # 纯红
    ops = Ops(hsl=HslOps(hue={"red": 120}))
    out = hsl.apply(img, ops)
    h, s, v = colorspace.rgb_to_hsv(out)
    assert abs(float(h.mean()) - 120.0) < 2.0
    assert s.mean() > 0.95


def test_achromatic_pixels_are_untouched():
    from app.schemas import HslOps, Ops

    gray = np.full((4, 4, 3), 0.5, dtype=np.float32)
    out = hsl.apply(gray, Ops(hsl=HslOps(hue={"red": 120}, saturation={"red": 80})))
    assert np.allclose(out, gray, atol=1e-5)


def test_saturation_range_only_affects_that_hue():
    from app.schemas import HslOps, Ops

    img = np.zeros((2, 2, 3), dtype=np.float32)
    img[0, 0] = [1.0, 0.0, 0.0]  # 红
    img[0, 1] = [0.0, 0.0, 1.0]  # 蓝
    out = hsl.apply(img, Ops(hsl=HslOps(saturation={"red": -100})))
    # 红被完全去饱和 → 变成灰色；蓝不受影响
    assert np.allclose(out[0, 0], out[0, 0, 0], atol=1e-5)
    assert np.allclose(out[0, 1], [0.0, 0.0, 1.0], atol=1e-5)


def test_smooth_transition_between_ranges():
    from app.schemas import HslOps, Ops

    hues = np.linspace(0.0, 40.0, 41).astype(np.float32)
    img = np.zeros((1, 41, 3), dtype=np.float32)
    img[0, :, 0] = 1.0
    for i, h in enumerate(hues):
        img[0, i] = colorspace.hsv_to_rgb(np.array([h]), np.array([1.0]), np.array([1.0]))[0]

    out = hsl.apply(img, Ops(hsl=HslOps(saturation={"red": -100})))
    values = out[0, :, 0]
    steps = np.abs(np.diff(values))
    assert steps.max() < 0.35, "相邻色相应平滑过渡，不应出现硬边"
