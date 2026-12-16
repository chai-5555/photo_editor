"""图片上传接口。"""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..config import MAX_IMAGE_BYTES
from ..dependencies import get_current_user
from ..storage import ImageError, save_image

router = APIRouter(tags=["images"])


@router.post("/images", status_code=201)
async def upload_image(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    data = await file.read()

    if not data:
        raise HTTPException(status_code=400, detail={"code": "EMPTY_FILE", "message": "文件为空"})
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail={"code": "IMAGE_TOO_LARGE", "message": f"文件超过 {MAX_IMAGE_BYTES // 1024 // 1024} MB"},
        )

    try:
        record = save_image(data, user["id"], file.filename or "upload")
    except ImageError as exc:
        raise HTTPException(
            status_code=exc.status,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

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
