"""局部美颜的测试：重点验证"掩膜外一个像素都不变"。"""

import numpy as np
import pytest

from app.algorithms import beauty
from app.pipeline import engine
from app.pipeline.stages import geometry, portrait
from app.schemas import Ops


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


def test_contour_follows_the_outline_and_feathers_inwards():
    img = make_image(100)
    # 下沿有一个凹口，落在旧椭圆内部。左上角则超出旧椭圆。
    box = dict(x=0.1, y=0.1, w=0.8, h=0.8, outline=[
        (0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.6, 0.9),
        (0.6, 0.6), (0.4, 0.6), (0.4, 0.9), (0.1, 0.9),
    ])
    out, mask = beauty.beautify_faces(img, [box], 0.8, 0.8, 0.8, return_mask=True)
    assert 0 < mask[16, 16] < 1
    assert mask[40, 40] == 1
    assert np.all(np.diff(mask[40, :40]) >= 0)
    assert not mask[60:, 40:60].any()
    assert not mask[:, :10].any()
    np.testing.assert_array_equal(out[mask == 0], img[mask == 0])
    assert np.any(out[16, 16] != img[16, 16])


def test_partial_crop_leaves_the_visible_contour_in_place():
    img = make_image(100)
    face = dict(x=0.1, y=0.1, w=0.6, h=0.8, outline=[
        (0.1, 0.1), (0.7, 0.1), (0.7, 0.9), (0.1, 0.9),
    ])
    params = dict(faces=[face], whiten=80)
    original, _, _ = engine.run(img, Ops(portrait=params), "full")
    ops = Ops(portrait=params, crop=dict(rect=[0.3, 0, 0.7, 1]))
    cropped, _, _ = engine.run(img, ops, "cropped")
    np.testing.assert_allclose(cropped, original[:, 30:], atol=1e-6)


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


def test_multiple_faces_change_without_painting_outside_or_repeating():
    img = make_image(200)
    boxes = [dict(BOX, x=0.04), dict(BOX, x=0.56)]
    out, mask = beauty.beautify_faces(img, boxes, 0.8, 0.6, 0.7, return_mask=True)
    assert np.array_equal(img[mask == 0], out[mask == 0])
    for box in boxes:
        x = round(box["x"] * 200)
        assert np.any(img[50:110, x:x+80] != out[50:110, x:x+80])
    assert not mask[:, 88:112].any()
    repeated = beauty.beautify_faces(img, boxes + boxes, 0.8, 0.6, 0.7)
    np.testing.assert_array_equal(repeated, out)


@pytest.mark.parametrize("rotate", [0, 90, 180, 270])
@pytest.mark.parametrize("flip_h,flip_v", [(False, False), (True, False), (False, True)])
@pytest.mark.parametrize("use_outline", [False, True])
def test_mask_and_cheeks_follow_orientation(rotate, flip_h, flip_v, use_outline):
    img = make_image(200)[:140]
    box = dict(BOX, x=0.1, y=0.12)
    if use_outline:
        box = dict(x=0.1, y=0.15, w=0.66, h=0.64, outline=[
            (0.1, 0.22), (0.61, 0.15), (0.76, 0.56), (0.6, 0.79), (0.36, 0.65), (0.14, 0.57),
        ])
    crop = dict(rotate=rotate, flipH=flip_h, flipV=flip_v)
    params = dict(faces=[box], whiten=40, slim=100, smooth=60 if use_outline else 0)
    baseline, _, _ = engine.run(img, Ops(portrait=params), "original")
    ops = Ops(crop=crop, portrait=params)
    result, _, _ = engine.run(img, ops, "transformed")
    np.testing.assert_allclose(result, geometry.apply(baseline, ops), atol=3e-5)


def test_crop_remaps_visible_faces_and_excludes_centres_outside_frame():
    img = make_image(200)
    face = dict(x=0.25, y=0.1, w=0.2, h=0.2)
    params = dict(faces=[face, dict(face, x=0.75)], smooth=50, whiten=50)
    ops = Ops(portrait=params, crop=dict(rect=[0.1, 0, 0.5, 0.5]))
    boxes = portrait.visible_faces(ops, img.shape[:2])
    assert len(boxes) == 1
    assert boxes[0] == pytest.approx(dict(x=0.3, y=0.2, w=0.4, h=0.4))
    result, stages, _ = engine.run(img, ops, "one-face")
    assert stages == ["geometry", "portrait"]
    assert np.any(result[20:60, 30:70] != img[20:60, 50:90])
    ops.crop.rect = [0, 0.5, 1, 0.5]
    result, stages, _ = engine.run(img, ops, "no-face")
    assert stages == ["geometry"]
    np.testing.assert_array_equal(result, img[100:])
