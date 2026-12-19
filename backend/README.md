# PhotoLab 后端

FastAPI + numpy 像素管线，已实现十个阶段：
**geometry → equalize → tone → curve → color → hsl → dehaze → filter → portrait → overlay**。
同时包含用户名/密码账号体系、SQLite 会话、按用户归属校验、限流与上传配额。

## 运行

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

启动后：

- 接口文档（Swagger）：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/v1/health>
- 首次使用需在前端登录页注册账号；除健康检查外接口都需要登录 Cookie，访问他人的 imageId/renderId 返回 404。

前端在仓库根目录执行 `corepack pnpm dev`，Vite 会把 `/api` 代理到 8000 端口，无需额外配置 CORS。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/auth/register` | 注册并自动登录（用户名 3–32 位字母/数字/下划线，密码 8–128 位） |
| POST | `/api/v1/auth/login` | 登录（服务端 Session Cookie） |
| POST | `/api/v1/auth/logout` | 退出（无会话也返回 204） |
| GET | `/api/v1/auth/me` | 当前用户 |
| POST | `/api/v1/images` | 上传图片（multipart），需登录，受用户配额限制 |
| POST | `/api/v1/render` | 按操作栈渲染预览，需登录且只能访问自己的 imageId |
| GET | `/api/v1/renders/{id}` | 取渲染结果字节（`Cache-Control: private, no-store`，带 ETag/304），需登录且归属 |
| POST | `/api/v1/export` | 全分辨率导出（`Cache-Control: no-store`），需登录且归属 |
| POST | `/api/v1/faces/detect` | Haar 人脸检测（归一化框），需登录且归属 |
| GET | `/api/v1/cache/stats` | 节点缓存命中统计（调试用，需登录） |
| GET | `/api/v1/health` | 健康检查（公开） |

错误体一般为 `{ "code": "...", "message": "..." }`（FastAPI 参数校验 422 仍是默认 `detail` 数组）。

## 结构

```
app/
├── main.py              # 入口、lifespan（DB 初始化 + 周期清理）、CORS、统一错误体
├── config.py            # 上限、缓存、DB 路径、Cookie/限流/配额等环境变量
├── db.py                # SQLite 短连接、users/sessions 建表、过期会话清理
├── auth.py              # 用户名/密码规则、Argon2id、Session token（DB 存 sha256）
├── rate_limit.py        # 进程内滑动窗口限流器（哈希 key、硬容量上限）
├── dependencies.py      # get_current_user / get_client_ip / require_same_origin
├── schemas.py           # 与前端共享的 ops 契约（Pydantic）
├── storage.py           # 上传图片记录/目录、配额、渲染结果缓存（按 owner 隔离）
├── algorithms/
│   ├── codec.py         # 解码/编码/缩放（走 np.fromfile，兼容中文路径）
│   ├── curve.py         # Fritsch–Carlson 单调三次插值 → LUT
│   ├── colorspace.py    # RGB ⇄ HSV（纯 numpy）
│   ├── dehaze.py        # 暗通道先验 + 引导滤波
│   ├── beauty.py        # 局部美颜（掩膜 + 导向滤波 + 瘦脸 warp）
│   ├── overlay.py       # 水印与文字（Pillow 写像素）
│   ├── face.py          # Haar 级联人脸检测
│   ├── equalize.py      # 全局 HE 与自实现 CLAHE
│   ├── filters.py       # 高斯、盒式（积分图）、USM、导向滤波
│   └── histogram.py     # 直方图与统计量
├── pipeline/
│   ├── engine.py        # 阶段调度 + 级联前缀哈希缓存
│   ├── cache.py         # 按字节淘汰的 LRU
│   └── stages/          # 十个阶段各一个文件
└── routers/             # auth / images / render / faces
```

## 设计要点

1. **级联前缀哈希缓存**：第 k 个阶段的 key 包含前面所有阶段的哈希，改后面不会让前面失效。
   滑动同一个滑块时，前面阶段全部命中，只重算当前阶段。
2. **内部 float32**：所有中间结果都在 `[0,1]` 浮点域，最后一步才转 uint8，避免截断累积。
3. **恒等通道跳过**：曲线只对真正被修改的通道查表，其余通道保持浮点精度。
4. **中文路径**：Windows 上 `cv2.imread` 不支持非 ASCII 路径，统一用 `np.fromfile + cv2.imdecode`。
5. **账号与安全**：Argon2id 哈希密码；SQLite 保存用户与 Session（只存 token 的 sha256）；HttpOnly/Secure/SameSite=Lax Cookie；图片/渲染按 owner 隔离；进程内限流（注册/登录/失败）与每用户上传配额。
6. **光感与自由裁剪**：光感为 tone 阶段的 γ 校正（`light ∈ [-100,100]`，γ = 2^(light/100 × 0.7)）；裁剪 rect 为归一化 `[x,y,w,h]`，顺序 rotate/flip → rect → ratio。

## 测试

```bash
cd backend
python -m pytest -q
```

142 个用例覆盖：曲线单调性、点运算边界（含光感 γ 校正）、几何变换方向、HSV 往返可逆性、
CLAHE 块边界连续性、HSL 区间平滑加权、导向滤波保边、去雾对比度恢复、**掩膜外像素逐位不变**、
水印位置与自适应透明度、导出图片里能检测到水印/文字像素、级联缓存行为、接口冒烟
（上传→渲染→取图→导出→304）、认证/会话、限流、资源归属、上传配额、过期清理等。
测试通过 `tests/conftest.py` 使用临时 SQLite 库并关闭限流。
