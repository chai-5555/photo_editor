"""图片上传接口。"""

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config import MAX_IMAGE_BYTES, MAX_IMAGE_SIDE
from ..storage import ImageError, save_image

router = APIRouter(tags=["images"])


@router.post("/images", status_code=201)
async def upload_image(file: UploadFile = File(...)):
    data = await file.read()

    if not data:
        raise HTTPException(status_code=400, detail={"code": "EMPTY_FILE", "message": "文件为空"})
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail={"code": "IMAGE_TOO_LARGE", "message": f"文件超过 {MAX_IMAGE_BYTES // 1024 // 1024} MB"},
        )

    try:
        record = save_image(data, file.filename or "upload")
    except ImageError as exc:
        raise HTTPException(
            status_code=exc.status,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    if max(record.width, record.height) > MAX_IMAGE_SIDE:
        raise HTTPException(
            status_code=413,
            detail={"code": "IMAGE_TOO_LARGE", "message": f"尺寸超过 {MAX_IMAGE_SIDE} px"},
        )

    from datetime import datetime, timedelta, timezone

    expires = datetime.now(timezone.utc) + timedelta(hours=6)
    return {
        "imageId": record.id,
        "width": record.width,
        "height": record.height,
        "format": record.format,
        "bytes": record.bytes,
        "expiresAt": expires.isoformat(),
    }
