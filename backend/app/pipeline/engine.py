"""管线调度：按固定顺序执行阶段，并用级联前缀哈希做节点缓存。

级联的含义：第 k 个阶段的 key 里包含它前面所有阶段的哈希，
因此只要改动某一阶段，后续阶段的缓存自动失效，前面的继续命中。
"""

import hashlib
from typing import Any

import numpy as np

from ..schemas import Ops
from .cache import NodeCache
from .stages import (
    color,
    curve,
    dehaze,
    equalize,
    filter as filter_stage,
    geometry,
    hsl,
    overlay,
    portrait,
    tone,
)

# 顺序即语义，不可交换（详见 docs/design.md 3.3）：
# 几何 → 均衡 → 点运算 → 曲线 → 色彩 → HSL → 去雾 → 细节 → 人像 → 合成
STAGES = [
    geometry.STAGE,
    equalize.STAGE,
    tone.STAGE,
    curve.STAGE,
    color.STAGE,
    hsl.STAGE,
    dehaze.STAGE,
    filter_stage.STAGE,
    portrait.STAGE,
    overlay.STAGE,
]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run(
    img: np.ndarray,
    ops: Ops,
    image_id: str,
    cache: NodeCache | None = None,
) -> tuple[np.ndarray, list[str], bool]:
    """返回 (结果图像, 实际执行的阶段名, 是否全部命中缓存)。"""
    applied: list[str] = []
    all_hit = True
    source_shape = img.shape[:2]
    prefix = _sha(image_id)

    for stage in STAGES:
        if not stage["active"](ops):
            continue

        # 美颜阶段需要裁剪前的尺寸，整张脸被裁掉时跳过该阶段。
        args = ()
        if stage is portrait.STAGE:
            boxes = portrait.visible_faces(ops, source_shape)
            if not boxes:
                continue
            args = (boxes,)

        key = _sha(prefix + "|" + stage["name"] + "|" + stage["signature"](ops))
        cached: Any = cache.get(key) if cache is not None else None

        if cached is not None:
            img = cached
        else:
            all_hit = False
            img = stage["apply"](img, ops, *args)
            if cache is not None:
                cache.put(key, img)

        prefix = key
        applied.append(stage["name"])

    return img, applied, all_hit and bool(applied)
