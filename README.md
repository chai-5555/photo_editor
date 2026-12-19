# PhotoLab · 数字信号与图像处理实践

一个前后端分离的在线修图系统，参考醒图 / Snapseed / 泼辣修图的交互，用于《数字信号与图像处理》课程实践作业。

> **当前状态：功能完整，账号体系已上线**
> 十个后端阶段全部实现，任务书要求的全部功能都走 FastAPI + numpy 管线真实渲染，
> 预览与导出结果一致（水印、文字是写进像素的，不是网页图层）。
> 已支持用户名/密码注册登录、会话 Cookie、按用户隔离图片与配额、登录/上传限流；
> 构图支持自由裁剪（拖拽选框 + 8 手柄），调节支持光感（γ 校正）。
> 顶栏绿点实时显示「后端渲染 · xx ms」，后端未启动时自动回落为本地模拟。

后端与算法的完整设计（接口契约、公式、性能策略、里程碑与分工）见 [`docs/design.md`](docs/design.md)。

想从零开始弄懂图像处理与这些算法？见面向零基础的教学文档 [`docs/learning-guide.md`](docs/learning-guide.md)：从"像素是什么"讲起，逐功能对应到仓库里的真实代码，附手算例子与自测题。

账号体系与光感/自由裁剪的设计与实施记录见 [`docs/superpowers/specs/`](docs/superpowers/specs/) 与 [`docs/superpowers/plans/`](docs/superpowers/plans/)。

## 界面预览

| 调节（直方图 + 滑杆） | 曲线（单调三次插值 + LUT） |
| --- | --- |
| ![调节面板](docs/screenshots/01-overview.jpg) | ![曲线面板](docs/screenshots/02-curve.jpg) |
| **人像（仅人脸区域磨皮）** | **高级（暗通道去雾 / 可见水印）** |
| ![人像面板](docs/screenshots/03-portrait.jpg) | ![高级面板](docs/screenshots/04-advanced.jpg) |
| **后端管线（equalize → color → hsl → filter）** | **HSL 分区调色** |
| ![后端渲染](docs/screenshots/05-backend.jpg) | ![HSL 面板](docs/screenshots/06-hsl.jpg) |
| **人像（Haar 真实检测 + 局部美颜）** | **去雾（暗通道先验）** |
| ![人像](docs/screenshots/07-portrait.jpg) | ![去雾](docs/screenshots/08-dehaze.jpg) |

## 运行

需要 Node `^20.19.0 || >=22.12.0`（Vite 8 的要求，推荐 Node 22/24）、Python 3.10+；
包管理器使用 pnpm 11.28.5（通过 corepack 启用）。

### Windows：双击脚本（推荐）

- **一键启动**：双击 `scripts\start-all.bat`，会自动打开两个黑色窗口（后端 8000、前端 5273）并在几秒后打开浏览器。
- 也可以分开启动：`scripts\start-backend.bat`、`scripts\start-frontend.bat`。
- 第一次运行会自动创建 `.venv` 虚拟环境并安装依赖（需要联网，可能要等一两分钟）。
- **停止服务**：关闭那两个黑色窗口（或按 Ctrl+C）。

### 手动启动（两个终端）

```bat
REM 首次安装（在仓库根目录）
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
corepack enable
corepack pnpm install --frozen-lockfile

REM 终端 1：后端（在仓库根目录）
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

REM 终端 2：前端（在仓库根目录）
corepack pnpm dev
```

Git Bash / macOS / Linux 也可以直接运行 `bash scripts/dev.sh`。

启动后打开 <http://127.0.0.1:5273/>，在登录页注册一个本地账号即可使用。

首次打开会先看到登录/注册页（用户名 3–32 位字母/数字/下划线，密码 8–128 位）。
本地账号库默认在 `backend/data/photolab.db`（已 gitignore）；想重置本地账号，停掉后端后删除该文件即可。
如果只起了前端，会停在登录页（后端未连接，无法注册/登录）。

### Docker（可选，一条命令）

需要先启动 Docker Desktop。然后在仓库根目录执行：

