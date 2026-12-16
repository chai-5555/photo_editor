# 最小账号体系 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 PhotoLab 公网部署加上最小可用的用户名/密码账号体系、服务端会话、资源归属校验、限流配额与前端登录门，同时保持原有修图功能与全部既有测试通过。

**Architecture:** FastAPI `Depends` + 标准库 `sqlite3` + `argon2-cffi` 的服务端会话 Cookie；前端 Pinia 登录门（不引入 vue-router）。生产只挂载 SQLite 账号数据卷，上传图片继续不持久化。

**Tech Stack:** Python 3.12 运行时（本地测试 3.10）、FastAPI、sqlite3、argon2-cffi、pytest、Vue 3、Pinia、Vite、Nginx。

**Spec:** `docs/superpowers/specs/2026-12-16-minimal-auth-design.md`

## Global Constraints

- 后端唯一新增运行时依赖：`argon2-cffi>=23.1`；前端不新增依赖，不引入 vue-router。
- SQLite 路径从 `PHOTOLAB_DB_PATH` 读取，默认 `backend/data/photolab.db`；`backend/data/` 写入 `.gitignore`。表结构按 spec 5.1，`init_db()` 幂等。
- Cookie 名 `photolab_session`；token `secrets.token_urlsafe(32)`，DB 只存 sha256；属性 `HttpOnly`、`Path=/`、`SameSite=Lax`、`Max-Age=SESSION_DAYS*86400`；`Secure` 由 `PHOTOLAB_COOKIE_SECURE=1` 控制；TTL 默认 7 天。
- 用户名 `strip().lower()` 后匹配 `^[a-z0-9_]{3,32}$`；密码 8–128 个字符、不 trim；密码哈希用 Argon2id（`argon2-cffi` `PasswordHasher`），用户不存在时也校验 dummy hash。
- 限流：注册 5 次/小时/IP；登录总尝试 30 次/10 分钟/IP；登录失败 5 次/5 分钟/(IP+username)，成功登录清除失败计数；`PHOTOLAB_RATE_LIMIT_DISABLED=1` 关闭。
- 配额：每用户未过期上传 50 张、300 MiB（original + source.png 实际存储字节）；超限 429 `QUOTA_EXCEEDED`。
- 公开接口只有 `GET /api/v1/health`；其余业务接口未登录 401 `UNAUTHENTICATED`；非归属用户访问按 404（`IMAGE_NOT_FOUND` / `RENDER_NOT_FOUND`）。
- 渲染响应用 `Cache-Control: private, no-store` 且保留 ETag/304；导出响应加 `Cache-Control: no-store`。
- 生产部署文件（compose.prod、deploy.sh、主机 nginx）在主机本地维护，不进仓库；仓库与 PR 中不得出现服务器 IP、域名、密码。
- 从仓库根目录执行验证：后端 `& .venv\Scripts\python.exe -m pytest -q`；前端 `corepack pnpm build`。原 98 个测试 + PR #9 的 5 个加固测试必须保持通过。

## Review Focus

- 伪造/畸形 `photolab_session` Cookie（任意字符串、超长串）→ 401 `UNAUTHENTICATED`，不能 500。测试加在 Task 3。
- 用户名带前后空格/大小写/全角字符 → 规范化为小写并接受/拒绝符合规则；登录不区分大小写。测试加在 Task 2。
- 密码长度边界 7/8/128/129 以及包含中文/Unicode 字符 → 按字符数正确接受/拒绝。测试加在 Task 2。
- 过期图片记录仍留在 `_IMAGES` 时，配额只统计未过期记录，不能阻塞新上传。测试加在 Task 4。
- `X-Forwarded-For` 多级/缺失头 → 取第一项；否则 `X-Real-IP`；否则直连地址。测试加在 Task 3。

---

### Task 1: 进程内滑动窗口限流器

**Files:**
- Create: `backend/app/rate_limit.py`
- Test: `backend/tests/test_rate_limit.py`

