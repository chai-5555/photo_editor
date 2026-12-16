# PhotoLab 最小账号体系设计

> 日期：2026-12-16
> 状态：待用户确认
> 关联：部署交接文档 9.1；前置 PR #9（过期清理与图片/缓存上限）

## 1. 意图

PhotoLab 已公网部署，但后端所有接口无认证、无限流。用户明确不要 Basic Auth，而要面向 C 端用户的真正账号体系。本次先做「最小可用版」：

- 用户名 + 密码开放注册
- 登录 / 退出 / 当前用户会话
- 服务端会话 Cookie
- 图片 / 渲染结果 / 导出 / 人脸检测按用户归属校验
- 登录与注册限流、每用户上传配额
- 前端登录门（未登录不能进入编辑器）、退出与 401 处理
- SQLite 只持久化账号与会话数据；上传图片继续不持久化

## 2. 非目标

- 邮箱/短信验证、找回密码、修改密码、个人资料页
- 管理员后台、角色权限、封禁系统
- 图片历史/相册、持久化上传文件、配额面板
- OAuth / 社交登录、验证码
- 多实例部署、Redis 限流、高可用
- 第三方 API Token / JWT 接口
- 引入 vue-router（当前单视图应用不需要）

## 3. 约束与现状

- 后端 FastAPI + 单 worker uvicorn（Dockerfile CMD），Python 3.12 运行时；numpy / OpenCV / Pillow。
- 前端 Vue 3 + Pinia，无路由；`App.vue` 就是整个编辑器布局。
- 图片存在内存 `_IMAGES` 字典 + `backend/storage/<imageId>/` 目录，6 小时 TTL；渲染结果存在内存 `RenderStore`；均无用户字段。
- 前端编辑器 store 在创建时会自动上传默认样图并请求渲染；编辑器必须在登录后才创建。
- 生产链路：主机 nginx（HTTPS）→ 前端容器 nginx（`127.0.0.1:8888`）→ 后端 `backend:8000`。`/docs`、`/openapi.json` 已由主机 nginx 对公网屏蔽，本机 8888 仍可访问。
- 主机 nginx 已把 `X-Forwarded-For` 覆盖为 `$remote_addr`；前端容器 nginx 会把自身对端地址追加到 XFF，因此后端拿到的 XFF 第一项是真实客户端 IP。
- 主机 1.7G 内存 + 2G swap，backend `mem_limit: 1g`。PR #9 已把 `MAX_IMAGE_SIDE` 降到 4096、缓存降到 128M/64M，并补上过期/孤儿文件清理。
- 已否决 Basic Auth；ACR 在合并到 `main` 后自动重建前后端镜像。
- 生产部署文件（`/opt/photolab/docker-compose.prod.yml`、`deploy.sh`、主机 nginx 配置、证书）放在主机本地，不进入这个 PUBLIC 仓库；仓库里的 `docker-compose.yml` 只是本地开发栈。账号代码 PR 只改应用代码与测试，生产环境变量、挂载与 nginx 由部署执行方（本次会话）直接维护。
- 生产 compose 不映射 backend 端口（只在 compose 内网）且安全组未放行 8000；仓库 dev compose 的 `8000:8000` 只用于本机开发。公网请求必然经过主机 nginx，因此「XFF 第一项是可信客户端 IP」的生产假设成立。

## 4. 方案选择

用户已选方案 A。

### A. 轻量自研（采用）
FastAPI `Depends` + Python 标准库 `sqlite3` + `argon2-cffi` 密码哈希 + 服务端 Session Cookie + 进程内限流器；前端 Pinia 登录门，不加路由。

- 优点：依赖少（只多 `argon2-cffi`）、代码透明、与现有结构贴合、适合课设讲解。
- 代价：安全代码自己维护；限流与单 worker 绑定；后续扩展多实例需改。

### B. SQLAlchemy + 认证框架（未采用）
ORM + `fastapi-users`/类似框架。更接近生产常见写法，但依赖多、改造面大，与最小版目标不匹配。

### C. JWT 无状态（未采用）
不存会话表，看起来简单；但退出/失效难以即时控制，localStorage 存 token 有 XSS 风险，不符合本次以 Cookie 为主的同源部署。

## 5. 详细设计

### 5.1 数据模型与持久化

