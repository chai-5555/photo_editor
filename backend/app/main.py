"""PhotoLab 后端入口。

启动：
    cd backend
    uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
"""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .algorithms import face
from .config import CORS_ORIGINS, VERSION
from .db import cleanup_expired_sessions, init_db
from .pipeline.engine import STAGES
from .routers import auth as auth_router
from .routers import faces, images, render
from .storage import cleanup, cleanup_orphans

logger = logging.getLogger(__name__)

CLEANUP_INTERVAL_SECONDS = 10 * 60


async def _cleanup_loop(interval: float) -> None:
    """定时清理过期上传图片；单 worker 进程内的轻量方案。"""
    while True:
        await asyncio.sleep(interval)
        try:
            await asyncio.to_thread(cleanup)
            await asyncio.to_thread(cleanup_expired_sessions)
        except Exception:  # noqa: BLE001 - 清理失败不应中断服务
            logger.exception("periodic image cleanup failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    cleanup_orphans()
    cleanup_task = asyncio.create_task(_cleanup_loop(CLEANUP_INTERVAL_SECONDS))
    # 人脸检测模型缺失时仍允许使用其他修图工具。
    if not face.available():
        logger.warning("MediaPipe Face Landmarker 未加载，请检查依赖及 face_landmarker.task")
    try:
        yield
    finally:
        cleanup_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup_task
        face.close()


app = FastAPI(
    title="PhotoLab API",
    version=VERSION,
    description="数字信号与图像处理实践 —— 修图系统后端像素管线",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router, prefix="/api/v1")
app.include_router(images.router, prefix="/api/v1")
app.include_router(render.router, prefix="/api/v1")
app.include_router(faces.router, prefix="/api/v1")


@app.exception_handler(HTTPException)
async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
    """统一错误体：{code, message}。"""
    detail = exc.detail
    if isinstance(detail, dict) and "code" in detail:
        body = detail
    else:
        body = {"code": "ERROR", "message": str(detail)}
    return JSONResponse(status_code=exc.status_code, content=body)


@app.get("/api/v1/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": VERSION,
        "stages": [stage["name"] for stage in STAGES],
    }


@app.get("/")
def index() -> dict:
    return {
        "name": "PhotoLab API",
        "version": VERSION,
        "docs": "/docs",
        "openapi": "/openapi.json",
        "endpoints": [
            "POST /api/v1/images",
            "POST /api/v1/render",
            "GET  /api/v1/renders/{id}",
            "POST /api/v1/export",
            "POST /api/v1/faces/detect",
            "GET  /api/v1/health",
        ],
    }
