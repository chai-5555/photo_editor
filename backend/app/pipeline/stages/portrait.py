"""人像阶段：只对人脸区域做磨皮 / 美白 / 瘦脸。"""

import json

from ...algorithms import beauty
from ...schemas import Ops


def active(ops: Ops) -> bool:
    p = ops.portrait
    box = ops.advanced.faceBox
    return bool(p.detected and box and (p.smooth or p.whiten or p.slim))


def signature(ops: Ops) -> str:
    return json.dumps(
        {"portrait": ops.portrait.model_dump(), "faceBox": ops.advanced.faceBox},
        sort_keys=True,
        ensure_ascii=False,
    )


def apply(img, ops: Ops):
    box = ops.advanced.faceBox or {}
    p = ops.portrait
    out, _ = beauty.beautify(
        img,
        box,
        smooth=float(p.smooth) / 100.0,
        whiten=float(p.whiten) / 100.0,
        slim=float(p.slim) / 100.0,
    )
    return out


STAGE = {
    "name": "portrait",
    "active": active,
    "signature": signature,
    "apply": apply,
}