SQLite 文件路径由 `PHOTOLAB_DB_PATH` 指定，默认 `backend/data/photolab.db`（本地开发；`backend/data/` 加入 `.gitignore`）。生产 compose 设置 `PHOTOLAB_DB_PATH=/app/data/photolab.db`，并把宿主机 `./data` 挂到 `/app/data`。

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  created_at    INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);
PRAGMA user_version = 1;
```

- 每次操作独立连接（`sqlite3.connect(path, timeout=5)`），`row_factory=sqlite3.Row`，`foreign_keys=ON`，`busy_timeout=5000`。不引入 ORM。
- `init_db()` 在应用 lifespan 启动时幂等执行；本版不提供迁移框架。
- 时间统一用 epoch 秒整数。
- 用户名先 `strip()` 再转小写，规则 `^[a-z0-9_]{3,32}$`；登录不区分大小写。
- 密码 8–128 个字符，不做 trim；用 `argon2-cffi` 的 `PasswordHasher`（Argon2id）存 PHC 字符串。用户不存在时也对固定 dummy hash 做一次校验，减少时序枚举。

### 5.2 会话与 Cookie

- Cookie 名 `photolab_session`；随机 token = `secrets.token_urlsafe(32)`；数据库只存 `sha256(token)`。
- 会话有效期 `PHOTOLAB_SESSION_DAYS`，默认 7 天；注册/登录时新建会话，退出时删除该会话；过期会话在登录/注册时和周期清理中删除。
- Cookie 属性：`HttpOnly`、`Path=/`、`SameSite=Lax`、`Max-Age=TTL`；`Secure` 由 `PHOTOLAB_COOKIE_SECURE=1` 开启（生产开启，本地/测试关闭）。
- 每次需要认证的请求按 Cookie token 查 sessions + users；过期或查不到返回 401。
- 同源部署，不需要跨域 Cookie；移除现有 `allow_origins=["*"]`，改为可选环境变量 `PHOTOLAB_CORS_ORIGINS`（逗号分隔，默认空）。开发态走 Vite 同源代理，不受影响。
- CSRF：依赖 `SameSite=Lax` + 同源部署；本版不加 CSRF token。若以后开放跨域或跨站调用，需要补 CSRF 防护。

### 5.3 认证 API

所有错误沿用 `{code, message}` 结构。

| 方法 | 路径 | 请求 | 成功 | 主要错误 |
|---|---|---|---|---|
| POST | `/api/v1/auth/register` | `{username, password}` | 201 `{id, username}` + Set-Cookie | 400 `INVALID_USERNAME` / `WEAK_PASSWORD`，409 `USERNAME_TAKEN`，429 `RATE_LIMITED` |
| POST | `/api/v1/auth/login` | `{username, password}` | 200 `{id, username}` + Set-Cookie | 401 `INVALID_CREDENTIALS`，429 `RATE_LIMITED` |
| POST | `/api/v1/auth/logout` | 无 | 204 + 清除 Cookie（无会话也返回 204） | — |
| GET | `/api/v1/auth/me` | 无 | 200 `{id, username}` | 401 `UNAUTHENTICATED` |

- 注册成功即自动登录（返回 201 + Set-Cookie）。
- 登录失败统一返回「用户名或密码错误」，不区分用户不存在与密码错误。

### 5.4 鉴权范围与归属

- 公开接口：`GET /api/v1/health`（供 Docker healthcheck）。
- 需要登录：
  - `POST /api/v1/images`
  - `POST /api/v1/render`
  - `GET /api/v1/renders/{render_id}`
  - `POST /api/v1/export`
  - `POST /api/v1/faces/detect`
  - `GET /api/v1/cache/stats`
- 未登录统一 401 `UNAUTHENTICATED`（`WWW-Authenticate` 可不加）。
- 归属校验：
  - `ImageRecord` 增加 `owner_id: int` 与 `storage_bytes: int`（`original` + `source.png` 的总字节数）。
  - `save_image(data, owner_id, filename)` 记录归属；`get_image(image_id, owner_id)` 在图片不存在、过期或不属于该用户时返回 `None`。
  - `RenderStore.put(data, media_type, owner_id)` / `get(render_id, owner_id)` 同样按用户隔离。
  - 非归属用户访问图片、渲染结果、人脸检测、导出统一得到 404 `IMAGE_NOT_FOUND` / `RENDER_NOT_FOUND`，不暴露「该 id 存在」。
  - 上传尺寸校验已在 PR #9 前移到落盘前；本设计保持。
- 缓存与退出：`GET /api/v1/renders/{render_id}` 保留 ETag/If-None-Match，但响应头改为 `Cache-Control: private, no-store`；导出响应同样加 `Cache-Control: no-store`。这样退出或会话过期后，浏览器不能凭私有缓存绕过服务端鉴权。
- 缓存统计只要求登录，不区分用户（不含敏感数据）。

### 5.5 限流与配额

**客户端 IP 取值**：优先取 `X-Forwarded-For` 第一项，其次 `X-Real-IP`，最后 `request.client.host`。主机 nginx 已覆盖 XFF，生产可信；本地开发退回直连地址。

**进程内滑动窗口限流器**（`threading.Lock` + 每 key 的时间戳 deque，可注入 `time.monotonic` 供测试）：

| 桶 | key | 默认限制 |
|---|---|---|
| 注册 | `register:<ip>` | 5 次 / 小时 |
| 登录总尝试 | `login:<ip>` | 30 次 / 10 分钟 |
| 登录失败 | `login_fail:<ip>:<username>` | 5 次 / 5 分钟（期间再尝试返回 429；成功登录清除该 key） |

- 超过限制返回 429 `RATE_LIMITED`。
- 测试/本地可通过 `PHOTOLAB_RATE_LIMIT_DISABLED=1` 关闭；限流器本身另有单元测试（注入假时钟）。
- 键数量超过阈值（如 10,000）时清理过期项，避免随机用户名造成内存增长。
- 说明：单 worker 进程内限流，重启会清零；对当前单机课设够用，后续多实例需外置到 Redis/网关。
- Nginx 边缘另有 `/api/v1/auth/` 20r/m（burst 10）与全站 10r/s（burst 40）的粗粒度限流，作为纵深防御。

**每用户上传配额**（仅统计未过期的 `_IMAGES` 记录）：

| 项 | 默认值 |
|---|---|
| 活跃上传数量 | 50 张 |
| 活跃存储字节（original + source.png） | 300 MiB |

- 超限返回 429 `QUOTA_EXCEEDED`，message 说明触发的限制。
- 过期图片由 PR #9 的定时清理删除并释放配额；存储目录不挂卷，容器重建即清空（用户已确认）。

### 5.6 后端结构

新增/修改文件（均在 `backend/app/`）：

- `db.py`：连接、`init_db()`、`cleanup_expired_sessions()`。
- `auth.py`：用户/会话的 SQLite 操作、Argon2 哈希与校验、用户名/密码规则、token 生成与哈希。
- `rate_limit.py`：滑动窗口限流器与登录/注册规则。
- `dependencies.py`：`get_current_user(request)`（FastAPI 依赖，失败抛 401）；`get_client_ip(request)`。
- `routers/auth.py`：4 个认证接口。
- `main.py`：lifespan 里 `init_db()`；周期清理同时清会话；CORS 改为环境变量配置。
- `routers/images.py`、`render.py`、`faces.py`：注入当前用户、传 owner_id、归属校验。
- `storage.py`：`ImageRecord` 字段、`save_image`/`get_image`、`RenderStore` owner 化、配额统计辅助。
- `config.py`：新增上述常量（DB 路径、Session、Cookie Secure、限流开关、配额）。
- `schemas.py`：`RegisterRequest`、`LoginRequest`、`UserResponse`。

### 5.7 前端结构

- `src/stores/auth.ts`（Pinia）：`user`、`ready`、`error`；`init()` 调 `/auth/me`（401 视为未登录）；`login()`、`register()`、`logout()`。
- `src/api/client.ts`：新增 `me/login/register/logout`；所有请求显式 `credentials: 'same-origin'`；统一解析错误；除认证接口外遇到 401 时回调 `auth.ts` 清空用户（导出接口的 fetch 也处理）。
- `src/App.vue` 变为登录门：
  - 启动时 `auth.init()`；
  - 检查中显示加载态；
  - 未登录显示 `<AuthScreen />`；
  - 已登录显示 `<EditorShell />`。
- 原 `App.vue` 的编辑器内容原样迁到 `src/components/EditorShell.vue`（仅调整相对导入）；这样编辑器 store（及其启动自动上传/渲染）只在登录后创建。
- `src/components/AuthScreen.vue`：居中卡片，登录/注册两个标签页；用户名、密码输入框；提交按钮、加载态、错误提示；复用现有深色主题变量；回车提交。注册成功自动登录进入编辑器。
- `src/components/TopBar.vue`：显示当前用户名和「退出」按钮；退出调用 `/auth/logout` 并清空用户，回到登录页。
- 错误不再一律伪装成「后端离线」：API 错误对象带 HTTP status 与后端 `code/message`。编辑器 store 在 `ensureImageId` / `requestRender` / 导出 / `detectFace` 中：
  - 401 → 交给登录门清空用户并回登录页；
  - 429（限流或配额）、400、413、404 等业务错误 → toast 服务端 message，保持已登录界面，不切到本地模拟；
  - 只有网络错误 / 5xx 才沿用原有的「后端离线 · 本地模拟」降级路径。
- 不做页面路由；登录门等价于单页应用的「路由守卫」。

### 5.8 配置与部署

环境变量（生产 compose 追加到 backend）：

| 变量 | 默认 | 生产值 |
|---|---|---|
| `PHOTOLAB_DB_PATH` | `backend/data/photolab.db` | `/app/data/photolab.db` |
| `PHOTOLAB_COOKIE_SECURE` | `0` | `1` |
| `PHOTOLAB_SESSION_DAYS` | `7` | 7 |
| `PHOTOLAB_RATE_LIMIT_DISABLED` | `0` | `0` |
| `PHOTOLAB_CORS_ORIGINS` | 空 | 空 |

- 生产 compose 的 backend 挂载 `./data:/app/data`（已存在），不挂 `/app/storage`。
- 主机 nginx 保持 `/docs`、`/openapi.json` 公网 404；`/api/v1/auth/` 边缘限流保留。
- 上述生产 compose / nginx / 部署脚本均在主机本地维护，不属于仓库 PR；实施者在本会话内直接修改并验收（backend 环境变量、挂载、`docker compose up -d`、TLS 与限流检查）。
- 账号数据备份：SQLite 文件在 `/opt/photolab/data/`，可用 `sqlite3 photolab.db ".backup ..."` 或停机拷贝；不在本次代码范围。
- 合并到 `main` 后 ACR 自动构建；用 `/opt/photolab/deploy.sh` 拉取并滚动重建。重启容器/主机后账号仍可登录（DB 在挂载卷）。

### 5.9 测试计划

**后端 pytest**（目标：原 98 个全部 + 新增全绿）：

- 现有 `test_api.py`：共享 client fixture 先注册一个随机用户获得 Cookie，其余用例不变仍通过。
- 新增 `test_auth.py`：
  - 注册成功：201、Set-Cookie 含 HttpOnly/SameSite=Lax/Max-Age、数据库存的是 Argon2 哈希而非明文；
  - 重复用户名 409；非法用户名/弱密码 400；用户名大小写不敏感；
  - 登录成功/密码错误 401；`me` 未登录 401、登录后 200；退出后 `me` 401 且原 Cookie 失效；
  - 会话过期（直接改 DB expires_at）后 401；
  - 未登录访问各受保护接口 401；
  - 用户 B 无法 render/export/faces/取渲染图用户 A 的 imageId/renderId（404）；
  - 上传配额触发 429（测试中调小限额）；限流器单元测试（注入假时钟，覆盖窗口滑动与成功清除失败计数）。
  - 渲染响应头断言 `Cache-Control: private, no-store`、导出响应头断言 `no-store`，且 ETag 条件请求仍可 304。
- 测试用 `conftest.py` 在导入 app 前设置临时 DB 路径与 `PHOTOLAB_RATE_LIMIT_DISABLED=1`；限流规则用限流器单元测试覆盖。
- 回归：PR #9 的 5 个加固测试保持通过。

**前端**：

- `corepack pnpm build`（或等价 pnpm 命令）通过。
- 部署后浏览器验证：未登录显示登录/注册页；注册成功进入编辑器并正常渲染；刷新保持登录；退出回到登录页；清除/过期 Cookie 后自动回登录；`/docs` 公网 404。
- 部署后浏览器验证（错误处理）：触发配额或非法上传时显示服务端错误 message 而不是「后端离线」；退出后回看已看过的渲染 URL 不能靠浏览器缓存绕过鉴权。

**部署验收**：

- 未带 Cookie：`/api/v1/health` 200；`/api/v1/images`、`/render`、`/export`、`/faces/detect`、`/cache/stats` 401。
- curl 带 Cookie jar：注册 → 上传 → 渲染 → 取图 → 导出；用户 B 访问 A 的资源 404；退出后原 Cookie 401。
- 重建容器后已注册账号仍能登录（SQLite 卷持久化）。
- 账号数据不含上传图片；容器重建后旧图片 404（符合「不持久化上传」决定）。

### 5.10 风险与后续

- 开放注册 + 无邮箱验证：可能被批量注册；以注册/登录限流、上传配额和运维观察缓解，后续可加邮箱验证/邀请码。
- 无找回密码：用户忘记密码目前无法自助恢复；作为最小版非目标，后续补邮件通道或管理员重置。
- 单进程内存限流重启清零；多实例部署时需改用共享存储。
- SQLite 单写者：当前单机小流量足够；未来可迁移 PostgreSQL。
- Argon2 单次约 64 MiB 内存；登录已限流，后端 `mem_limit` 1g + swap 兜底。
- 站点在改动合并部署前仍无鉴权；用户已选择立即开放并接受风险。
- 留待实现者决定：Argon2 具体参数、错误文案、UI 细节与配色、测试 fixture 组织；不改变本设计的行为约定。

## 6. Builder-check 澄清结果

1. **生产部署文件位置**：在主机本地，不在仓库；本设计 5.8 的部署步骤由本次会话直接执行，不属于 PR。
2. **backend 公网暴露**：生产不映射 8000、安全组未放行；dev compose 的 8000 仅本机开发。XFF 可信假设成立（主机 nginx 已覆盖 XFF）。
3. **渲染结果缓存**（实现者决定）：受保护响应改 `private, no-store`，保留 ETag；导出加 `no-store`，退出/过期立即生效。
4. **前端错误回退**（实现者决定）：业务错误（429/400/413/404 等）显示后端 message，不伪装离线；仅网络错误/5xx 回退本地模拟；401 统一回登录门。

## 7. 审查修复补充（2026-12-16）

首轮独立代码审查后，在不改变目标与非目标的前提下补充以下行为约定（实现已同步）：

- **会话与前端生命周期**
  - 退出接口无会话时仍返回 204，但只有请求确实携带会话 Cookie 时才返回清除 Cookie 的 `Set-Cookie`。
  - 前端退出请求失败（网络错误/5xx）时不清空本地登录态，保留当前会话并提示重试；只有服务端确认 204 后才清空。
  - 编辑器 store 增加 `resetSession()` / `startSession()`：退出、收到 401 或切换账号时清空图片/操作/渲染 ID/状态、吊销 `blob:` URL 并使在途请求失效；`EditorShell` 挂载时调用 `startSession()`；编辑器 store 创建时不再自动上传/渲染。
- **认证写请求 CSRF**：`/auth/*` 的非安全方法检查 `Sec-Fetch-Site`（仅允许 `same-origin`/`none`）或 `Origin` 与 `Host` 主机名一致，否则返回 403 `CSRF_REJECTED`。不带这两个头的非浏览器客户端（curl、测试）不受影响。
- **登录失败限流**：认证前原子预占失败名额（`allow` 后认证，成功 `reset`），消除并发竞态；成功登录清除失败计数。
- **Argon2 并发上限**：密码哈希/校验使用进程级信号量，最多 2 个 Argon2 操作同时执行；参数为 `PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)`，峰值内存约 128 MiB。
- **限流器键与内存**：限流键不保存原始用户名/IP（SHA-256 截断）；全局清理按每个 key 自己的窗口判断；超过 `MAX_KEYS` 时硬淘汰最久未使用 key。
- **登录输入约束**：在进入限流失败计数/Argon2 前校验用户名格式与密码长度（8–128）。
- **测试补充**：并发哈希/校验上限、硬 key 上限、按 key 窗口清理、登录成功清除失败计数、登录总限流、跨站拒绝、无 Cookie 退出不返回清除头、畸形 Cookie 变体、退出后旧 token 重放、并发失败名额、长输入限流键长度；后端测试 137 passed。
