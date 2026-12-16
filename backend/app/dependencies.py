"""FastAPI 公共依赖：客户端 IP 与当前登录用户。"""

from urllib.parse import urlparse

from fastapi import HTTPException, Request

from . import auth
from .config import SESSION_COOKIE_NAME


def _host_only(value: str) -> str:
    host = value.strip().lower()
    if host.startswith("["):
        end = host.find("]")
        if end != -1:
            return host[1:end]
    return host.split(":", 1)[0]


def require_same_origin(request: Request) -> None:
    """拒绝浏览器发来的跨站认证写请求（登录 CSRF / 退出 CSRF）。"""
    if request.method.upper() in ("GET", "HEAD", "OPTIONS"):
        return
    sec_fetch_site = request.headers.get("sec-fetch-site")
    if sec_fetch_site is not None:
        if sec_fetch_site.strip().lower() not in ("same-origin", "none"):
            raise HTTPException(
                status_code=403,
                detail={"code": "CSRF_REJECTED", "message": "跨站请求被拒绝"},
            )
        return
    origin = request.headers.get("origin")
    if not origin:
        return
    origin_host = (urlparse(origin).hostname or "").lower()
    target_host = _host_only(
        request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    )
    if not origin_host or origin_host != target_host:
        raise HTTPException(
            status_code=403,
            detail={"code": "CSRF_REJECTED", "message": "跨站请求被拒绝"},
        )


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host
    return "unknown"


def get_current_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user = auth.get_user_by_session_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHENTICATED", "message": "请先登录"})
    return user
