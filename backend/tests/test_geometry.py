"""几何变换阶段的单元测试。"""

import numpy as np

from app.pipeline.stages import geometry
from app.schemas import CropOps, Ops


def make_img():
    """3x2 图，每个像素带唯一编码，便于检查旋转/翻转方向。"""
    img = np.zeros((2, 3, 3), dtype=np.float32)
    img[0, 0] = [1, 0, 0]
    img[0, 1] = [0, 1, 0]
    img[0, 2] = [0, 0, 1]
    img[1, 0] = [1, 1, 0]
    img[1, 1] = [0, 1, 1]
    img[1, 2] = [1, 0, 1]
    return img


def test_rotate_90_swaps_shape_and_is_clockwise():
    img = make_img()
    out = geometry.apply(img, Ops(crop=CropOps(rotate=90)))
    assert out.shape[:2] == (3, 2)
    # 顺时针旋转后，原左上角 (0,0) 应落在右上角
    assert np.allclose(out[0, -1], img[0, 0])


def test_rotate_180():
    img = make_img()
    out = geometry.apply(img, Ops(crop=CropOps(rotate=180)))
    assert np.allclose(out[1, 2], img[0, 0])


def test_flip_horizontal():
    img = make_img()
    out = geometry.apply(img, Ops(crop=CropOps(flipH=True)))
    assert np.allclose(out[0, 0], img[0, 2])


def test_flip_vertical():
    img = make_img()
    out = geometry.apply(img, Ops(crop=CropOps(flipV=True)))
    assert np.allclose(out[0, 0], img[1, 0])


def test_ratio_crop_square():
    img = np.zeros((100, 200, 3), dtype=np.float32)
    out = geometry.apply(img, Ops(crop=CropOps(ratio="1:1")))
    assert out.shape[0] == out.shape[1]
    assert out.shape[0] == 100


def test_rect_crop():
    img = np.arange(100 * 100 * 3, dtype=np.float32).reshape(100, 100, 3)
    out = geometry.apply(img, Ops(crop=CropOps(rect=[0.0, 0.0, 0.5, 0.5])))
    assert out.shape[:2] == (50, 50)
    assert np.allclose(out[0, 0], img[0, 0])


def test_active_flag():
    assert not geometry.active(Ops(crop=CropOps()))
    assert geometry.active(Ops(crop=CropOps(rotate=90)))
    assert geometry.active(Ops(crop=CropOps(ratio="16:9")))
