"""水印与文字合成的测试。"""

import numpy as np

from app.algorithms import overlay
from app.schemas import AdvancedOps, Ops, TextOps, WatermarkOps


def make_image(size: int = 512, value: float = 0.45) -> np.ndarray:
    return np.full((size, size, 3), value, dtype=np.float32)


def test_disabled_returns_same_image():
    img = make_image()
    assert np.array_equal(overlay.apply_overlay(img, Ops()), img)


def test_watermark_changes_only_its_corner():
    img = make_image()
    ops = Ops(advanced=AdvancedOps(watermark=WatermarkOps(enabled=True, text="PhotoLab", opacity=60, position="br")))
    out = overlay.apply_overlay(img, ops)
    assert not np.array_equal(out, img)
    # 左上角不应受影响
    assert np.array_equal(out[:40, :40], img[:40, :40])
    # 右下角应有变化
    assert not np.array_equal(out[-60:, -100:], img[-60:, -100:])


def test_watermark_position_is_respected():
    img = make_image()
    top_left = overlay.apply_overlay(
        img,
        Ops(advanced=AdvancedOps(watermark=WatermarkOps(enabled=True, text="X", opacity=80, position="tl"))),
    )
    bottom_right = overlay.apply_overlay(
        img,
        Ops(advanced=AdvancedOps(watermark=WatermarkOps(enabled=True, text="X", opacity=80, position="br"))),
    )
    assert not np.array_equal(top_left[:60, :60], img[:60, :60])
    assert np.array_equal(top_left[-60:, -60:], img[-60:, -60:])
    assert not np.array_equal(bottom_right[-60:, -60:], img[-60:, -60:])


def test_watermark_is_weaker_on_bright_background():
    dark = make_image(value=0.1)
    bright = make_image(value=0.95)
    ops = Ops(advanced=AdvancedOps(watermark=WatermarkOps(enabled=True, text="DSP", opacity=60, position="br")))

    dark_out = overlay.apply_overlay(dark, ops)
    bright_out = overlay.apply_overlay(bright, ops)
    dark_delta = float(np.abs(dark_out - dark).mean())
    bright_delta = float(np.abs(bright_out - bright).mean())
    assert dark_delta > bright_delta, "亮背景上的水印应更淡"


def test_text_is_drawn_with_its_color():
    img = make_image(value=0.2)
    ops = Ops(text=TextOps(enabled=True, content="AB", size=60, color="#ff0000", opacity=100, position="tl"))
    out = overlay.apply_overlay(img, ops)

    region = out[:160, :220]
    reference = img[:160, :220]
    painted = np.abs(region - reference).mean(axis=2) > 0.02
    assert painted.sum() > 50, "文字应被画到画面上"
    changed = region[painted]
    assert float((changed[:, 0] - changed[:, 2]).mean()) > 0.1, "文字颜色应偏红"


def test_text_opacity_and_size_scale_with_image_edge():
    """字号按长边缩放：大图上同样的 size 应该占相近的相对比例。"""
    small = make_image(size=160)
    large = np.tile(small, (2, 2, 1))
    ops = Ops(text=TextOps(enabled=True, content="DSP", size=40, color="#ffffff", opacity=100, position="mc"))

    small_out = overlay.apply_overlay(small, ops)
    large_out = overlay.apply_overlay(large, ops)
    small_ratio = float((np.abs(small_out - small).mean(axis=2) > 0.01).mean())
    large_ratio = float((np.abs(large_out - large).mean(axis=2) > 0.01).mean())
    assert abs(small_ratio - large_ratio) < 0.05
