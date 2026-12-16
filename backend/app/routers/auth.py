"""注册、登录、退出与当前用户。"""

import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from .. import auth, config, rate_limit
from ..dependencies import get_client_ip, get_current_user, require_same_origin
from ..schemas import LoginRequest, RegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(require_same_origin)])


def _key_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8", "replace")).hexdigest()[:32]


def _rate_limited() -> HTTPException:
    return HTTPException(
        status_code=429,
        detail={"code": "RATE_LIMITED", "message": "请求过于频繁，请稍后再试"},
    )


def _raise_auth(exc: auth.AuthError) -> None:
    raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message})


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=token,
        max_age=config.SESSION_DAYS * 86400,
        httponly=True,
        secure=config.COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def _start_session(response: Response, user: dict) -> dict:
    token, _ = auth.create_session(user["id"])
    _set_session_cookie(response, token)
    return user


@router.post("/register", status_code=201, response_model=UserResponse)
def register(req: RegisterRequest, request: Request, response: Response) -> dict:
    if not config.RATE_LIMIT_DISABLED:
        ip_key = _key_digest(get_client_ip(request))
        if not rate_limit.limiter.allow(f"register:{ip_key}", *rate_limit.REGISTER_LIMIT):
            raise _rate_limited()
    try:
        user = auth.create_user(req.username, req.password)
    except auth.AuthError as exc:
        _raise_auth(exc)
    return _start_session(response, user)


@router.post("/login", response_model=UserResponse)
def login(req: LoginRequest, request: Request, response: Response) -> dict:
    ip = get_client_ip(request)
    ip_key = _key_digest(ip)
    if not config.RATE_LIMIT_DISABLED:
        if not rate_limit.limiter.allow(f"login:{ip_key}", *rate_limit.LOGIN_LIMIT):
            raise _rate_limited()
    name = auth.normalize_username(req.username)
    if (
        not auth.USERNAME_RE.fullmatch(name)
        or not (auth.PASSWORD_MIN <= len(req.password) <= auth.PASSWORD_MAX)
    ):
        raise HTTPException(
            status_code=401,
            detail={"code": "INVALID_CREDENTIALS", "message": "用户名或密码错误"},
        )
    fail_key = f"login_fail:{ip_key}:{_key_digest(name)}"
    if not config.RATE_LIMIT_DISABLED and not rate_limit.limiter.allow(
        fail_key, *rate_limit.LOGIN_FAIL_LIMIT
    ):
        raise _rate_limited()
    try:
        user = auth.authenticate(req.username, req.password)
    except auth.AuthError as exc:
        _raise_auth(exc)
    if not config.RATE_LIMIT_DISABLED:
        rate_limit.limiter.reset(fail_key)
    return _start_session(response, user)


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    token = request.cookies.get(config.SESSION_COOKIE_NAME)
    out = Response(status_code=204)
    if not token:
        return out
    auth.delete_session(token)
    out.delete_cookie(
        key=config.SESSION_COOKIE_NAME,
        path="/",
        secure=config.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    return out


@router.get("/me", response_model=UserResponse)
def me(user: dict = Depends(get_current_user)) -> dict:
    return user
