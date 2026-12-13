"""PhotoLab 后端入口。

启动：
    cd backend
    uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import VERSION
from .pipeline.engine import STAGES
from .routers import faces, images, render

@asynccontextmanager
async def lifespan(_: FastAPI):
    # 预加载 Haar 模型：放在主线程，避免首个请求在线程池里初始化
    try:
        from .algorithms.face import warmup

        warmup()
    except Exception:  # noqa: BLE001 - 模型缺失不应阻止服务启动
        pass
    yield


app = FastAPI(
    title="PhotoLab API",
    version=VERSION,
    description="数字信号与图像处理实践 —— 修图系统后端像素管线",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
