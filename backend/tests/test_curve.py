"""曲线插值与 LUT 的单元测试。"""

import numpy as np

from app.algorithms import curve


def test_identity_lut_is_identity():
    lut = curve.build_lut([(0.0, 0.0), (1.0, 1.0)])
    expected = np.arange(256) / 255.0
    assert np.allclose(lut, expected, atol=1 / 255)


def test_lut_is_monotonic_for_arbitrary_points():
    rng = np.random.default_rng(42)
    for _ in range(50):
        xs = np.sort(rng.uniform(0, 1, 5))
        xs[0], xs[-1] = 0.0, 1.0
        ys = np.sort(rng.uniform(0, 1, 5))
        lut = curve.build_lut(list(zip(xs, ys)))
        diffs = np.diff(lut.astype(np.float64))
        assert (diffs >= -1e-6).all(), "LUT 必须单调非降，否则会出现色带"


def test_endpoints_are_preserved():
    lut = curve.build_lut([(0.0, 0.1), (0.5, 0.5), (1.0, 0.9)])
    assert abs(float(lut[0]) - 0.1) < 1e-6
    assert abs(float(lut[255]) - 0.9) < 1e-6


def test_s_curve_pushes_contrast():
    lut = curve.build_lut([(0.0, 0.0), (0.25, 0.12), (0.75, 0.88), (1.0, 1.0)])
    assert lut[64] < 64 / 255  # 暗部更暗
    assert lut[192] > 192 / 255  # 亮部更亮


def test_shadows_lift_dark_tones_only():
    plain = curve.build_lut([(0.0, 0.0), (1.0, 1.0)])
    lifted = curve.build_lut([(0.0, 0.0), (1.0, 1.0)], shadows=50)
    assert lifted[20] > plain[20]
    assert abs(float(lifted[250]) - float(plain[250])) < 2 / 255


def test_apply_lut_matches_manual_indexing():
    lut = curve.build_lut([(0.0, 0.0), (0.5, 0.7), (1.0, 1.0)])
    img = np.array([[[0.0, 0.5, 1.0]]], dtype=np.float32)
    out = curve.apply_lut(img, lut)
    assert np.allclose(out[0, 0], [lut[0], lut[128], lut[255]])


def test_is_identity():
    assert curve.is_identity([(0, 0), (1, 1)])
    assert not curve.is_identity([(0, 0), (1, 0.9)])