```bash
docker compose up --build -d
```

- 打开 <http://localhost:8888/>（Nginx 托管前端并反代 `/api` 到后端容器；本机 8080 端口被系统保留，所以用 8888）
- 接口文档：<http://localhost:8000/docs>
- 停止并清理容器：`docker compose down`
- 首次构建会下载基础镜像并安装依赖，需要几分钟；之后启动很快。
- 同样需要先在登录页注册账号；开发 compose 没有挂载账号数据卷，`docker compose down` 后本地账号会丢失。

容器里后端使用 `python:3.12-slim`，并安装了 `fonts-wqy-zenhei` 供水印/文字渲染中文。

Vite 已配置 `/api` → `127.0.0.1:8000` 代理，无需额外跨域配置。后端接口文档在 <http://127.0.0.1:8000/docs>。

## 功能规划

| 分类 | 功能 | 状态 |
| --- | --- | --- |
| 构图 | 自由裁剪（拖拽选区 + 8 手柄应用）、比例裁剪、90° 旋转、水平/垂直翻转 | ✅ 后端实现 |
| 调节 | 光感（γ 校正）、曝光、亮度、对比度、高光、阴影、饱和度、鲜艳度 | ✅ 后端实现 |
| 均衡 | 直方图均衡化、CLAHE（分块 + 裁剪 + 插值） | ✅ 后端实现 |
| 曲线 | RGB / R / G / B 四通道，单调三次插值生成 256 级 LUT | ✅ 后端实现 |
| HSL | 8 个色相区间分别调整色相 / 饱和度 / 明度 | ✅ 后端实现 |
| 色调 | 色温、色调、7 组预设滤镜 | ✅ 后端实现 |
| 细节 | 锐化（USM）、降噪平滑（导向滤波）、清晰度 | ✅ 后端实现 |
| 文字 | 文字图层、字号、颜色、透明度、九宫格定位 | ✅ 后端实现（写进像素） |
| 高级 | 去雾（暗通道先验）、可见水印 | ✅ 后端实现 |
| 人像 | 人脸检测、仅人脸区域磨皮 / 美白 / 瘦脸 | ✅ 后端实现（Haar 真实检测） |
| 通用 | 撤销 / 重做、按住对比原图、缩放、导出 | ✅ 导出走后端全分辨率 |
| 账号 | 注册 / 登录 / 退出、会话 Cookie、图片与渲染按用户隔离、限流与上传配额 | ✅ 已上线 |

## 账号与权限

- 除 `GET /api/v1/health` 外，业务接口都需要登录；图片、渲染结果、导出、人脸检测按当前用户校验归属，访问他人资源返回 404。
- 默认限流：注册 5 次/小时/IP；登录 30 次/10 分钟/IP；登录失败 5 次/5 分钟/(IP+用户名)，成功登录清除失败计数。
- 上传配额：每用户未过期图片 50 张 / 300 MiB；上传图片 6 小时过期，且不持久化（容器重建 / `docker compose down` 后清空）。
- 账号与会话存 SQLite；生产通过 `PHOTOLAB_COOKIE_SECURE=1` 开启 Secure Cookie，本地 HTTP 开发默认关闭。
- 常用环境变量：`PHOTOLAB_DB_PATH`、`PHOTOLAB_COOKIE_SECURE`、`PHOTOLAB_SESSION_DAYS`、`PHOTOLAB_RATE_LIMIT_DISABLED`、`PHOTOLAB_CORS_ORIGINS`。

## 测试

```powershell
.venv\Scripts\python.exe -m pytest -q   # 142 passed
corepack pnpm build                     # 前端构建
```

后端测试覆盖十大算法阶段、接口链（上传→渲染→取图→导出→304）、认证/会话、限流、归属、上传配额、过期清理与光感；前端没有自动化测试框架，改动后用浏览器走一遍登录/退出和编辑器主流程。

## 技术栈

