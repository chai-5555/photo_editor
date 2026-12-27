"""渲染、取图与导出接口。"""

import hashlib
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from ..algorithms import codec, histogram
from ..config import PREVIEW_MAX_SIZE, PREVIEW_MAX_SIZE_LIMIT, PREVIEW_QUALITY
from ..dependencies import get_current_user
from ..pipeline import engine
from ..pipeline.cache import NodeCache
from ..pipeline.stages import geometry, portrait
from ..schemas import ExportRequest, RenderRequest, RenderResponse
from ..storage import RenderStore, get_image

router = APIRouter(tags=["render"])

CACHE = NodeCache()
RENDERS = RenderStore()

_EXT = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "webp": "webp"}


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


@router.post("/render", response_model=RenderResponse)
def render_preview(req: RenderRequest, user: dict = Depends(get_current_user)) -> RenderResponse:
    record = get_image(req.imageId, user["id"])
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "IMAGE_NOT_FOUND", "message": "图片不存在或已过期，请重新上传"},
        )

    started = time.perf_counter()

    img = codec.decode_file(record.source)
    max_size = _clamp(req.maxSize or PREVIEW_MAX_SIZE, 256, PREVIEW_MAX_SIZE_LIMIT)
    img = codec.resize_long_edge(img, max_size)

    out, applied, from_cache = engine.run(img, req.ops, req.imageId, CACHE)

    quality = _clamp(req.quality or PREVIEW_QUALITY, 40, 100)
    payload, media_type = codec.encode(out, "jpeg", quality)
    render_id = RENDERS.put(payload, media_type, user["id"])

    elapsed = (time.perf_counter() - started) * 1000.0
    height, width = out.shape[:2]
    # 保留旧版预览使用的裁剪范围。新面板直接绘制 faceBoxes 中已映射的轮廓。
    face_viewport = None
    if req.ops.portrait.faces:
        h, w = img.shape[:2]
        if req.ops.crop.rotate % 360 in (90, 270):
            w, h = h, w
        left, top, right, bottom = geometry.crop_bounds(w, h, req.ops.crop)
        face_viewport = (left / w, top / h, (right - left) / w, (bottom - top) / h)

    return RenderResponse(
        renderId=render_id,
        url=f"/api/v1/renders/{render_id}",
        width=width,
        height=height,
        histogram=histogram.rgb_histogram(out),
        renderTimeMs=round(elapsed, 1),
        fromCache=from_cache,
        appliedStages=applied,
        faceBoxes=portrait.visible_faces(req.ops, img.shape[:2]),
        faceViewport=face_viewport,
    )


@router.get("/renders/{render_id}")
def get_render(render_id: str, request: Request, user: dict = Depends(get_current_user)) -> Response:
    item = RENDERS.get(render_id, user["id"])
    if item is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "RENDER_NOT_FOUND", "message": "渲染结果不存在或已过期"},
        )

    payload, media_type = item
    etag = '"' + hashlib.sha256(payload).hexdigest()[:16] + '"'

    if request.headers.get("if-none-match") == etag:
        return Response(
            status_code=304,
            headers={"ETag": etag, "Cache-Control": "private, no-store"},
        )

    return Response(
        content=payload,
        media_type=media_type,
        headers={"ETag": etag, "Cache-Control": "private, no-store"},
    )


@router.post("/export")
def export_image(req: ExportRequest, user: dict = Depends(get_current_user)) -> Response:
    record = get_image(req.imageId, user["id"])
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "IMAGE_NOT_FOUND", "message": "图片不存在或已过期"},
        )

    started = time.perf_counter()
    img = codec.decode_file(record.source)
    if req.options.maxSize:
        img = codec.resize_long_edge(img, _clamp(req.options.maxSize, 256, 12000))

    out, _, _ = engine.run(img, req.ops, req.imageId, cache=None)
    fmt = (req.options.format or "jpeg").lower()
    payload, media_type = codec.encode(out, fmt, _clamp(req.options.quality, 40, 100))

    elapsed = (time.perf_counter() - started) * 1000.0
    ext = _EXT.get(fmt, "jpg")
    filename = f"photolab-{record.id}.{ext}"

    return Response(
        content=payload,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Render-Time-Ms": f"{elapsed:.0f}",
            "Access-Control-Expose-Headers": "X-Render-Time-Ms, Content-Disposition",
            "Cache-Control": "no-store",
        },
    )


@router.get("/cache/stats")
def cache_stats(user: dict = Depends(get_current_user)) -> dict:
    return CACHE.stats()