**Interfaces:**
- Produces:
  - `class SlidingWindowLimiter(clock: Callable[[], float] = time.monotonic)`，方法 `allow(key: str, limit: int, window_seconds: float) -> bool`、`would_allow(key: str, limit: int, window_seconds: float) -> bool`、`record(key: str, window_seconds: float) -> None`、`reset(key: str) -> None`、`clear() -> None`
  - 常量：`MAX_KEYS = 10_000`、`MAX_KEY_IDLE_SECONDS = 3600`、`REGISTER_LIMIT = (5, 3600)`、`LOGIN_LIMIT = (30, 600)`、`LOGIN_FAIL_LIMIT = (5, 300)`
  - 模块单例 `limiter = SlidingWindowLimiter()`

- [ ] **Step 1: 写失败测试** `backend/tests/test_rate_limit.py`

```python
import app.rate_limit as rl
from app.rate_limit import SlidingWindowLimiter

class FakeClock:
    def __init__(self):
        self.now = 0.0
    def __call__(self):
        return self.now

def test_allow_blocks_after_limit_then_window_slides():
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    assert [lim.allow("login:1.1.1.1", 2, 60) for _ in range(3)] == [True, True, False]
    clock.now = 60.0
    assert lim.allow("login:1.1.1.1", 2, 60) is True

def test_would_allow_is_read_only_and_record_counts():
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    assert lim.would_allow("fail", 2, 10) is True
    lim.record("fail", 10)
    lim.record("fail", 10)
    assert lim.would_allow("fail", 2, 10) is False
    lim.reset("fail")
    assert lim.would_allow("fail", 2, 10) is True

def test_expired_keys_pruned_when_key_count_exceeds_max(monkeypatch):
    monkeypatch.setattr(rl, "MAX_KEYS", 2)
    clock = FakeClock()
    lim = SlidingWindowLimiter(clock=clock)
    lim.allow("a", 1, 10)
    lim.allow("b", 1, 10)
    clock.now = 4000.0
    lim.allow("c", 1, 10)
    assert len(lim._events) <= 2
```

- [ ] **Step 2: 运行确认失败**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_rate_limit.py` → 预期 `ModuleNotFoundError: app.rate_limit` 或断言失败。
- [ ] **Step 3: 实现** `backend/app/rate_limit.py`：`threading.Lock` + `dict[str, deque[float]]`；`allow` 先清本 key 过期时间戳，未到 limit 则 append 返回 True；`would_allow` 同样清理但不写入；`record` 追加（超过 limit 也记录）；`reset` 删除 key；`clear` 清空；`allow` 在新增 key 且 key 数 ≥ `MAX_KEYS` 时清理最新时间早于 `now - MAX_KEY_IDLE_SECONDS` 的 key。
- [ ] **Step 4: 运行通过**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_rate_limit.py` → 3 passed。
- [ ] **Step 5: 提交**

```bash
git add backend/app/rate_limit.py backend/tests/test_rate_limit.py
git commit -m "feat: 添加进程内滑动窗口限流器"
```

---

### Task 2: SQLite 账号/会话服务与配置

**Files:**
- Modify: `backend/requirements.txt`（`argon2-cffi>=23.1`）
- Modify: `backend/app/config.py`
- Create: `backend/app/db.py`
- Create: `backend/app/auth.py`
- Create: `backend/tests/conftest.py`
- Test: `backend/tests/test_auth_service.py`
- Modify: `.gitignore`（加 `backend/data/`）

**Interfaces:**
- Produces:
  - `config.DB_PATH: Path`、`config.DATA_DIR: Path`、`config.SESSION_COOKIE_NAME = "photolab_session"`、`config.SESSION_DAYS`、`config.COOKIE_SECURE: bool`、`config.RATE_LIMIT_DISABLED: bool`、`config.CORS_ORIGINS: list[str]`、`config.MAX_ACTIVE_UPLOADS_PER_USER = 50`、`config.MAX_ACTIVE_STORAGE_BYTES_PER_USER = 300 * 1024 * 1024`
  - `db.connect() -> sqlite3.Connection`（`row_factory=sqlite3.Row`、`foreign_keys=ON`、`busy_timeout=5000`）
  - `db.init_db() -> None`、`db.cleanup_expired_sessions(now: int | None = None) -> int`
  - `auth.AuthError(code: str, message: str, status: int = 400)`
  - `auth.normalize_username(username: str) -> str`
  - `auth.validate_username(username: str) -> str`
  - `auth.validate_password(password: str) -> None`
  - `auth.create_user(username: str, password: str) -> dict`（`{"id", "username"}`）
  - `auth.authenticate(username: str, password: str) -> dict`
  - `auth.create_session(user_id: int) -> tuple[str, int]`（token, expires_at）
  - `auth.get_user_by_session_token(token: str | None) -> dict | None`
  - `auth.delete_session(token: str) -> None`