- **前端**：Vue 3（`<script setup>`）+ TypeScript + Vite + Pinia
- **后端**：FastAPI + numpy / OpenCV（仅做编解码与缩放）+ Pillow（EXIF 方向归一）
- **账号**：SQLite + `argon2-cffi`（Argon2id）、服务端 Session Cookie、进程内限流

选择「像素运算放后端」的原因：算法只有一份实现，报告里的公式、数据与答辩演示能对得上；
前端只传操作栈（JSON），天然满足前后端分离。

## 目录结构

```
photo-editor/
├── backend/                 # FastAPI 像素管线 + 账号体系
│   ├── app/
│   │   ├── auth.py / db.py / rate_limit.py / dependencies.py
│   │   ├── routers/         # auth / images / render / faces
│   │   ├── algorithms/
│   │   └── pipeline/
│   └── tests/               # 142 个 pytest（算法、接口、认证、限流、归属、配额、光感）
├── public/samples/          # 演示用素材
├── src/
│   ├── components/          # 布局组件 + 登录/注册页 + 自由裁剪覆盖层
│   │   ├── controls/        # 通用控件（滑杆、开关）
│   │   └── panels/          # 九类参数面板
│   ├── data/presets.ts      # 工具定义、滤镜、曲线预设、色相区间
│   ├── stores/editor.ts     # Pinia：操作栈、裁剪草稿、撤销重做、LUT、会话重置
│   ├── stores/auth.ts       # 登录态与 401 处理
│   ├── api/client.ts        # 后端接口封装（含 401 回调与认证接口）
│   ├── utils/crop.ts        # 裁剪矩形合成
│   ├── utils/               # 曲线插值、直方图统计
│   ├── styles/main.css      # 主题变量与基础控件样式
│   └── App.vue              # 登录门（AuthScreen / EditorShell）
├── docs/                    # design / learning-guide / superpowers 设计计划 / screenshots
├── Dockerfile / nginx.conf / docker-compose.yml
└── vite.config.ts
```

前端端口固定为 `5273`（本机的 `5173` 被系统保留，监听会报 `EACCES`）；生产构建用 `corepack pnpm build`。

## 设计要点

1. **操作栈**：所有编辑动作都写在 `stores/editor.ts` 的 `ops` 对象里，后端拿到它就是一条可以按序执行的管线。
2. **色调曲线**：控制点经 Fritsch–Carlson 单调三次 Hermite 插值生成 256 项 LUT，
   再通过 SVG `feComponentTransfer` 应用到图像——保证映射单调、不过冲，也不会产生色带。
3. **直方图**：对图像做 320px 降采样后统计 RGB 三通道，Y 轴用平方根压缩，暗部细节可见。
4. **撤销 / 重做**：以 350ms 防抖保存操作栈快照，最多保留 80 步。
5. **人脸只做人脸**：检测框 → 椭圆掩膜 → 只在掩膜内做平滑与提亮，掩膜外像素保持不变。
6. **参数输入**：每个滑杆都带 `−` / `+` 步进按钮，中间数字可直接点击输入（回车确认、Esc 取消、
   双击标签归零）；步进使用本地镜像值，连续快速点击也能正确累加。
7. **光感**：用 γ 校正只抬/压中间调（`gamma = 2^(light/100 × 0.7)`），黑白端点不变；本地模拟的 256 级 LUT 使用同一公式。
8. **自由裁剪**：选区用归一化矩形保存；应用时按「已有 rect → 比例中心裁剪 → 选区」合成为原图坐标，与后端阶段顺序一致，预览与导出一致。

## 素材来源

`public/samples/` 中的五张图片（人像、群像、雾天道路、海边栈道、沙滩）由小组成员拍摄并授权使用，
分别用于演示人脸美颜、多主体场景、去雾与常规调色。

## 分支与提交规范

- 分支：`main` 为主干，功能开发走 `feat/xxx`，修复走 `fix/xxx`，每个分支通过 PR 合并。
- 提交：采用 [Conventional Commits](https://www.conventionalcommits.org/)，
  例如 `feat(editor): 增加曲线预设`、`fix(api): 修正导出时的 EXIF 方向`。
