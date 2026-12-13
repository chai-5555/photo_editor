"""合成阶段：水印与文字写入像素。"""

from ...algorithms import overlay as overlay_algo
from ...schemas import Ops


def active(ops: Ops) -> bool:
    return bool(
        (ops.advanced.watermark.enabled and ops.advanced.watermark.text.strip())
        or (ops.text.enabled and ops.text.content.strip())
    )


def signature(ops: Ops) -> str:
    return ops.advanced.watermark.model_dump_json() + "|" + ops.text.model_dump_json()


def apply(img, ops: Ops):
    return overlay_algo.apply_overlay(img, ops)


STAGE = {
    "name": "overlay",
    "active": active,
    "signature": signature,
    "apply": apply,
}