- [ ] **Step 1: 写测试前置与失败测试**

`backend/tests/conftest.py`（必须在 app 导入前设置环境；目录放到系统 TEMP 下避免污染仓库）：

```python
import os
import shutil
import tempfile
from pathlib import Path

_temp_root = os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir()
_test_dir = tempfile.mkdtemp(prefix="photolab-test-", dir=_temp_root)
os.environ["PHOTOLAB_DB_PATH"] = str(Path(_test_dir) / "photolab-test.db")
os.environ["PHOTOLAB_RATE_LIMIT_DISABLED"] = "1"
os.environ["PHOTOLAB_COOKIE_SECURE"] = "0"


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_test_dir, ignore_errors=True)
```

`backend/tests/test_auth_service.py` 覆盖（每个用例用唯一用户名；`autouse` fixture 调 `db.init_db()` 并清空 users/sessions 后关闭连接）：

```python
def test_create_user_validates_username_and_password():
    for bad in ["", "ab", "a b", "用户", "a" * 33]:
        with pytest.raises(AuthError) as exc:
            auth.create_user(bad, "password-123")
        assert exc.value.code == "INVALID_USERNAME"
    with pytest.raises(AuthError) as exc:
        auth.create_user("good_name", "short")
    assert exc.value.code == "WEAK_PASSWORD"

def test_password_boundaries_and_unicode_accepted():
    # 7/129 拒绝（WEAK_PASSWORD），8/128 接受；含中文密码按字符数计算
    for pw in ["a" * 7, "a" * 129]:
        with pytest.raises(AuthError) as exc:
            auth.create_user(f"u_bad_{len(pw)}", pw)
        assert exc.value.code == "WEAK_PASSWORD"
    for pw in ["a" * 8, "a" * 128, "密码abc12345"]:
        user = auth.create_user(f"u_ok_{len(pw)}", pw)
        assert auth.authenticate(user["username"], pw)["id"] == user["id"]

def test_create_user_hashes_password_with_argon2():
    user = auth.create_user("Alice_01", "password-123")
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT username, password_hash FROM users WHERE id = ?", (user["id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["username"] == "alice_01"
    assert row["password_hash"].startswith("$argon2")
    assert "password-123" not in row["password_hash"]
    assert auth.authenticate("alice_01", "password-123")["username"] == "alice_01"

def test_username_normalized_trimmed_and_case_insensitive():
    user = auth.create_user("  Alice_01  ", "password-123")
    assert user["username"] == "alice_01"
    with pytest.raises(AuthError) as exc:
        auth.create_user("ALICE_01", "password-456")
    assert exc.value.code == "USERNAME_TAKEN" and exc.value.status == 409
    assert auth.authenticate("  ALICE_01 ", "password-123")["id"] == user["id"]

def test_authenticate_rejects_unknown_user_and_wrong_password():
    user = auth.create_user("bob_01", "password-123")
    for name, pw in [("bob_01", "wrong-password"), ("nobody", "password-123")]:
        with pytest.raises(AuthError) as exc:
            auth.authenticate(name, pw)
        assert exc.value.code == "INVALID_CREDENTIALS" and exc.value.status == 401

def test_sessions_create_resolve_expire_delete():
    user = auth.create_user("carol_01", "password-123")
    token, expires_at = auth.create_session(user["id"])
    assert auth.get_user_by_session_token(token)["id"] == user["id"]
    assert auth.get_user_by_session_token("forged") is None
    assert db.cleanup_expired_sessions(now=expires_at + 1) >= 1
    assert auth.get_user_by_session_token(token) is None
    token2, _ = auth.create_session(user["id"])
    auth.delete_session(token2)
    assert auth.get_user_by_session_token(token2) is None
```

