"""滤波算法的测试。"""

import numpy as np

from app.algorithms import filters


def constant(value: float = 0.5, size: int = 24) -> np.ndarray:
    return np.full((size, size, 3), value, dtype=np.float32)


def test_box_filter_preserves_constant():
    out = filters.box_filter(constant(), 3)
    assert np.allclose(out, 0.5, atol=1e-6)


def test_box_filter_of_delta_is_uniform():
    img = np.zeros((9, 9, 1), dtype=np.float32)
    img[4, 4, 0] = 1.0
    out = filters.box_filter(img, 1)
    # 只有窗口覆盖到该点的像素（3..5 行/列）得到 1/9
    assert abs(float(out[4, 4, 0]) - 1 / 9) < 1e-6
    assert abs(float(out[3, 5, 0]) - 1 / 9) < 1e-6
    assert abs(float(out[0, 0, 0])) < 1e-6


def test_box_filter_accepts_single_channel():
    img = np.full((16, 16), 0.25, dtype=np.float32)
    out = filters.box_filter(img, 2)
    assert out.shape == img.shape
    assert np.allclose(out, 0.25, atol=1e-6)


def test_gaussian_preserves_constant():
    out = filters.gaussian_blur(constant(), 2.0)
    assert np.allclose(out, 0.5, atol=1e-5)


def test_gaussian_blurs_edge():
    img = np.zeros((32, 32, 1), dtype=np.float32)
    img[:, 16:, 0] = 1.0
    out = filters.gaussian_blur(img, 2.0)
    assert 0.05 < float(out[16, 14, 0]) < 0.95
    assert abs(float(out[16, 0, 0])) < 1e-4


def test_unsharp_increases_edge_contrast():
    img = np.zeros((48, 48, 3), dtype=np.float32)
    img[:, 24:, :] = 0.6
    img[:, :24, :] = 0.4
    out = filters.unsharp_mask(img, sigma=2.0, amount=1.0)
    assert out[:, :24, :].min() < 0.4
    assert out[:, 24:, :].max() > 0.6


def test_guided_filter_smooths_noise_but_keeps_edge():
    rng = np.random.default_rng(0)
    img = np.zeros((64, 64, 1), dtype=np.float32)
    img[:, :32, 0] = 0.2
    img[:, 32:, 0] = 0.8
    noisy = np.clip(img + rng.normal(0, 0.05, img.shape).astype(np.float32), 0, 1)

    out = filters.guided_filter(noisy, noisy, radius=3, eps=0.01)
    left = float(out[:, :28, 0].mean())
    right = float(out[:, 36:, 0].mean())
    assert right - left > 0.5, "边缘应被保留"
    assert out[:, :28, 0].std() < noisy[:, :28, 0].std(), "平坦区噪声应下降"


def test_denoise_respects_strength():
    rng = np.random.default_rng(1)
    img = np.clip(rng.random((32, 32, 3)).astype(np.float32), 0, 1)
    none = filters.denoise(img, 0.0)
    assert np.allclose(none, img)

    strong = filters.denoise(img, 1.0)
    assert strong.std() < img.std()


def test_clarity_adds_local_contrast():
    img = np.zeros((64, 64, 3), dtype=np.float32)
    img[:, :32] = 0.4
    img[:, 32:] = 0.6
    out = filters.clarity(img, 0.6, radius=16)
    assert out[0, 30, 0] < img[0, 30, 0]
    assert out[0, 34, 0] > img[0, 34, 0]
    assert out.min() >= 0.0 and out.max() <= 1.0
