"""去雾阶段：暗通道先验。"""

from ...algorithms import dehaze as dehaze_algo
from ...schemas import Ops


def active(ops: Ops) -> bool:
    return ops.advanced.dehaze > 0


def signature(ops: Ops) -> str:
    return f'{{"dehaze":{ops.advanced.dehaze}}}'


def apply(img, ops: Ops):
    return dehaze_algo.dehaze(img, ops.advanced.dehaze / 100.0)


STAGE = {
    "name": "dehaze",
    "active": active,
    "signature": signature,
    "apply": apply,
}