- [ ] **Step 2: 运行确认失败**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_auth_service.py` → 导入失败。
- [ ] **Step 3: 安装依赖并实现**
  - `& .venv\Scripts\python.exe -m pip install "argon2-cffi>=23.1"`；`requirements.txt` 加 `argon2-cffi>=23.1`。
  - `config.py` 从环境读取 spec 5.8 的变量；默认 DB 为 `BASE_DIR / "data" / "photolab.db"`；`DATA_DIR` 用于建目录。
  - `db.py`：`init_db()` 用 `executescript` 建 spec 5.1 的 users/sessions 表、索引并设 `PRAGMA user_version = 1`；`connect()` 每次新建短连接，自动建父目录；`cleanup_expired_sessions` 执行 `DELETE FROM sessions WHERE expires_at <= ?`。
  - `auth.py`：用户名/密码校验、`AuthError`、`PasswordHasher` 哈希与 `_DUMMY_HASH` 校验、`create_user` 捕获 `sqlite3.IntegrityError` → 409、`authenticate` 统一 401、`create_session` 生成 token 并把 sha256 存 sessions、`get_user_by_session_token` join users 校验 `expires_at > now`、`delete_session` 按 sha256 删除；`create_session` 内顺带清理过期会话。
  - `.gitignore` 追加 `backend/data/`。
- [ ] **Step 4: 运行通过**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_auth_service.py backend/tests/test_rate_limit.py` → 全绿。
- [ ] **Step 5: 提交**

```bash
git add backend/requirements.txt backend/app/config.py backend/app/db.py backend/app/auth.py backend/tests/conftest.py backend/tests/test_auth_service.py .gitignore
git commit -m "feat: 添加账号数据库与 Argon2 会话服务"
```

---

### Task 3: 认证 API、依赖与 lifespan 接入

**Files:**
- Modify: `backend/app/schemas.py`
- Create: `backend/app/dependencies.py`
- Create: `backend/app/routers/auth.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_auth_api.py`

**Interfaces:**
- Produces:
  - `dependencies.get_client_ip(request: Request) -> str`
  - `dependencies.get_current_user(request: Request) -> dict`（失败抛 401 `UNAUTHENTICATED`）
  - `schemas.RegisterRequest`、`schemas.LoginRequest`、`schemas.UserResponse`
  - `POST /api/v1/auth/register`、`POST /api/v1/auth/login`、`POST /api/v1/auth/logout`、`GET /api/v1/auth/me`
  - `main.py` lifespan 启动时 `init_db()`；周期清理同时调用 `cleanup_expired_sessions()`；CORS 来源改读 `config.CORS_ORIGINS`

- [ ] **Step 1: 写失败测试** `backend/tests/test_auth_api.py`（module-scope `client` fixture：`with TestClient(app) as c: yield c`；所有用户名用 `f"u_{uuid.uuid4().hex[:10]}"`）

```python
def test_register_login_me_logout_flow(client):
    name = unique_name()
    r = client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"})
    assert r.status_code == 201 and r.json()["username"] == name
    cookie = r.headers["set-cookie"].lower()
    assert "photolab_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie and "max-age=" in cookie
    assert client.get("/api/v1/auth/me").json()["username"] == name
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.post("/api/v1/auth/logout").status_code == 204  # 无会话也幂等
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": name, "password": "wrong-pass-1"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": name, "password": "password-123"}).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200

def test_register_duplicate_and_validation_errors(client):
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    dup = client.post("/api/v1/auth/register", json={"username": name.upper(), "password": "password-123"})
    assert dup.status_code == 409 and dup.json()["code"] == "USERNAME_TAKEN"
    bad = client.post("/api/v1/auth/register", json={"username": "a!", "password": "password-123"})
    assert bad.status_code == 400 and bad.json()["code"] == "INVALID_USERNAME"
    weak = client.post("/api/v1/auth/register", json={"username": unique_name(), "password": "short"})
    assert weak.status_code == 400 and weak.json()["code"] == "WEAK_PASSWORD"

def test_forged_and_expired_cookie_return_401(client):
    client.cookies.set("photolab_session", "forged-" + "x" * 200)
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.clear()
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    conn = db.connect()
    try:
        conn.execute("UPDATE sessions SET expires_at = 0")
        conn.commit()
    finally:
        conn.close()
    assert client.get("/api/v1/auth/me").status_code == 401

def test_get_client_ip_prefers_forwarded_for_then_real_ip_then_client():
    req = Request({"type": "http", "headers": [(b"x-forwarded-for", b"203.0.113.7, 10.0.0.1")], "client": ("10.0.0.2", 1234)})
    assert get_client_ip(req) == "203.0.113.7"
    req2 = Request({"type": "http", "headers": [(b"x-real-ip", b"203.0.113.8")], "client": ("10.0.0.2", 1234)})
    assert get_client_ip(req2) == "203.0.113.8"
    req3 = Request({"type": "http", "headers": [], "client": ("10.0.0.2", 1234)})
    assert get_client_ip(req3) == "10.0.0.2"

def test_register_rate_limit_wiring(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    headers = {"X-Forwarded-For": "198.51.100.77"}
    codes = [client.post("/api/v1/auth/register", json={"username": unique_name(), "password": "password-123"}, headers=headers).status_code for _ in range(6)]
    assert codes[:5] == [201] * 5
    assert codes[5] == 429

def test_login_failure_rate_limit_wiring(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    name = unique_name()
    headers = {"X-Forwarded-For": "198.51.100.78"}
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}, headers=headers).status_code == 201
    client.cookies.clear()
    codes = [client.post("/api/v1/auth/login", json={"username": name, "password": "wrong-pass-1"}, headers=headers).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
```

