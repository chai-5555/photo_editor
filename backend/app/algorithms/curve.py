"""色调曲线：Fritsch–Carlson 单调三次 Hermite 插值 → 256 级 LUT。

与前端 src/utils/curve.ts 完全同一套算法，保证预览与导出一致。
"""

import math
from typing import Iterable, Sequence

import numpy as np

Point = Sequence[float]


def _clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


class Interpolator:
    """单调三次 Hermite 插值器（保证不过冲）。"""

    def __init__(self, points: Iterable[Point]):
        pts = sorted((_clamp01(float(p[0])), _clamp01(float(p[1]))) for p in points)
        if len(pts) < 2:
            pts = [(0.0, 0.0), (1.0, 1.0)]
        if pts[0][0] > 0.0:
            pts.insert(0, (0.0, pts[0][1]))
        if pts[-1][0] < 1.0:
            pts.append((1.0, pts[-1][1]))

        self.xs = np.array([p[0] for p in pts], dtype=np.float64)
        self.ys = np.array([p[1] for p in pts], dtype=np.float64)
        n = len(pts)

        if n == 2:
            self.m = np.array([0.0, 0.0])
            return

        d = np.diff(self.ys) / np.diff(self.xs)
        m = np.zeros(n)
        m[0] = d[0]
        m[-1] = d[-1]
        for i in range(1, n - 1):
            m[i] = 0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2.0

        for i in range(n - 1):
            if d[i] == 0:
                m[i] = 0.0
                m[i + 1] = 0.0
                continue
            a = m[i] / d[i]
            b = m[i + 1] / d[i]
            s = a * a + b * b
            if s > 9.0:
                t = 3.0 / math.sqrt(s)
                m[i] = t * a * d[i]
                m[i + 1] = t * b * d[i]
        self.m = m

    def __call__(self, x):
        xa = np.clip(np.asarray(x, dtype=np.float64), 0.0, 1.0)
        n = len(self.xs)

        if n == 2:
            span = self.xs[1] - self.xs[0]
            return self.ys[0] + (self.ys[1] - self.ys[0]) * (xa - self.xs[0]) / span

        idx = np.clip(np.searchsorted(self.xs, xa, side="right") - 1, 0, n - 2)
        h = self.xs[idx + 1] - self.xs[idx]
        t = (xa - self.xs[idx]) / h
        t2 = t * t
        t3 = t2 * t
        h00 = 2 * t3 - 3 * t2 + 1
        h10 = t3 - 2 * t2 + t
        h01 = -2 * t3 + 3 * t2
        h11 = t3 - t2
        return h00 * self.ys[idx] + h10 * h * self.m[idx] + h01 * self.ys[idx + 1] + h11 * h * self.m[idx + 1]


def build_lut(points: Iterable[Point], shadows: float = 0.0, highlights: float = 0.0) -> np.ndarray:
    """曲线 + 阴影/高光 → float32 LUT，长度 256，取值 [0,1]。"""
    f = Interpolator(points)
    xs = np.arange(256, dtype=np.float64) / 255.0
    y = f(xs)
    if shadows or highlights:
        y = y + (shadows / 100.0) * 0.22 * (1.0 - xs) ** 2
        y = y + (highlights / 100.0) * 0.22 * xs**2
    # 单调保护：插值本身单调，阴影/高光可能引入极小抖动，这里强制非降
    y = np.maximum.accumulate(np.clip(y, 0.0, 1.0))
    return y.astype(np.float32)


def apply_lut(img: np.ndarray, lut: np.ndarray) -> np.ndarray:
    """对 float32 图像按通道施加 LUT（通过 uint8 索引查表）。"""
    idx = to_lut_index(img)
    return lut[idx]


def to_lut_index(img: np.ndarray) -> np.ndarray:
    return (np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def is_identity(points: Iterable[Point]) -> bool:
    pts = list(points)
    if len(pts) != 2:
        return False
    return (
        abs(float(pts[0][0])) < 1e-6
        and abs(float(pts[0][1])) < 1e-6
        and abs(float(pts[1][0]) - 1.0) < 1e-6
        and abs(float(pts[1][1]) - 1.0) < 1e-6
    )
