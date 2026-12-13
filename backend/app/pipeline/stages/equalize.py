"""直方图均衡阶段：只作用于 HSV 的 V 通道，保持色相与饱和度。"""

from ...algorithms import colorspace
from ...algorithms import equalize as equalize_algo
from ...schemas import Ops


def active(ops: Ops) -> bool:
    return bool(ops.equalize.enabled and ops.equalize.strength > 0)


def signature(ops: Ops) -> str:
    return ops.equalize.model_dump_json()


def apply(img, ops: Ops):
    h, s, v = colorspace.rgb_to_hsv(img)
    v2 = equalize_algo.equalize_v(
        v,
        ops.equalize.strength / 100.0,
        ops.equalize.clahe,
        ops.equalize.clipLimit,
    )
    return colorspace.hsv_to_rgb(h, s, v2)


STAGE = {
    "name": "equalize",
    "active": active,
    "signature": signature,
    "apply": apply,
}