- [ ] **Step 2: 运行确认失败**（接口 404 / 函数不存在）。
- [ ] **Step 3: 实现**
  - `schemas.py`：三个 Pydantic 模型（`RegisterRequest/LoginRequest` 均 `username: str`、`password: str`；`UserResponse` 为 `id`、`username`）。
  - `dependencies.py`：`get_client_ip` 按 spec 5.5 顺序解析，`get_current_user` 读取 `SESSION_COOKIE_NAME` Cookie 并调 `auth.get_user_by_session_token`，失败抛 `HTTPException(401, detail={"code": "UNAUTHENTICATED", "message": "请先登录"})`。
  - `routers/auth.py`：`APIRouter(prefix="/auth", tags=["auth"])`；注册/登录先做限流（用 `config.RATE_LIMIT_DISABLED` 与 `rate_limit.limiter`、`get_client_ip`；限流超限抛 429 `RATE_LIMITED`），注册/登录成功用 `Response.set_cookie` 设置 spec 规定的 Cookie；登录失败按 `login_fail:<ip>:<normalized username>` 记录失败并在成功时 `reset`，达到 5 次后返回 429；`logout` 无会话也返回 204 且清除 Cookie；`me` 用 `Depends(get_current_user)`。错误统一 `HTTPException(status, detail={"code": ..., "message": ...})`。
  - `main.py`：注册 auth 路由到 `/api/v1`；lifespan 里 `init_db()`；`_cleanup_loop` 在 `cleanup` 后调用 `cleanup_expired_sessions`；CORS 使用 `config.CORS_ORIGINS`（允许方法/头保持 `*`，`allow_credentials=False`）。
- [ ] **Step 4: 运行通过**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_auth_api.py backend/tests/test_auth_service.py backend/tests/test_rate_limit.py backend/tests/test_hardening.py` → 全绿。
- [ ] **Step 5: 提交**

```bash
git add backend/app/schemas.py backend/app/dependencies.py backend/app/routers/auth.py backend/app/main.py backend/tests/test_auth_api.py
git commit -m "feat: 添加注册登录与当前用户接口"
```

---

### Task 4: 保护业务接口、归属校验、配额与缓存头

**Files:**
- Modify: `backend/app/storage.py`
- Modify: `backend/app/routers/images.py`
- Modify: `backend/app/routers/render.py`
- Modify: `backend/app/routers/faces.py`
- Modify: `backend/tests/test_api.py`
- Modify: `backend/tests/test_hardening.py`
- Test: `backend/tests/test_ownership.py`

**Interfaces:**
- Produces:
  - `ImageRecord.owner_id: int`、`ImageRecord.storage_bytes: int`
  - `save_image(data: bytes, owner_id: int, filename: str = "upload") -> ImageRecord`（内部执行配额）
  - `get_image(image_id: str, owner_id: int | None = None) -> ImageRecord | None`
  - `get_user_usage(owner_id: int) -> tuple[int, int]`（只统计未过期：数量、storage_bytes 总和）
  - `RenderStore.put(data: bytes, media_type: str, owner_id: int) -> str`、`RenderStore.get(render_id: str, owner_id: int) -> tuple[bytes, str] | None`
  - 所有受保护 router 函数增加 `user: dict = Depends(get_current_user)`，按 `user["id"]` 校验归属

- [ ] **Step 1: 更新既有测试并写失败测试**
  - `backend/tests/test_api.py` 的 `client` fixture 在 `TestClient(app)` 内先注册随机用户取得 Cookie：
    ```python
    name = "api_" + uuid.uuid4().hex[:8]
    assert c.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    ```
  - `backend/tests/test_hardening.py` 中所有 `storage.save_image(_png(), "xxx.png")` 改为 `storage.save_image(_png(), 1, "xxx.png")`。
  - 新建 `backend/tests/test_ownership.py`（module-scope client fixture；辅助 `_png()` 生成小 PNG；每个用例注册唯一用户）：

```python
def test_protected_endpoints_require_login(client):
    client.cookies.clear()
    assert client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")}).status_code == 401
    assert client.post("/api/v1/render", json={"imageId": "img_x", "ops": {}}).status_code == 401
    assert client.get("/api/v1/renders/rd_x").status_code == 401
    assert client.post("/api/v1/export", json={"imageId": "img_x", "ops": {}, "options": {}}).status_code == 401
    assert client.post("/api/v1/faces/detect", json={"imageId": "img_x"}).status_code == 401
    assert client.get("/api/v1/cache/stats").status_code == 401
    assert client.get("/api/v1/health").status_code == 200

