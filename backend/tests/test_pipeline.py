"""管线调度与级联缓存的测试。"""

import numpy as np

from app.pipeline import engine
from app.pipeline.cache import NodeCache
from app.schemas import BasicOps, CropOps, CurveOps, CurvePoint, Ops


def make_image() -> np.ndarray:
    rng = np.random.default_rng(7)
    return rng.random((64, 96, 3)).astype(np.float32)


def test_stage_order_is_fixed():
    ops = Ops(crop=CropOps(rotate=90), basic=BasicOps(brightness=30))
    _, applied, _ = engine.run(make_image(), ops, "img_test", None)
    assert applied == ["geometry", "tone"]


def test_noop_pipeline_returns_same_array():
    img = make_image()
    out, applied, _ = engine.run(img, Ops(), "img_test", None)
    assert applied == []
    assert np.allclose(out, img)


def test_cache_hit_on_second_run():
    cache = NodeCache()
    ops = Ops(basic=BasicOps(brightness=30))
    img = make_image()

    engine.run(img, ops, "img_test", cache)
    assert cache.misses == 1

    _, applied, all_hit = engine.run(img, ops, "img_test", cache)
    assert applied == ["tone"]
    assert all_hit is True
    assert cache.hits == 1
    assert cache.misses == 1


def test_changing_later_stage_reuses_earlier_cache():
    cache = NodeCache()
    img = make_image()

    ops1 = Ops(basic=BasicOps(brightness=30), curve=CurveOps(points={}))
    engine.run(img, ops1, "img_test", cache)
    hits_before = cache.hits

    # 只改曲线，tone 阶段应继续命中
    ops2 = Ops(
        basic=BasicOps(brightness=30),
        curve=CurveOps(points={"rgb": [CurvePoint(x=0, y=0), CurvePoint(x=1, y=0.8)]}),
    )
    _, applied, all_hit = engine.run(img, ops2, "img_test", cache)
    assert applied == ["tone", "curve"]
    assert cache.hits == hits_before + 1  # tone 命中
    assert all_hit is False


def test_different_images_do_not_share_cache():
    cache = NodeCache()
    ops = Ops(basic=BasicOps(brightness=30))
    img = make_image()
    engine.run(img, ops, "img_a", cache)
    engine.run(img, ops, "img_b", cache)
    assert cache.misses == 2


def test_curve_stage_only_touches_selected_channel():
    cache = NodeCache()
    img = np.full((8, 8, 3), 0.5, dtype=np.float32)
    ops = Ops(curve=CurveOps(points={"r": [CurvePoint(x=0, y=0), CurvePoint(x=1, y=0.2)]}))
    out, _, _ = engine.run(img, ops, "img_curve", cache)
    assert out[..., 0].mean() < 0.5
    assert np.allclose(out[..., 1], 0.5)
