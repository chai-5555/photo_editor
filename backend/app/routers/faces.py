"""人脸检测接口（前端"检测人脸"按钮调用）。"""

import time

from fastapi import APIRouter, Depends, HTTPException

from ..algorithms import codec, face
from ..config import PREVIEW_MAX_SIZE
from ..dependencies import get_current_user
from ..schemas import FaceDetectRequest
from ..storage import get_image

router = APIRouter(tags=["faces"])


@router.post("/faces/detect")
def detect_faces(req: FaceDetectRequest, user: dict = Depends(get_current_user)) -> dict:
    record = get_image(req.imageId, user["id"])
    if record is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "IMAGE_NOT_FOUND", "message": "图片不存在或已过期，请重新上传"},
        )

    if not face.available():
        raise HTTPException(
            status_code=503,
            detail={"code": "FACE_MODEL_UNAVAILABLE", "message": "人脸检测不可用，请检查 MediaPipe 依赖及模型文件"},
        )
    started = time.perf_counter()
    max_size = max(256, min(PREVIEW_MAX_SIZE, int(req.maxSize)))
    img = codec.resize_long_edge(codec.decode_file(record.source), max_size)
    faces, landmarks = face.detect_faces(img)
    elapsed = (time.perf_counter() - started) * 1000.0

    height, width = img.shape[:2]
    return {
        "faces": faces,
        "landmarks": landmarks,
        "backend": "mediapipe",
        "available": True,
        "imageSize": [width, height],
        "timeMs": round(elapsed, 1),
    }