def test_users_cannot_access_each_others_images_or_renders(client):
    register("owner_" + suffix())
    meta = upload(client)
    render = client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {}}).json()
    assert client.post("/api/v1/auth/logout").status_code == 204
    register("other_" + suffix())
    for resp in [
        client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {}}),
        client.post("/api/v1/export", json={"imageId": meta["imageId"], "ops": {}, "options": {}}),
        client.post("/api/v1/faces/detect", json={"imageId": meta["imageId"]}),
    ]:
        assert resp.status_code == 404 and resp.json()["code"] == "IMAGE_NOT_FOUND"
    stolen = client.get(render["url"])
    assert stolen.status_code == 404 and stolen.json()["code"] == "RENDER_NOT_FOUND"
    own = upload(client)
    assert client.post("/api/v1/render", json={"imageId": own["imageId"], "ops": {}}).status_code == 200

def test_render_and_export_no_store_headers(client):
    register("hdr_" + suffix())
    meta = upload(client)
    r = client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {}}).json()
    img = client.get(r["url"])
    assert img.headers["cache-control"] == "private, no-store"
    etag = img.headers["etag"]
    again = client.get(r["url"], headers={"If-None-Match": etag})
    assert again.status_code == 304 and again.headers["cache-control"] == "private, no-store"
    exported = client.post("/api/v1/export", json={"imageId": meta["imageId"], "ops": {}, "options": {"format": "png"}})
    assert "no-store" in exported.headers["cache-control"]

def test_upload_count_and_byte_quotas(client, monkeypatch):
    register("quota_" + suffix())
    monkeypatch.setattr(storage, "MAX_ACTIVE_UPLOADS_PER_USER", 1)
    assert upload(client).get("imageId")
    second = client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")})
    assert second.status_code == 429 and second.json()["code"] == "QUOTA_EXCEEDED"
    register("bytes_" + suffix())
    monkeypatch.setattr(storage, "MAX_ACTIVE_STORAGE_BYTES_PER_USER", 1)
    over = client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")})
    assert over.status_code == 429 and over.json()["code"] == "QUOTA_EXCEEDED"

def test_quota_ignores_expired_records(client, monkeypatch):
    register("expired_" + suffix())
    meta = upload(client)
    storage._IMAGES[meta["imageId"]].created -= config.IMAGE_TTL_SECONDS + 1
    monkeypatch.setattr(storage, "MAX_ACTIVE_UPLOADS_PER_USER", 1)
    assert upload(client).get("imageId")
```

- [ ] **Step 2: 运行确认失败**（未鉴权接口仍返回 200/原值，配额/缓存头断言失败）。
- [ ] **Step 3: 实现**
  - `storage.py`：`ImageRecord` 增字段；`save_image(data, owner_id, filename)` 设置 owner 与 `storage_bytes = original_path.stat().st_size + source_path.stat().st_size`；落盘后在 `_LOCK` 内用 `get_user_usage` 同等逻辑复查数量与字节配额（仅未过期记录），超限则 `shutil.rmtree(directory, ignore_errors=True)` 并抛 `ImageError("QUOTA_EXCEEDED", 说明, 429)`；`get_image` 支持 owner 过滤；`RenderStore` 内部存 `(bytes, media_type, owner_id)`，按 owner 校验（非归属返回 None）。
  - `images.py`/`render.py`/`faces.py`：全部注入 `get_current_user`；传 `user["id"]`；`get_render` 与 `export_image` 响应加 `Cache-Control`（`private, no-store` / `no-store`），304 也带同头；`cache_stats` 需登录。
  - 保留现有错误码（非归属用 404 `IMAGE_NOT_FOUND`/`RENDER_NOT_FOUND`）。
- [ ] **Step 4: 运行通过**：`& .venv\Scripts\python.exe -m pytest -q` → 所有测试通过（建议数：原 98 + 5 加固 + auth/限流/归属新增）。
- [ ] **Step 5: 提交**

```bash
git add backend/app/storage.py backend/app/routers/images.py backend/app/routers/render.py backend/app/routers/faces.py backend/tests/test_api.py backend/tests/test_hardening.py backend/tests/test_ownership.py
git commit -m "feat: 业务接口鉴权、资源归属与上传配额"
```

---

### Task 5: 前端登录门与账号交互

**Files:**
- Modify: `src/api/client.ts`
- Create: `src/stores/auth.ts`
- Create: `src/components/AuthScreen.vue`
- Create: `src/components/EditorShell.vue`（原 `App.vue` 的编辑器内容迁移）
- Modify: `src/App.vue`
- Modify: `src/components/TopBar.vue`

**Interfaces:**
- Produces:
  - `ApiError extends Error`，字段 `status: number`、`code: string`；`setUnauthorizedHandler(fn: (() => void) | null)`；`api.me()/login(username, password)/register(username, password)/logout()`
  - `useAuthStore()`：`user: Ref<AuthUser | null>`、`ready: Ref<boolean>`、`submitting: Ref<boolean>`、`error: Ref<string>`；`init()`、`login()`、`register()`、`logout()`

- [ ] **Step 1: 修改 API client**：抽出 `ApiError` 与错误体解析（兼容 `{code,message}`、`{detail:{code,message}}` 与 FastAPI 422 数组→`HTTP 422`）；所有 fetch 加 `credentials: 'same-origin'`；`jsonFetch` 支持 204；非 `/auth/` 路径遇 401 调用 `unauthorizedHandler`；`exportImage` 同样抛 `ApiError` 并在 401 时回调；新增 4 个 auth 方法（`logout` 走 204）。
- [ ] **Step 2: 新建 `src/stores/auth.ts`**：按 spec 5.7；构造时 `setUnauthorizedHandler(() => { user.value = null })`；`init()` 调 `/auth/me` 失败时 user=null 并置 ready；`login/register` 调 API，失败把 `error.message` 写入 `error`；`logout` 调 API 后清 user（API 失败也清）。
- [ ] **Step 3: 新建 `AuthScreen.vue` 并拆分 `App.vue`**
  - `AuthScreen.vue`：居中深色卡片、品牌标题、登录/注册切换标签、用户名与密码输入框、`form @submit.prevent`、提交按钮 loading 态、`auth.error` 提示、注册提示文案（用户名 3–32 位字母/数字/下划线，密码 8–128 位）；使用 `--panel/--line/--text/--accent` 等现有变量；注册成功由 store 切换，无需额外跳转。
  - `EditorShell.vue`：把原 `src/App.vue` 的 `<script setup>`、`<template>`、`<style scoped>` 整体迁移过去（导入路径保持 `@/...`）。
  - `App.vue`：只保留登录门：`onMounted(() => void auth.init())`；`!auth.ready` 显示加载提示；`!auth.user` 显示 `<AuthScreen/>`；否则显示 `<EditorShell/>`。
- [ ] **Step 4: `TopBar.vue`**：引入 `useAuthStore`；在顶栏显示 `auth.user?.username` 和「退出」按钮（点击调用 `auth.logout()`）；样式保持紧凑、沿用 `.btn` 变量。
- [ ] **Step 5: 验证构建**：`corepack pnpm build` → 构建成功，无 TypeScript/模板报错。
- [ ] **Step 6: 提交**

```bash
git add src/api/client.ts src/stores/auth.ts src/components/AuthScreen.vue src/components/EditorShell.vue src/App.vue src/components/TopBar.vue
git commit -m "feat: 添加前端登录注册与登录门"
```

---

### Task 6: 前端业务错误处理

**Files:**
- Modify: `src/stores/editor.ts`

- [ ] **Step 1: 修改错误处理**（依赖 Task 5 的 `ApiError`）：
  - `requestRender()` catch：`error instanceof ApiError` 且 `status === 401` → 直接 return（登录门处理）；`400 <= status < 500` → `toast(error.message)`，把 `backend.status` 从 `uploading/rendering` 恢复为 `backend.renderUrl ? 'ready' : 'idle'`，保留已有 renderUrl，不置 `error`；其余（网络错误/5xx）保持原「后端离线 · 本地模拟」逻辑。
  - `detectFace()` catch：401 → return；4xx → `toast(error.message)` 后 return；其余保持原占位框降级。
  - `exportProcessed` 无需改动（`EditorShell` 的导出 catch 已用 `error.message` 提示）。
- [ ] **Step 2: 验证构建**：`corepack pnpm build` → 成功。
- [ ] **Step 3: 提交**

```bash
git add src/stores/editor.ts
git commit -m "fix: 前端区分业务错误与后端离线"
```

---

### Task 7: 收尾验证与 PR

**Files:**
- No new source files; verification only.

- [ ] **Step 1:** `& .venv\Scripts\python.exe -m pytest -q` → 预期全绿（98 + 5 + 新增；记录实际数字，不得有失败/跳过）。
- [ ] **Step 2:** `corepack pnpm build` → 通过。
- [ ] **Step 3:** `git status --short` 检查没有 `pytest-of-*`、DB 文件、临时文件；只保留预期修改。
- [ ] **Step 4:** `git push -u origin feat/minimal-auth`；`gh pr create --base main --title "feat: 最小可用账号体系" --body "..."`。PR 描述列出改动、API、限流/配额值、测试数字与「生产 compose/env 由部署方在主机侧设置」；**不得包含服务器 IP/域名/凭据**。
- [ ] **Step 5:** 请用户 review/合并 PR。合并前不得自行合并。

---

### Task 8: 合并后部署与验收（主机侧，不进 PR）

**Files:**
- Modify（远端主机）: `/opt/photolab/docker-compose.prod.yml`
- 运行: `/opt/photolab/deploy.sh`

- [ ] **Step 1:** 确认 `main` 已包含 PR #9 与账号 PR；等待 ACR 两条构建成功。
- [ ] **Step 2:** 给 `/opt/photolab/docker-compose.prod.yml` 的 backend 加环境变量：`PHOTOLAB_DB_PATH: /app/data/photolab.db`、`PHOTOLAB_COOKIE_SECURE: "1"`；确认 `./data:/app/data` 挂载存在、`/app/storage` 不挂载。
- [ ] **Step 3:** `/opt/photolab/deploy.sh` → 健康检查通过；`docker compose ps` 两个服务 healthy/Up。
- [ ] **Step 4:** 用生产域名 curl 验收：
  - `/api/v1/health` 200；`/api/v1/cache/stats`、`/api/v1/images`、`/render`、`/export`、`/faces/detect` 无 Cookie 时 401；
  - 注册响应含 `photolab_session`、`HttpOnly`、`SameSite=Lax`、`Secure`；带 cookie jar 完成上传→渲染→取图→导出；
  - 注册第二个用户访问第一个用户的 imageId/renderId → 404；退出后旧 Cookie `me` → 401；
  - `/docs`、`/openapi.json` 公网 404；
  - `docker compose -f docker-compose.prod.yml up -d --force-recreate` 后：账号仍可登录（卷内 SQLite 持久化），旧图片 404（未挂 storage）。
- [ ] **Step 5:** 浏览器验收：未登录显示登录/注册页；注册进入编辑器并显示「后端渲染」；刷新保持登录；退出回登录页；配额/业务错误不显示「后端离线」；页面无控制台报错。
- [ ] **Step 6:** 记录部署时间、镜像 digest、验收结果到 `/opt/photolab/deploy.log`（或本地部署记录），更新交接文档状态；不在仓库提交任何服务器信息。
