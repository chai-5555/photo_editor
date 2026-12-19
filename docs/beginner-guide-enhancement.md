# PhotoLab 零基础接手教学：图像增强、滤波、去雾与图像合成

> **适合谁**：完全没学过数字信号处理、图像处理、摄影，连“像素”“直方图”“卷积”都没听过，但马上要接手 PhotoLab 中“图像增强、滤波、去雾与图像合成”这几块的人。
>
> **对应分工**：曲线调整、直方图均衡、色温、色调、锐化、平滑、文字、图像去雾、可见水印（共 9 项）。
>
> **代码版本**：`main` 分支提交 `bdc6450`（2026-12-16 版本）。**本文所有行号都以这个版本为准**；以后代码变了，行号可能漂移，请用函数名/文件名搜索。
>
> **怎么用这份文档**：不要从第一页硬啃到最后一页。建议路线是：
> 0）先把项目跑起来（第 0 章）→ 1）补齐“像素/颜色/滤波”常识（第 1 章）→ 2）按第 3～10 章逐项对照代码 → 3）用第 11 章做实验和调试 → 4）用第 12～13 章查术语、做自测。
>
> **关于代码摘录**：本文每一段**项目源码摘录**都写明了来自哪个文件、第几行。对应写法是 `路径:起始行-结束行`，例如 `backend/app/algorithms/curve.py:79-89`。打开仓库里那个文件，对照行号就能看到原文。为了让零基础读者看懂，摘录可能会省略无关行，并用 `……` 标出。没有标注路径/行号的代码块是命令、公式、JSON 或流程示意，不是源码摘录。

---

## 目录

- [第 0 章 先把它跑起来，知道东西在哪](#第-0-章-先把它跑起来知道东西在哪)
- [第 1 章 零基础概念补课](#第-1-章-零基础概念补课)
- [第 2 章 你的 9 项功能总地图](#第-2-章-你的-9-项功能总地图)
- [第 3 章 曲线调整](#第-3-章-曲线调整)
- [第 4 章 直方图均衡（全局 HE + CLAHE）](#第-4-章-直方图均衡全局-he--clahe)
- [第 5 章 色温与色调](#第-5-章-色温与色调)
- [第 6 章 锐化](#第-6-章-锐化)
- [第 7 章 平滑（降噪）](#第-7-章-平滑降噪)
- [第 8 章 文字](#第-8-章-文字)
- [第 9 章 图像去雾](#第-9-章-图像去雾)
- [第 10 章 可见水印](#第-10-章-可见水印)
- [第 11 章 测试、调试与做实验](#第-11-章-测试调试与做实验)
- [第 12 章 术语表](#第-12-章-术语表)
- [第 13 章 自测题与接手检查清单](#第-13-章-自测题与接手检查清单)
- [附录 A 你的 9 项功能与文件/测试对照](#附录-a-你的-9-项功能与文件测试对照)

---

## 第 0 章 先把它跑起来，知道东西在哪

### 0.1 一句话看懂 PhotoLab

PhotoLab 是一个“网页修图工具”：你用浏览器打开它，上传一张照片，右边拖滑杆、左边看效果，最后可以导出图片。它的特别之处是：**真正处理像素的代码不在浏览器里，而在 Python 后端**。

- **前端（浏览器里）**：Vue 3 + TypeScript，负责界面；你拖滑杆时，它把参数整理成一个叫 `ops` 的“操作清单”（JSON）。
- **后端（Python）**：FastAPI + numpy，拿到原图和 `ops`，按固定顺序把 10 个处理阶段跑一遍，得到一张新图，再编码成 JPEG/PNG 返回给浏览器。
- **预览与导出共用同一条后端管线**：所以“预览看到的样子”和“导出的样子”应当一致。

你可以把整个系统想成一条流水线：

```
原图（上传保存在服务器临时目录）
  → 解码成数字矩阵
  → 预览时缩到长边最多 1024 像素
  → 依次执行 10 个处理阶段（只执行你用到的阶段）
  → 编码成 JPEG 给网页预览 / 编码成 PNG、JPEG、WEBP 导出
```

### 0.2 第一次本地启动

仓库根目录先确认 Node 与 Python 环境（细节见 `README.md`）：

```powershell
# 在仓库根目录（photo-editor）打开 PowerShell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
corepack enable
corepack pnpm install --frozen-lockfile
```

开两个终端：

```powershell
# 终端 1：后端
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 终端 2：前端（在仓库根目录）
corepack pnpm dev
```

然后在浏览器打开 <http://127.0.0.1:5273/>。第一次会看到登录/注册页：**先注册一个本地账号**（用户名 3–32 位字母/数字/下划线，密码 8–128 位），注册成功会自动进入编辑器。本地账号数据库默认在 `backend/data/photolab.db`（不影响你的算法实验；想清空本地账号，停掉后端后删掉这个文件即可）。

跑测试和构建：

```powershell
# 在仓库根目录
.venv\Scripts\python.exe -m pytest -q    # 应看到 142 passed（以你运行时为准）
corepack pnpm build                      # 应看到 ✓ built in ...
```

> 注意：`/docs`、`/openapi.json` 有些环境下只在本机可看；本地开发没有问题。你负责的 9 个项目都不涉及账号权限本身，但后端接口默认需要登录，测试里已经自动帮你处理了。

### 0.3 你的 9 项在界面的哪里

左边竖排工具（`src/data/presets.ts` 定义）对应右边不同的面板：

| 你的功能 | 点击左侧 | 右侧面板里的控件 | 前端文件 |
|---|---|---|---|
| 曲线调整 | **曲线** | RGB/R/G/B 切换、曲线控制点、预设曲线 | `src/components/panels/CurvePanel.vue` |
| 直方图均衡 | **调节** | 直方图下方「直方图均衡」：自动均衡、强度、CLAHE、裁剪系数 | `src/components/panels/AdjustPanel.vue` |
| 色温、色调 | **色调** | 白平衡：色温、色调 | `src/components/panels/ColorPanel.vue` |
| 锐化、平滑 | **细节** | 锐化、降噪/平滑、清晰度 | `src/components/panels/DetailPanel.vue` |
| 文字 | **文字** | 文字图层开关、内容、字号、不透明度、颜色、位置 | `src/components/panels/TextPanel.vue` |
| 去雾、可见水印 | **高级** | 去雾强度；可见水印开关、文字、不透明度、位置 | `src/components/panels/AdvancedPanel.vue` |

### 0.4 拖一下滑杆，后端发生了什么

这一节是**最重要**的整体流程。看懂它，你以后改任何功能都知道该去哪里。

#### 1）前端把参数存进 `ops`

`src/stores/editor.ts:30-58` 定义了所有滑杆的初始值（节选）：

> 摘自 `src/stores/editor.ts:42-57`（commit bdc6450）

```ts
    color: { temperature: 0, tint: 0, filterId: 'none', filterStrength: 70 },
    equalize: { enabled: false, strength: 45, clahe: false, clipLimit: 2 },
    detail: { sharpen: 0, denoise: 0, clarity: 0 },
    crop: { ratio: 'free', rotate: 0, flipH: false, flipV: false },
    hsl: { range: 'orange', hue: zero(), saturation: zero(), luminance: zero() },
    portrait: { detected: false, smooth: 0, whiten: 0, slim: 0, showBox: true },
    text: { enabled: false, content: 'PhotoLab', size: 48, color: '#ffffff', opacity: 90, position: 'br' },
    advanced: {
      dehaze: 0,
      watermark: { enabled: false, text: 'PhotoLab · 数字信号与图像处理实践', opacity: 18, position: 'br' },
      faceBox: null,
    },
    curve: {
      channel: 'rgb',
      points: { rgb: identityPoints(), r: identityPoints(), g: identityPoints(), b: identityPoints() },
    },
```

每个 Vue 面板通过 `v-model="store.ops.xxx.yyy"` 直接修改这里的字段，比如：

> 摘自 `src/components/panels/AdvancedPanel.vue:17`（commit bdc6450）

```html
      <SliderRow v-model="store.ops.advanced.dehaze" label="去雾强度" :min="0" :max="100" />
```

#### 2）前端把 `ops` 发给后端

`src/stores/editor.ts:445-465` 的 `requestRender` 负责向后端请求预览图（节选）：

> 摘自 `src/stores/editor.ts:445-465`（commit bdc6450）

```ts
  async function requestRender() {
    if (!backend.enabled) return
    const token = ++renderToken
    try {
      const imageId = await ensureImageId()
      if (token !== renderToken) return
      backend.status = 'rendering'
      const result = await api.render({ imageId, ops: plainOps(), maxSize: 1024, quality: 82 })
      if (token !== renderToken) return

      backend.renderUrl = result.url
      backend.width = result.width
      backend.height = result.height
      backend.timeMs = result.renderTimeMs
      backend.fromCache = result.fromCache
      backend.applied = result.appliedStages
      backend.error = ''
      backend.status = 'ready'

      const peak = Math.max(1, ...result.histogram.r, ...result.histogram.g, ...result.histogram.b)
      histogram.value = { ...result.histogram, peak }
    } catch (error) {
```

（这里 `token` 是为了防止“旧请求比新请求晚回来”把新结果覆盖掉；`ensureImageId()` 会在第一次渲染时把图片上传给后端。）

后端接口收到的是类似这样的 JSON（测试里的例子）：

> 摘自 `backend/tests/test_api.py:57-68`（commit bdc6450）

```python
def test_render_and_fetch(client, image_bytes):
    meta = upload(client, image_bytes)

    resp = client.post(
        "/api/v1/render",
        json={
            "imageId": meta["imageId"],
            "ops": {"basic": {"brightness": 40, "contrast": 20}},
            "maxSize": 256,
            "quality": 80,
        },
    )
```

后端的渲染接口在 `backend/app/routers/render.py:28-61`。核心几行是：

> 摘自 `backend/app/routers/render.py:39-47`（commit bdc6450）

```python
    img = codec.decode_file(record.source)
    max_size = _clamp(req.maxSize or PREVIEW_MAX_SIZE, 256, PREVIEW_MAX_SIZE_LIMIT)
    img = codec.resize_long_edge(img, max_size)

    out, applied, from_cache = engine.run(img, req.ops, req.imageId, CACHE)

    quality = _clamp(req.quality or PREVIEW_QUALITY, 40, 100)
    payload, media_type = codec.encode(out, "jpeg", quality)
    render_id = RENDERS.put(payload, media_type, user["id"])
```

导出接口 `backend/app/routers/render.py:89-105` 用的是**全尺寸原图**，并且不走缓存：

> 摘自 `backend/app/routers/render.py:98-105`（commit bdc6450）

```python
    started = time.perf_counter()
    img = codec.decode_file(record.source)
    if req.options.maxSize:
        img = codec.resize_long_edge(img, _clamp(req.options.maxSize, 256, 12000))

    out, _, _ = engine.run(img, req.ops, req.imageId, cache=None)
    fmt = (req.options.format or "jpeg").lower()
    payload, media_type = codec.encode(out, fmt, _clamp(req.options.quality, 40, 100))
```

> **为什么预览和导出会一致？**
> 两边都调用同一个 `engine.run(...)`，用的是同一份 `ops`；只是预览图先缩小到 1024 长边，导出用原图分辨率。所以算法必须保证“随分辨率缩放后效果一致”（例如水印字号按长边比例缩放，就是这个原因）。

#### 3）后端的 10 个阶段顺序固定

> 摘自 `backend/app/pipeline/engine.py:27-40`（commit bdc6450）

```python
# 顺序即语义，不可交换（详见 docs/design.md 3.3）：
# 几何 → 均衡 → 点运算 → 曲线 → 色彩 → HSL → 去雾 → 细节 → 人像 → 合成
STAGES = [
    geometry.STAGE,
    equalize.STAGE,
    tone.STAGE,
    curve.STAGE,
    color.STAGE,
    hsl.STAGE,
    dehaze.STAGE,
    filter_stage.STAGE,
    portrait.STAGE,
    overlay.STAGE,
]
```

每个阶段都是一个字典 `{name, active, signature, apply}`：

- `active(ops)`：这次有没有用到这个阶段？没用到的阶段直接跳过；
- `signature(ops)`：把该阶段参数变成字符串，用于缓存 key；
- `apply(img, ops)`：真正做像素处理。

调度逻辑在 `backend/app/pipeline/engine.py:47-76`：只有 `active` 为真的阶段才会进入 `applied` 列表并执行；所以接口返回的 `appliedStages` 可以帮你确认“我的功能到底有没有跑到”。

**你的 9 项分别在这几个阶段里：**

| 你的功能 | 后端阶段名 | 阶段文件 | 算法文件 |
|---|---|---|---|
| 曲线调整 | `curve` | `backend/app/pipeline/stages/curve.py` | `backend/app/algorithms/curve.py` |
| 直方图均衡 | `equalize` | `backend/app/pipeline/stages/equalize.py` | `backend/app/algorithms/equalize.py` |
| 色温、色调 | `color` | `backend/app/pipeline/stages/color.py` | 直接写在阶段文件里 |
| 锐化、平滑 | `filter` | `backend/app/pipeline/stages/filter.py` | `backend/app/algorithms/filters.py` |
| 文字 | `overlay` | `backend/app/pipeline/stages/overlay.py` | `backend/app/algorithms/overlay.py` |
| 去雾 | `dehaze` | `backend/app/pipeline/stages/dehaze.py` | `backend/app/algorithms/dehaze.py` |
| 可见水印 | `overlay` | `backend/app/pipeline/stages/overlay.py` | `backend/app/algorithms/overlay.py` |

#### 4）前端的 `ops` 和后端 `Ops` 是一一对应的

前端类型在 `src/types/index.ts`，后端模型在 `backend/app/schemas.py`；两边字段名要一致。比如你的几个参数（节选）：

> 摘自 `backend/app/schemas.py:44-57`（commit bdc6450）

```python
class CurveOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    channel: str = "rgb"
    points: dict[str, list[CurvePoint]] = Field(default_factory=dict)


class EqualizeOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    strength: int = 0
    clahe: bool = False
    clipLimit: float = 2.0
```

> 摘自 `backend/app/schemas.py:78-100`（commit bdc6450）

```python
class DetailOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sharpen: int = 0
    denoise: int = 0
    clarity: int = 0


class WatermarkOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    text: str = "PhotoLab"
    opacity: int = 18
    position: str = "br"


class AdvancedOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    dehaze: int = 0
    watermark: WatermarkOps = Field(default_factory=WatermarkOps)
    faceBox: dict[str, float] | None = None
```

> **给零基础的提醒**：`extra="ignore"` 的意思是前端多传了别的字段不会报错；所以你在前端加字段后，后端如果没加对应字段，不会 422，但后端也不会用到它——一定要两边都加并写测试。

#### 5）缓存让你拖滑杆不卡

`backend/app/pipeline/engine.py:58-74` 会给每个阶段算一个 key：`图片 id + 前面所有阶段的哈希 + 当前阶段名 + 当前阶段参数`。只改后面阶段时，前面已经算过的阶段可以直接命中缓存（`NodeCache` 在 `backend/app/pipeline/cache.py`，按字节数做 LRU 淘汰）。

> **接手时要知道**：如果你新增/修改了某个算法的参数，`signature()` 一定要把新参数包含进去，否则缓存会错误命中旧结果。现有阶段的 `signature` 基本用 `model_dump_json()` 自动包含全部字段；`dehaze` 的手写签名也要同步改。

### 0.5 建议的读代码顺序

如果你是第一次接手，请按这个顺序打开文件，不要一上来跳进公式：

1. `backend/app/algorithms/codec.py`（图像怎么变成数字、怎么变回图片）
2. `backend/app/routers/render.py`（一次预览/导出请求怎么走）
3. `backend/app/pipeline/engine.py`（阶段调度与缓存）
4. `backend/app/schemas.py`（参数长什么样）
5. 你的 9 个功能对应的 `stages/*.py`（先看阶段怎么接头）
6. 对应的 `algorithms/*.py`（再看算法本体）
7. 对应 `backend/tests/test_*.py`（看测试怎么验证）
8. 最后再看 `src/components/panels/*.vue` 和 `src/stores/editor.ts`（前端只是把滑杆接到 ops 上）

---

## 第 1 章 零基础概念补课

这一章只讲你后面会用到的概念。每个概念都尽量用生活化比喻，并附上项目里的真实代码。

### 1.1 像素、矩阵、通道

**像素**：屏幕上一个最小的点。把照片放大很多倍，会看到由无数小方块组成的网格，每个小方块就是一个像素。

**矩阵**：一张图可以用一个“数字表格”表示。比如一张宽 1200、高 800 的彩色图，就是 800 行 × 1200 列，每个格子里有 3 个数字（红 R、绿 G、蓝 B）。在 numpy 里数值形状是 `(800, 1200, 3)`。

> 摘自 `backend/app/algorithms/codec.py:11-18`（commit bdc6450）

```python
def decode_bytes(data: bytes) -> np.ndarray:
    """bytes -> float32 RGB，范围 [0, 1]，形状 HxWx3。"""
    buf = np.frombuffer(data, dtype=np.uint8)
    bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("图像解码失败")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return (rgb.astype(np.float32) / 255.0)
```

这几行做了三件重要的事：

1. `cv2.imdecode` 把压缩文件（JPEG/PNG/WEBP）解成像素数组；
2. OpenCV 默认顺序是 **BGR**，这里用 `cv2.cvtColor(..., COLOR_BGR2RGB)` 换成人类习惯的 **RGB**；
3. `rgb.astype(np.float32) / 255.0` 把 0～255 的整数变成 **0.0～1.0 的 float32 小数**。

> **记住**：整个后端算法的输入/输出几乎都是 `np.ndarray`，类型 `float32`，形状 `(高, 宽, 3)`，取值范围 `[0.0, 1.0]`。你写任何新算法都要保持这个约定，最后 `np.clip` 到 0～1。

保存回图片时是反过来：

> 摘自 `backend/app/algorithms/codec.py:29-30`（commit bdc6450）

```python
def to_uint8(img: np.ndarray) -> np.ndarray:
    return (np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
```

`+ 0.5` 是为了四舍五入，`clip` 是防止计算溢出到小于 0 或大于 1 的值。

**预览缩放**：预览图不需要全尺寸，长边最多 1024 像素。`codec.resize_long_edge` 用 `cv2.INTER_AREA`（适合缩小的抗锯齿插值）等比缩放：

> 摘自 `backend/app/algorithms/codec.py:55-64`（commit bdc6450）

```python
def resize_long_edge(img: np.ndarray, max_size: int) -> np.ndarray:
    """长边缩放到 max_size，短边等比；用 INTER_AREA 抗锯齿。"""
    h, w = img.shape[:2]
    longest = max(h, w)
    if max_size <= 0 or longest <= max_size:
        return img
    scale = max_size / float(longest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
```

### 1.2 亮度和颜色：RGB、HSV/HSL、亮度公式

**RGB**：红、绿、蓝三盏灯的亮度混合出所有颜色。每个通道 0～1：`[0,0,0]` 是黑，`[1,1,1]` 是白，`[1,0,0]` 是纯红。

**大家说的“亮度”可能是不同东西**，先分清：

- **亮度/明度（人眼感知的亮）**：项目里常用一个加权和来近似人眼对亮度的感觉，绿色权重最大：

> 摘自 `backend/app/pipeline/stages/color.py:22`（commit bdc6450）

```python
LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
```

含义：亮度 ≈ 0.2126×R + 0.7152×G + 0.0722×B。为什么绿色权重最高？人眼对绿光最敏感。

- **HSV / HSL**：描述颜色的另一种方式。  
  - H（Hue 色相）：是什么颜色，0° 红、60° 黄、120° 绿、180° 青、240° 蓝、300° 洋红；
  - S（Saturation 饱和度）：颜色有多“纯”，0 是灰，1 是很鲜艳；
  - V（Value 明度/数值，HSV）或 L（Lightness 亮度，HSL）：有多亮。  
  当前项目 `equalize`/`hsl` 等阶段用的是 **HSV**（`backend/app/algorithms/colorspace.py:6-32` 的 `rgb_to_hsv`）。你的“直方图均衡”只改进 V 通道，这样色相和饱和度不变，避免颜色偏掉。

**摄影里的常用词**（第 5 章会对应到代码）：

| 词 | 白话解释 | 在本项目里的对应 |
|---|---|---|
| 曝光 | 照片整体变亮/变暗（像相机进光量） | `basic.exposure`（不是你的 9 项，但同属调色） |
| 亮度 | 整体明暗 | `basic.brightness` |
| 对比度 | 黑更黑、白更白，明暗差距变大 | `basic.contrast` |
| 饱和度 | 颜色鲜艳程度 | `basic.saturation` |
| 色温 | 画面偏冷（蓝）还是偏暖（橙黄） | `color.temperature` |
| 色调（tint） | 画面偏绿还是偏洋红 | `color.tint` |
| 白平衡 | 让白色物体在白光下看起来是白色，校正整体色偏 | 色温 + 色调的处理 |
| 锐化 | 让边缘更清楚、细节更突出 | `detail.sharpen` |
| 平滑 / 降噪 | 让画面更柔和、减少噪点 | `detail.denoise` |
| 雾/去雾 | 空气中有雾霾，画面发灰、对比度低；去雾把对比度找回来 | `advanced.dehaze` |
| 水印 | 加在照片上的可见文字/标志 | `advanced.watermark` |
| 噪点 | 画面里的随机小颗粒 | 平滑/降噪要处理的对象 |

### 1.3 数字图像处理的两种基本操作

**点操作（point operation）**：每个像素只根据自己原来的值算新值，不看邻居。  
例：曲线、色温/色调增益、曝光、对比度、gamma。它们通常可以写成一张“输入→输出”的查找表（LUT），或一个简单公式。

**邻域操作 / 空间滤波（spatial filter）**：一个像素的新值取决于它周围一圈邻居。  
例：高斯模糊、导向滤波、锐化 USM、CLAHE 的分块均衡、去雾中的引导滤波。它们通常用“卷积 / 窗口 / 积分图”实现。

> 记住这个分类，答辩时能解释“为什么曲线很快、为什么 CLAHE 要分块”。

### 1.4 直方图

**直方图**是把所有像素的亮度（0～255）分成 256 个“桶”，数每个桶里有多少个像素。它告诉你：这张照片整体是偏暗（峰在左边）、偏亮（峰在右边）、还是对比度低（都挤在中间）。

项目里直方图由后端 `histogram.rgb_histogram(out)` 算好返回（`backend/app/routers/render.py:57`），或者后端离线时由前端 `refreshHistogramFrom` 用 `toneFn` 对像素采样算（`src/stores/editor.ts:311-329`）。你的“直方图均衡”就是根据直方图的累积分布，把挤在一起的亮度拉开。

### 1.5 LUT（查找表）

假设有一个滑杆需要把 0～255 每个输入值映射成输出值。你不必每次都算公式：可以先算好一张长度为 256 的表 `lut[0..255]`，以后每个像素直接 `lut[原值]` 查表。这就是 **LUT（Look-Up Table，查找表）**。

> 摘自 `backend/app/algorithms/curve.py:92-99`（commit bdc6450）

```python
def apply_lut(img: np.ndarray, lut: np.ndarray) -> np.ndarray:
    """对 float32 图像按通道施加 LUT（通过 uint8 索引查表）。"""
    idx = to_lut_index(img)
    return lut[idx]


def to_lut_index(img: np.ndarray) -> np.ndarray:
    return (np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
```

你负责的“曲线”就是生成和查 LUT；“颜色映射”部分也可以理解为一种点操作。

### 1.6 卷积、核、高斯模糊、边缘、高频/低频

**卷积**（不用怕这个词）：拿一个小窗口（叫“核”或“kernel”），在图片上从左到右、从上到下移动；每到一个位置，把窗口盖住的像素按权重加权求和，作为新像素。

例如 3×3 的均值核，每个权重都是 1/9，就是“每个像素变成自己和周围 8 个像素的平均值”，画面就变模糊了。

**高斯核**：离中心越远权重越小（像正态分布的钟形曲线），比均值核过渡更自然。项目里：

> 摘自 `backend/app/algorithms/filters.py:9-13`（commit bdc6450）

```python
def gaussian_kernel(sigma: float) -> np.ndarray:
    radius = max(1, int(round(sigma * 3.0)))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    kernel = np.exp(-(x**2) / (2.0 * sigma * sigma))
    return kernel / kernel.sum()
```

`sigma` 越大，模糊范围越大。为了快，项目把二维高斯拆成“先横后竖”两次一维卷积（`_convolve_axis`、`gaussian_blur`，`backend/app/algorithms/filters.py:16-36`）。

**边缘**：图像里颜色/亮度突然变化的地方（比如人脸轮廓、文字笔画）。**高频**：变化快的东西（边缘、细节、噪声）。**低频**：大块的明暗变化（背景）。  
所以：模糊 = 压制高频；锐化 = 增强高频；降噪 = 去掉“不像真实结构的高频”（但希望保留边缘）。

### 1.7 透明度与合成

**Alpha（α/透明度）**：取值 0～1；0 完全透明，1 完全不透明。把前景画到背景上：

```
输出 = 背景 × (1 − α) + 前景 × α
```

项目里文字/水印就是先画在一张透明图层上，再和原图逐像素混合：

> 摘自 `backend/app/algorithms/overlay.py:127-133`（commit bdc6450）

```python
    painted = np.asarray(layer).astype(np.float32) / 255.0
    alpha_map = painted[..., 3:4]
    if float(alpha_map.max()) <= 0.0:
        return img

    blended = img * (1.0 - alpha_map) + painted[..., :3] * alpha_map
    return np.clip(blended, 0.0, 1.0).astype(np.float32)
```

`layer` 是 RGBA 四通道图：前 3 个是颜色，第 4 个是透明度。没有画到文字的地方 alpha=0，`blended` 就等于原图像素——所以“文字/水印之外的像素保持不变”。

---

## 第 2 章 你的 9 项功能总地图

先记住这张表；后面每一章都会展开。

| 你的功能 | 界面位置 | 后端阶段 | 核心算法 | 关键参数（默认值） | 主要测试 |
|---|---|---|---|---|---|
| 曲线调整 | 曲线 | `curve` | Fritsch–Carlson 单调三次插值 + 256 级 LUT | `curve.points`（四通道控制点） | `backend/tests/test_curve.py` |
| 直方图均衡 | 调节 → 直方图均衡 | `equalize` | 全局 HE / CLAHE（8×8 分块 + 裁剪 + 双线性插值） | `enabled=false`, `strength=45`, `clahe=false`, `clipLimit=2` | `backend/tests/test_equalize.py` |
| 色温 | 色调 → 白平衡 | `color` | R/B 增益，并按亮度归一 | `temperature` ∈ [-100,100] | `backend/tests/test_color.py` |
| 色调（tint） | 色调 → 白平衡 | `color` | G 增益（绿 ↔ 洋红） | `tint` ∈ [-100,100] | `backend/tests/test_color.py` |
| 锐化 | 细节 | `filter` | 高斯模糊 + USM 反锐化掩模 | `sharpen` 0..100 | `backend/tests/test_filters.py` |
| 平滑 | 细节 | `filter` | 自导向滤波（保边）+ 按强度混合 | `denoise` 0..100 | `backend/tests/test_filters.py` |
| 文字 | 文字 | `overlay` | Pillow 字体渲染 + RGBA 混合 | `text.enabled`, `content`, `size`, `color`, `opacity`, `position` | `backend/tests/test_overlay.py` |
| 图像去雾 | 高级 | `dehaze` | 暗通道先验 + 引导滤波细化透射率 | `dehaze` 0..100 | `backend/tests/test_dehaze.py` |
| 可见水印 | 高级 | `overlay` | Pillow 文字 + 按落点亮度自适应透明度 | `watermark.enabled`, `text`, `opacity`, `position` | `backend/tests/test_overlay.py` |

> 说明：`filter` 阶段里还有“清晰度 clarity”，它在 `DetailPanel` 里不是你的任务列表中的独立项，但它和锐化/降噪共用同一个算法文件，读代码时会看到，了解即可。`color` 阶段里还有预设滤镜（暖阳、冷艳、胶片等），它们也是参数组合，不属于你必须验收的色温/色调本身，但同一段代码里会出现。
---

## 第 3 章 曲线调整

### 3.1 在网页上怎么用

左侧点 **曲线**，右侧有四页：RGB、R、G、B。横轴是“输入亮度”（0 黑 → 1 白），纵轴是“输出亮度”。初始是一条从左下到右上的直线（输入等于输出，等于没改）。你可以：

- 拖动已有控制点；
- 在空白处点击新增控制点；
- 右键删除控制点；
- 点击预设曲线（如“提亮”“压暗”“S 曲线”等，定义在 `src/data/presets.ts`）；
- 切换 RGB/R/G/B 单独调某个颜色通道；
- 看下方的输入/输出渐变条（`lutGradient`）确认整体映射。

### 3.2 它到底在做什么

曲线本质上是一张 **灰度映射表**：给它一个输入亮度 x，它输出一个新亮度 y。

- 曲线向上拱：中间调整体变亮；
- 曲线向下凹：中间调整体变暗；
- S 曲线：暗部更暗、亮部更亮，对比度变大；
- 只改 R 通道：画面偏红/偏青；只改 B：偏蓝/偏黄。

因为每个输入 0～255 的整数只对应一个输出，所以可以预先算好 256 个值放进 LUT，之后每个像素直接查表。你负责的曲线模块核心就是两件事：**把控制点插值成一条平滑曲线** → **采样成 256 级 LUT**。

### 3.3 为什么不用普通样条插值

普通三次样条在控制点之间可能会“过冲”：比如你明明只把曲线从 (0,0) 拉到 (0.25,0.4)，结果曲线在 0.1 附近先冲到 0.5 再掉下来。亮度映射一旦出现这种上下起伏，照片就会出现色带、反转的脏边。

所以项目用的是 **Fritsch–Carlson 单调三次 Hermite 插值**。不用记名字，只要记住规则：

- 相邻控制点之间的斜率必须同号，曲线不会出现局部倒挂；
- 斜率的平方和超过 9 时自动缩小斜率，防止过冲。

代码在前端 `src/utils/curve.ts:10-73`（与后端 `backend/app/algorithms/curve.py:18-76` 是同一套算法，保证预览与导出一致）。关键两段：

> 摘自 `src/utils/curve.ts:32-54`（commit bdc6450）

```ts
  const m: number[] = new Array(n).fill(0)
  m[0] = d[0]
  m[n - 1] = d[n - 2]
  for (let i = 1; i < n - 1; i++) {
    m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2
  }

  // Fritsch–Carlson 单调性约束
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) {
      m[i] = 0
      m[i + 1] = 0
      continue
    }
    const a = m[i] / d[i]
    const b = m[i + 1] / d[i]
    const s = a * a + b * b
    if (s > 9) {
      const t = 3 / Math.sqrt(s)
      m[i] = t * a * d[i]
      m[i + 1] = t * b * d[i]
    }
  }
```

以及最后用 Hermite 公式算插值点：

> 摘自 `src/utils/curve.ts:67-71`（commit bdc6450）

```ts
    const h00 = 2 * t3 - 3 * t2 + 1
    const h10 = t3 - 2 * t2 + t
    const h01 = -2 * t3 + 3 * t2
    const h11 = t3 - t2
    return h00 * pts[i].y + h10 * h * m[i] + h01 * pts[i + 1].y + h11 * h * m[i + 1]
```

> 你不需要背 Hermite 公式，只要知道它是“用两个端点的值和斜率，算中间平滑过渡”的数学工具。

### 3.4 从控制点到 256 级 LUT

前端：

> 摘自 `src/utils/curve.ts:75-91`（commit bdc6450）

```ts
/** 曲线 + 阴影/高光 → 256 项查找表 */
export function buildLut(
  points: CurvePoint[],
  shadows = 0,
  highlights = 0,
): Uint8ClampedArray {
  const f = buildInterpolator(points)
  const lut = new Uint8ClampedArray(256)
  for (let i = 0; i < 256; i++) {
    const t = i / 255
    let v = f(t)
    v += (shadows / 100) * 0.22 * Math.pow(1 - t, 2)
    v += (highlights / 100) * 0.22 * Math.pow(t, 2)
    lut[i] = Math.round(Math.min(1, Math.max(0, v)) * 255)
  }
  return lut
}
```

后端功能相同：

> 摘自 `backend/app/algorithms/curve.py:79-89`（commit bdc6450）

```python
def build_lut(points: Iterable[Point], shadows: float = 0.0, highlights: float = 0.0) -> np.ndarray:
    """曲线 + 阴影/高光 → float32 LUT，长度 256，取值 [0,1]。"""
    f = Interpolator(points)
    xs = np.arange(256, dtype=np.float64) / 255.0
    y = f(xs)
    if shadows or highlights:
        y = y + (shadows / 100.0) * 0.22 * (1.0 - xs) ** 2
        y = y + (highlights / 100.0) * 0.22 * xs**2
    # 单调保护：插值本身单调，阴影/高光可能引入极小抖动，这里强制非降
    y = np.maximum.accumulate(np.clip(y, 0.0, 1.0))
    return y.astype(np.float32)
```

> **注意 `shadows`/`highlights` 参数**：它们属于“阴影/高光”调节（`tone` 阶段的功能），不在你的 9 项里。前端本地模拟时把它们一起并进 LUT；后端真正运行时，`tone` 阶段另外处理阴影/高光，而曲线阶段只传曲线点。你写报告时不要把它们算成曲线本身的效果。

前端 `src/stores/editor.ts:167-171` 把曲线实时变成 LUT，供 SVG toneFilter 和直方图使用：

> 摘自 `src/stores/editor.ts:168-171`（commit bdc6450）

```ts
  const activeCurve = computed(() => ops.curve.points[ops.curve.channel])
  const lut = computed(() => buildLut(ops.curve.points.rgb, ops.basic.shadows, ops.basic.highlights))
  const lutTable = computed(() => lutToTableValues(lut.value, 32))
  const lutGradient = computed(() => lutToCssGradient(lut.value))
```

### 3.5 后端阶段：先 RGB，再单通道

> 摘自 `backend/app/pipeline/stages/curve.py:30-55`（commit bdc6450）

```python
def build_channel_luts(ops: Ops) -> np.ndarray:
    """返回形状 (3, 256) 的 float32 LUT：先 RGB 再单通道复合。"""
    base = curve_algo.build_lut(_points(ops, "rgb"))
    out = np.empty((3, 256), dtype=np.float32)
    base_idx = np.clip((base * 255.0 + 0.5), 0.0, 255.0).astype(np.intp)

    for idx, key in enumerate(("r", "g", "b")):
        if curve_algo.is_identity(_points(ops, key)):
            out[idx] = base
        else:
            channel = curve_algo.build_lut(_points(ops, key))
            out[idx] = channel[base_idx]
    return out


def apply(img: np.ndarray, ops: Ops) -> np.ndarray:
    luts = build_channel_luts(ops)
    identity = np.arange(256, dtype=np.float32) / 255.0
    out = img.copy()
    for c in range(3):
        # 恒等通道直接跳过，避免多一次 8bit 量化损失
        if np.allclose(luts[c], identity, atol=1e-6):
            continue
        idx = curve_algo.to_lut_index(img[..., c])
        out[..., c] = luts[c][idx]
    return out.astype(np.float32)
```

理解这段代码的三层意思：

1. **先 RGB 曲线，再单通道曲线**：`out[idx] = channel[base_idx]`，也就是对每个输入 i，先查 RGB 曲线的输出 `base[i]`，再用这个结果去查 R/G/B 自己的曲线。写成公式是 `LUT_c = f_c(f_rgb(i))`。
2. **恒等通道跳过**：如果某条曲线没变，就不转换 uint8，避免多一次 8bit 量化误差。
3. **`active` 判断**：`backend/app/pipeline/stages/curve.py:21-23` 只检查四条曲线是否都不是恒等；都没改就跳过整个阶段。

参数定义在 `backend/app/schemas.py:39-48`：控制点 x、y 必须在 0～1；`CurveOps.channel` 记录当前编辑的是哪一页，`points` 保存四个通道各自的点。

前端面板在 `src/components/panels/CurvePanel.vue:34-48`（切换通道和曲线编辑器）：

> 摘自 `src/components/panels/CurvePanel.vue:34-48`（commit bdc6450）

```html
    <div class="tabs">
      <button
        v-for="ch in channels"
        :key="ch.id"
        class="tab"
        :class="{ 'is-active': store.ops.curve.channel === ch.id }"
        @click="store.switchCurveChannel(ch.id)"
      >
        {{ ch.label }}
      </button>
      <span class="spacer" />
      <button class="btn btn-ghost reset" @click="resetChannel">归零</button>
    </div>

    <CurveEditor :points="store.activeCurve" :channel="store.ops.curve.channel" @update="onUpdate" />
```

### 3.6 测试与验收

相关测试在 `backend/tests/test_curve.py`：

- `test_identity_lut_is_identity`（8-11 行）：默认曲线必须等于原值；
- `test_lut_is_monotonic_for_arbitrary_points`（14-22 行）：随机控制点生成的 LUT 必须单调非降；
- `test_endpoints_are_preserved`（25-28 行）：端点可以自定义但要保持；
- `test_s_curve_pushes_contrast`（31-34 行）：S 曲线让暗部更暗、亮部更亮；
- `test_shadows_lift_dark_tones_only`（37-41 行）：阴影只抬暗部；
- `test_apply_lut_matches_manual_indexing`（44-48 行）：LUT 查表正确；
- `test_is_identity`（51-53 行）。

另外 `backend/tests/test_pipeline.py:114-120` 验证了“只改 R 曲线时，G/B 通道不受影响”。

### 3.7 你可以做的实验（写进报告）

1. 选一张灰阶/风景图，分别设置：无曲线、提亮曲线、S 曲线、只改 R 通道；
2. 导出四张图，记录亮度直方图的变化；
3. 在 Python 里调用 `curve.build_lut`，打印几个输入值（0、64、128、192、255）对应的输出，证明单调；
4. 对比“预览截图”和“导出文件”，确认一致；
5. 记录：控制点坐标、LUT 端点、暗部/亮部变化、是否出现色带。

### 3.8 常见坑

- **控制点顺序**：重复 x 会让你自己都看不懂，新增点前先确保 x 不重复；
- **只看曲线不看 LUT**：控制点很漂亮，但最终要经过 256 级量化，报告里可以解释这是 8bit 表示的限制；
- **把阴影/高光算进曲线**：报告里最好分开说明；
- **前后端算法不一致**：前端 `src/utils/curve.ts` 与后端 `backend/app/algorithms/curve.py` 必须同步改；只改一边会出现“离线预览和上线效果不同”。

---

## 第 4 章 直方图均衡（全局 HE + CLAHE）

### 4.1 在网页上怎么用

左侧点 **调节**，面板上半部分是直方图，下面是「直方图均衡」：

- **自动均衡**：勾选后开启；
- **强度**：0～100，和原图按比例混合；
- **CLAHE**：不勾 = 全局直方图均衡（HE）；勾选 = 限制对比度的自适应直方图均衡；
- **裁剪系数**：CLAHE 的 `clipLimit`，1～6，默认 2。

对应前端模板在 `src/components/panels/AdjustPanel.vue:42-61`：

> 摘自 `src/components/panels/AdjustPanel.vue:42-61`（commit bdc6450）

```html
    <div class="group">
      <span class="section-label">直方图均衡</span>
      <ToggleRow v-model="store.ops.equalize.enabled" label="自动均衡" hint="按累积分布重映射亮度" />
      <SliderRow
        v-model="store.ops.equalize.strength"
        label="强度"
        :min="0"
        :max="100"
        :disabled="!store.ops.equalize.enabled"
      />
      <ToggleRow v-model="store.ops.equalize.clahe" label="CLAHE" hint="分块 + 裁剪 + 双线性插值" />
      <SliderRow
        v-model="store.ops.equalize.clipLimit"
        label="裁剪系数"
        :min="1"
        :max="6"
        :step="0.5"
        :disabled="!store.ops.equalize.enabled || !store.ops.equalize.clahe"
      />
    </div>
```

### 4.2 它到底在做什么

**直方图**：横轴 0～255 表示亮度，纵轴表示这个亮度有多少个像素。一张照片如果很灰、很平，直方图会挤在中间一小段；直方图均衡就是把它“摊开”到 0～255 更宽的范围。

**累积分布函数（CDF）**：`cdf[k]` = 亮度 ≤ k 的像素占多少比例。均衡公式的核心是：

```
新亮度 = (cdf[旧亮度] − 最小cdf) / (总数 − 最小cdf) × 255
```

直观理解：原来的亮度排名第 30% 的像素，映射后变成大约 30% 的亮度，于是亮度分布被拉均匀。实际代码在 `backend/app/algorithms/equalize.py:11-28`：

> 摘自 `backend/app/algorithms/equalize.py:11-28`（commit bdc6450）

```python
def hist_lut(values_u8: np.ndarray, clip_limit: float = 0.0) -> np.ndarray:
    """由 uint8 通道统计累积分布并生成 256 级映射表。"""
    hist = np.bincount(values_u8.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    if total <= 0:
        return np.arange(256, dtype=np.float32)

    if clip_limit and clip_limit > 0:
        limit = max(1.0, clip_limit * total / 256.0)
        excess = np.maximum(hist - limit, 0.0).sum()
        hist = np.minimum(hist, limit) + excess / 256.0

    cdf = np.cumsum(hist)
    cdf_min = cdf[0]
    span = total - cdf_min
    if span <= 0:
        return np.arange(256, dtype=np.float32)
    return np.clip((cdf - cdf_min) / span * 255.0, 0.0, 255.0).astype(np.float32)
```

**为什么只对 V 通道做？** 如果直接对 R/G/B 三通道分别均衡，三个通道的变化比例不同，很容易偏色。项目把图转成 HSV，只均衡 V（明度），H/S 保留，再转回 RGB：

> 摘自 `backend/app/pipeline/stages/equalize.py:16-24`（commit bdc6450）

```python
def apply(img, ops: Ops):
    h, s, v = colorspace.rgb_to_hsv(img)
    v2 = equalize_algo.equalize_v(
        v,
        ops.equalize.strength / 100.0,
        ops.equalize.clahe,
        ops.equalize.clipLimit,
    )
    return colorspace.hsv_to_rgb(h, s, v2)
```

**强度**：不是一上来就全部替换，而是和原 V 线性混合：

> 摘自 `backend/app/algorithms/equalize.py:80-89`（commit bdc6450）

```python
def equalize_v(v: np.ndarray, strength: float, use_clahe: bool, clip_limit: float) -> np.ndarray:
    """对 V 通道做均衡，并按 strength 与原图混合。"""
    if strength <= 0:
        return v
    v_u8 = (np.clip(v, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    if use_clahe:
        mapped = clahe_channel(v_u8, clip_limit) / 255.0
    else:
        mapped = hist_lut(v_u8)[v_u8] / 255.0
    return (v + (mapped - v) * np.float32(strength)).astype(np.float32)
```

### 4.3 CLAHE：分块 + 裁剪 + 双线性插值

全局 HE 的问题：如果照片里有大片天空/黑背景，整体均衡会把某些区域弄得太极端、噪声放大。CLAHE 的办法：

1. 把图切成 8×8 块（`TILES = 8`）；
2. 每块单独统计直方图；
3. **裁剪**：单个桶超过 `clipLimit` 的部分被截掉，再把多出来的像素均匀分回所有桶（防止某一块对比度爆掉）；
4. 每块得到一个 256 级 LUT；
5. 每个像素用周围 4 个块中心的 LUT **双线性插值**，这样块与块之间平滑过渡，看不到方块边界。

代码在 `backend/app/algorithms/equalize.py:31-77`。两个关键片段：

> 摘自 `backend/app/algorithms/equalize.py:37-55`（commit bdc6450）

```python
    luts = np.zeros((tiles, tiles, 256), dtype=np.float32)
    for ty in range(tiles):
        y0, y1 = ty * tile_h, min(height, (ty + 1) * tile_h)
        if y0 >= y1:
            continue
        for tx in range(tiles):
            x0, x1 = tx * tile_w, min(width, (tx + 1) * tile_w)
            if x0 >= x1:
                continue
            block = values_u8[y0:y1, x0:x1]
            hist = np.bincount(block.ravel(), minlength=256).astype(np.float64)
            limit = max(1.0, clip_limit * block.size / 256.0)
            excess = np.maximum(hist - limit, 0.0).sum()
            hist = np.minimum(hist, limit) + excess / 256.0
            cdf = np.cumsum(hist)
            span = block.size - cdf[0]
            luts[ty, tx] = (
                np.clip((cdf - cdf[0]) / span * 255.0, 0.0, 255.0) if span > 0 else np.arange(256)
            )
```

> 摘自 `backend/app/algorithms/equalize.py:60-76`（commit bdc6450）

```python
    # 每个像素取最近四个块中心做双线性插值
    ys = np.clip((np.arange(height) + 0.5) / tile_h - 0.5, 0, tiles - 1)
    xs = np.clip((np.arange(width) + 0.5) / tile_w - 0.5, 0, tiles - 1)
    y0 = np.floor(ys).astype(np.intp)
    x0 = np.floor(xs).astype(np.intp)
    y1 = np.minimum(y0 + 1, tiles - 1)
    x1 = np.minimum(x0 + 1, tiles - 1)
    wy = (ys - y0).astype(np.float32)[:, None]
    wx = (xs - x0).astype(np.float32)[None, :]

    v = values_u8
    out = (
        (1 - wy) * (1 - wx) * luts[y0[:, None], x0[None, :], v]
        + (1 - wy) * wx * luts[y0[:, None], x1[None, :], v]
        + wy * (1 - wx) * luts[y1[:, None], x0[None, :], v]
        + wy * wx * luts[y1[:, None], x1[None, :], v]
    )
    return out.astype(np.float32)
```

参数模型在 `backend/app/schemas.py:51-57`：`enabled`、`strength`、`clahe`、`clipLimit`。阶段是否运行由 `backend/app/pipeline/stages/equalize.py:8-9` 判断：`enabled 且 strength > 0`。

### 4.4 测试

`backend/tests/test_equalize.py`：

- `test_equalize_increases_contrast_of_low_contrast_image`（22-28 行）：低对比度图均衡后标准差变大；
- `test_equalize_with_zero_strength_is_noop`（31-35 行）：强度 0 不变；
- `test_strength_controls_effect`（38-43 行）：强度越大，变化越大；
- `test_clahe_keeps_constant_image`（46-50 行）：纯色图不出现 NaN/奇怪结果；
- `test_clahe_tiles_are_interpolated_not_blocky`（53-58 行）：块边界不能跳变；
- `test_clahe_output_range`（61-65 行）：输出仍在 0～255。

### 4.5 你可以做的实验

1. **对比对象**：原图、全局 HE（`clahe=false`）、CLAHE（`clahe=true`）、不同强度 30/45/70/100；
2. **记录指标**：
   - 亮度均值、标准差（对比度常用 std 衡量）；
   - 信息熵 H = −Σ p·log2(p)（直方图越均匀熵越高）；
   - 运行时间（渲染接口返回 `renderTimeMs`，`backend/app/routers/render.py:58`）；
   - 视觉截图（看天空、人脸是否过曝/噪声放大）；
3. **CLAHE 参数对比**：`clipLimit` 1、2、4、6；观察块边界和局部对比；
4. **结论**：全局 HE 提升整体对比度但可能过曝；CLAHE 局部更自然但要调 `clipLimit`。

### 4.6 常见坑

- 把“直方图均衡”理解成“把直方图变平”：实际是让亮度分布更均匀，不是数学意义上的完全平；
- 忘了它只改 V 通道：报告里要说明为什么不会偏色；
- `strength` 默认 45：不是你打开开关就满强度；
- CLAHE 的块边界插值是重点，测试也专门检查了它。

---

## 第 5 章 色温与色调

### 5.1 在网页上怎么用

左侧点 **色调**，最上面「白平衡」：

- **色温**：左冷右暖；
- **色调（tint）**：左绿右洋红。

前端模板在 `src/components/panels/ColorPanel.vue:24-31`：

> 摘自 `src/components/panels/ColorPanel.vue:24-31`（commit bdc6450）

```html
    <div class="group">
      <span class="section-label">白平衡</span>
      <SliderRow v-model="store.ops.color.temperature" label="色温" hint="左冷右暖" />
      <SliderRow v-model="store.ops.color.tint" label="色调" hint="左绿右洋红" />
      <button class="btn eyedropper" @click="store.toast('演示版：白点取样由后端在 LAB 空间完成')">
        自动白平衡（灰世界）
      </button>
    </div>
```

> **注意**：这个“自动白平衡（灰世界）”按钮目前只是弹一条演示提示，并没有真正实现；你的任务是色温、色调两个滑杆，不要把按钮当成已有功能。预设滤镜按钮（暖阳/冷艳等）走的是同一 `color` 阶段的参数组合，也不是你任务表里的独立功能。

### 5.2 生活化理解

- **色温**：想象一张白纸，在太阳快落山时偏黄/橙（暖），在阴天/阴影里偏蓝（冷）。相机/后期里的“色温”滑杆就是让画面整体往暖或往冷偏。
- **色调 tint**：有些荧光灯下照片偏绿，有些灯偏洋红（紫红）。“色调”滑杆就是在绿 ↔ 洋红之间校正。

注意：本项目的色温滑杆范围是 -100～100，**不是真实的开尔文温度**（比如 5600K），它只是一个相对强度；报告里要写清楚“归一化色温参数”。

### 5.3 代码里的白平衡

后端在 `backend/app/pipeline/stages/color.py:43-79`。核心是给 R/G/B 乘不同增益：

> 摘自 `backend/app/pipeline/stages/color.py:56-64`（commit bdc6450）

```python
    # 白平衡：红/蓝反向偏移表示色温，绿/品红表示色调；整体做亮度归一
    if abs(temp) > 1e-6 or abs(tint) > 1e-6:
        r_gain = 1.0 + 0.25 * temp
        b_gain = 1.0 - 0.25 * temp
        g_gain = 1.0 - 0.18 * tint
        luma_gain = float(np.dot(LUMA, [r_gain, g_gain, b_gain]))
        scale = 1.0 / max(luma_gain, 1e-3)
        gains = np.array([r_gain, g_gain, b_gain], dtype=np.float32) * scale
        out = out * gains
```

这段公式怎么读：

- 先把滑杆值除以 100 变成 [-1,1]：`temp = c.temperature / 100.0`（`color.py:48`）；
- **正色温（暖）**：`r_gain` 增大、`b_gain` 减小 → 画面偏红黄；**负色温（冷）**：红降、蓝升；
- **正 tint（洋红）**：`g_gain` 减小 → 绿色更少，画面偏洋红；**负 tint（绿）**：绿更多；
- `luma_gain` 用亮度权重算总亮度变化，再 `scale` 除回去：保证调白平衡后整体亮度不会明显变亮/变暗；
- `out = out * gains` 是逐像素的 RGB 乘法（点操作）；
- 最后 `return np.clip(out, 0.0, 1.0)` 防止超出范围。

`color` 阶段同一个文件里还处理预设滤镜（`backend/app/pipeline/stages/color.py:12-20` 定义了 `PRESETS`，`66-77` 行做饱和度/对比度/黑位调整）；这些参数组合可以帮你理解“滤镜不是魔法，是基础变换拼出来的”，但它们不在你 9 项验收清单里。

参数定义在 `backend/app/schemas.py:60-66`（`temperature`、`tint`、`filterId`、`filterStrength`），前端默认值在 `src/stores/editor.ts:42`。

### 5.4 测试

`backend/tests/test_color.py`：

- `test_warm_temperature_raises_red_and_lowers_blue`（19-23 行）：正色温 R 升、B 降；
- `test_cool_temperature_is_opposite`（26-30 行）：负色温反向；
- `test_tint_shifts_green_magenta`（33-37 行）：正负 tint 的 G 通道不同；
- `test_brightness_is_roughly_preserved`（40-43 行）：调色温后整体亮度大致不变（这是亮度归一的作用）；
- `test_active_flag`（66-70 行）：参数都为 0 时跳过阶段，有参数才激活；
- 另外 46-63 行测试预设滤镜（单色、褪色、强度缩放）。

### 5.5 你可以做的实验

1. 用一张有白墙/白纸的图，色温扫 -100、-50、0、+50、+100，记录 R/G/B 均值、亮度均值；
2. 固定色温 0，色调扫 -100、-50、0、+50、+100，观察 G 通道和画面偏绿/偏洋红；
3. 同时开色温 +50、tint +30，看看叠加效果；
4. 记录：输入参数、输出三通道均值、亮度是否稳定、视觉评价；
5. 也可以和“自动白平衡”按钮对照说明：按钮只是占位，不在已实现功能里，如果要做实验，需要自己实现灰世界算法（可选，不是必须）。

### 5.6 常见坑

- 不要把色温滑杆写成真实 Kelvin；代码里只是相对增益；
- 亮度归一不是可有可无：没有它，画面会整体变亮/变暗，看起来像曝光也变了；
- 色温/色调是**同一阶段**、**同一组增益**，写报告时可以把公式一起写；
- 如果只测纯色图，可能看不出变化，建议用含白墙、灰卡或肤色的照片。

---
## 第 6 章 锐化

### 6.1 在网页上怎么用

左侧点 **细节**，第一组「锐化 · USM」只有一个滑杆：锐化 0～100。面板里还会显示公式 `out = src + amount × (src − GaussianBlur(src))`。

> 摘自 `src/components/panels/DetailPanel.vue:10-14`（commit bdc6450）

```html
    <div class="group">
      <span class="section-label">锐化 · USM</span>
      <SliderRow v-model="store.ops.detail.sharpen" label="锐化" :min="0" :max="100" />
      <p class="algo">out = src + amount × (src − GaussianBlur(src))</p>
    </div>
```

### 6.2 它到底在做什么

把一张照片想象成“平滑的大色块 + 细节 + 边缘”：

- 高斯模糊后，边缘被抹平，得到“没有细节的低频版本”；
- `原图 − 模糊图` 剩下的就是**高频细节**（边缘、纹理、噪声）；
- 把高频细节按比例加回原图：`原图 + amount × 高频`，边缘就变明显了。

这就是 **USM（Unsharp Mask，反锐化掩模）**。它其实来源于胶片时代的“模糊蒙版”暗房技巧，名字里的“反锐化”不是“让图变模糊”，而是“用模糊版本来提取锐利部分”。

### 6.3 项目里的代码

第 1 章已经看过高斯核（`backend/app/algorithms/filters.py:9-13`）和可分离卷积（`16-27`）。USM 本体在 `backend/app/algorithms/filters.py:69-78`：

> 摘自 `backend/app/algorithms/filters.py:69-78`（commit bdc6450）

```python
def unsharp_mask(img: np.ndarray, sigma: float, amount: float, threshold: float = 0.0) -> np.ndarray:
    """USM：原图 + 强度 × 高频分量。"""
    if amount <= 0:
        return img
    low = gaussian_blur(img, sigma)
    high = img - low
    if threshold > 0:
        mask = np.abs(high) > threshold
        high = high * mask
    return np.clip(img + np.float32(amount) * high, 0.0, 1.0).astype(np.float32)
```

三个阶段文件 `backend/app/pipeline/stages/filter.py:18-35` 负责把滑杆值换算成 `sigma` 和 `amount`：

> 摘自 `backend/app/pipeline/stages/filter.py:18-35`（commit bdc6450）

```python
def apply(img: np.ndarray, ops: Ops):
    d = ops.detail
    out = img

    if d.denoise > 0:
        out = filters.denoise(out, d.denoise / 100.0)

    if d.clarity:
        height, width = out.shape[:2]
        radius = max(12, int(min(height, width) * 0.03))
        out = filters.clarity(out, d.clarity / 100.0 * 0.6, radius=radius)

    if d.sharpen > 0:
        sigma = 1.0 + d.sharpen / 100.0 * 1.2
        amount = d.sharpen / 100.0 * 0.9
        out = filters.unsharp_mask(out, sigma=sigma, amount=amount)

    return np.clip(out, 0.0, 1.0).astype(np.float32)
```

注意三件事：

1. **顺序**：先用导向滤波降噪，再做清晰度，最后才锐化（`filter.py:22-33`）。如果先锐化再降噪，噪声会被锐化放大后再抹掉，效果不合理。
2. **滑杆到参数**：滑杆 0～100 → `sigma` 1.0～2.2、`amount` 0～0.9；滑杆越大，模糊半径和加的细节都越大；
3. **清晰度 clarity** 是另一个参数（`DetailPanel` 的第二组滑杆），它用的是大半径盒式滤波减低频（`backend/app/algorithms/filters.py:143-148`），和 USM 锐化不是同一个东西；你的任务清单主要验收“锐化”和“平滑”，clarity 知道即可。

前端/后端参数模型在 `backend/app/schemas.py:78-83`（`sharpen`、`denoise`、`clarity`）。

### 6.4 测试

`backend/tests/test_filters.py`：

- `test_gaussian_blur_edge`（39-44 行）：高斯模糊会把边界渐变，而不是一刀切；
- `test_unsharp_increases_edge_contrast`（47-53 行）：构造一条 0.4/0.6 的竖直边缘，锐化后暗侧更暗、亮侧更亮；
- `test_clarity_adds_local_contrast`（80-87 行）：清晰度在边缘两侧形成局部对比。

### 6.5 你可以做的实验

1. 准备一张有清晰边缘的图（文字截图、棋盘格，或 `public/samples/` 里的建筑/人物）；
2. 锐化滑杆取 0、30、60、100，导出四张图；
3. 观察/记录：
   - 边缘是否更清楚；
   - 边缘两侧是否出现亮边/暗边（**光晕 halo**）；
   - 平坦区域（天空/皮肤）噪点是否被放大；
   - 运行时间；
4. 如果要给指标：可以取边缘附近一行像素的亮度剖面，比较最大/最小差值，或者算整图梯度绝对值均值；注意要说明指标只是辅助，视觉评价同样重要。

### 6.6 常见坑

- 锐化不是“修复模糊”；严重失焦/运动模糊靠锐化救不回来，反而出光晕；
- 锐化会放大噪点，所以流程上在降噪之后；
- 预览和导出使用同一 `filter` 阶段，不要只在前端加 CSS 锐化滤镜；后端在线模式下 `overlayFilter = 'none'`（`src/stores/editor.ts:208-212`），真正效果来自后端。

---

## 第 7 章 平滑（降噪）

### 7.1 在网页上怎么用

左侧点 **细节**，第二组「平滑 · 保边滤波」有：

- **降噪 / 平滑**：0～100，对应 `ops.detail.denoise`；
- **清晰度**：对应 `ops.detail.clarity`（不是任务清单里的核心项，但同属细节面板）。

> 摘自 `src/components/panels/DetailPanel.vue:16-26`（commit bdc6450）

```html
    <div class="group">
      <span class="section-label">平滑 · 保边滤波</span>
      <SliderRow v-model="store.ops.detail.denoise" label="降噪 / 平滑" :min="0" :max="100" />
      <SliderRow v-model="store.ops.detail.clarity" label="清晰度" />
      <p class="algo">双边滤波 / 导向滤波：在保留边缘的前提下抑制高频噪声</p>
    </div>

    <p class="hint">
      后端实现：可分离高斯 + USM 锐化、自导向滤波降噪（O(N)）、积分图盒式滤波做局部对比。
      勾选后由 FastAPI 管线计算，预览与导出一致。
    </p>
```

### 7.2 为什么不能只做高斯模糊

高斯模糊会把所有邻居平均，噪声变小了，但边缘也糊了。修图希望“平坦的地方更干净，人物轮廓和发丝还清楚”。这类算法叫**保边平滑（edge-preserving smoothing）**。项目采用的是**导向滤波（Guided Filter）** 的“自己当导向图”的特例（自导向滤波）。

直觉解释：

- 在平坦区域（像素之间差别很小），输出尽量接近周围平均值 → 平滑掉噪声；
- 在边缘附近（像素差别很大），输出尽量接近原值 → 边缘不被抹平。

### 7.3 项目里的代码

#### 盒式滤波：用积分图快速求局部平均

导向滤波反复求“窗口内均值”，项目用 `box_filter`（`backend/app/algorithms/filters.py:39-66`）配合累加和（积分图）实现，复杂度与窗口半径无关。关键片段：

> 摘自 `backend/app/algorithms/filters.py:39-53`（commit bdc6450）

```python
def _box2d(img2d: np.ndarray, radius: int) -> np.ndarray:
    """单通道盒式滤波。2D 数组的 cumsum 是连续的，比 3D 跨步快约 3 倍。"""
    height, width = img2d.shape
    k = 2 * radius + 1
    padded = np.pad(img2d, radius, mode="reflect")
    integral = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    integral = np.pad(integral, ((1, 0), (1, 0)), mode="constant")

    total = (
        integral[k : k + height, k : k + width]
        - integral[0:height, k : k + width]
        - integral[k : k + height, 0:width]
        + integral[0:height, 0:width]
    )
    return (total / (k * k)).astype(np.float32)
```

#### 导向滤波本体

导向滤波假设输出 `q` 是输入 `I` 的局部线性函数 `q = a·I + b`，其中：

- `a = cov(I, p) / (var(I) + eps)`，`b = mean(p) − a·mean(I)`（`p` 是待滤波图；自导向时 `p = I`）；
- 系数 `a,b` 也是局部窗口内求平均。

> 摘自 `backend/app/algorithms/filters.py:81-96`（commit bdc6450）

```python
def guided_filter(guide: np.ndarray, src: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """导向滤波（He 2010）：O(N)，用盒式滤波求局部均值与方差。"""
    mean_i = box_filter(guide, radius)
    mean_p = box_filter(src, radius)
    corr_i = box_filter(guide * guide, radius)
    corr_ip = box_filter(guide * src, radius)

    var_i = corr_i - mean_i * mean_i
    cov_ip = corr_ip - mean_i * mean_p

    a = cov_ip / (var_i + np.float32(eps))
    b = mean_p - a * mean_i

    mean_a = box_filter(a, radius)
    mean_b = box_filter(b, radius)
    return (mean_a * guide + mean_b).astype(np.float32)
```

自导向滤波特例及降噪参数映射在 `backend/app/algorithms/filters.py:99-140`：

> 摘自 `backend/app/algorithms/filters.py:132-140`（commit bdc6450）

```python
def denoise(img: np.ndarray, strength: float) -> np.ndarray:
    """保边平滑：自导向滤波后按强度混合，保留边缘。"""
    if strength <= 0:
        return img
    s = float(np.clip(strength, 0.0, 1.0))
    radius = 2 + int(round(3 * s))
    eps = 0.004 + 0.05 * s
    smoothed = guided_filter_self(img, radius, eps)
    return np.clip(img + (smoothed - img) * np.float32(s), 0.0, 1.0).astype(np.float32)
```

理解几个参数：

- **radius**：导向滤波窗口半径；滑杆越强越大（2～5）；
- **eps**：控制“多大差异才算边缘”的阈值；滑杆越强 eps 越大（0.004～0.054）；
- **strength 混合**：最终不是直接替换，而是 `原图 + (平滑结果 − 原图) × s`，所以滑杆从 0 慢慢拉，效果渐进；
- **大图加速**：`guided_filter_self`（`backend/app/algorithms/filters.py:115-129`）在短边 ≥256 时会在 1/4 分辨率上估计系数再上采样，因为导向滤波系数本身很平滑；这是性能优化，报告里可以作为“工程实现”亮点。

### 7.4 测试

`backend/tests/test_filters.py`：

- `test_box_filter_preserves_constant`（12-14 行）：常数图经过滤波还是常数；
- `test_box_filter_of_delta_is_uniform`（17-24 行）：一个亮点扩散成 3×3 平均；
- `test_gaussian_preserves_constant`（34-36 行）；
- `test_guided_filter_smooths_noise_but_keeps_edge`（56-67 行）——重点：在 0.2/0.8 两块边界上，平坦区噪声 std 下降，同时左右均值差仍 > 0.5，说明边缘保留；
- `test_denoise_respects_strength`（70-77 行）：strength=0 不变，strength=1 整体 std 下降。

### 7.5 你可以做的实验

1. 选一张干净图，用 Python/numpy 人为加高斯噪声（例如 `img + N(0, 0.05)`）；
2. 降噪滑杆取 0、30、60、100，导出对比；
3. 指标建议：
   - 平坦区噪声的 **std** 是否下降；
   - 边缘两侧的对比是否保持；
   - 如能实现，PSNR / SSIM（和干净原图对比）；做不了就用噪声 std + 目视 + 运行时间；
   - 与“高斯模糊”做对照：高斯模糊同样降噪，但边缘更糊；
4. 记录：噪声强度、滑杆值、平坦区 std、边缘对比、耗时、截图。

### 7.6 常见坑

- “平滑”并不是越强越好，太强会塑料感、皮肤纹理丢失；
- 你看到的“清晰度”是局部对比，不是锐化；它和降噪在同一个 `filter` 阶段但功能不同；
- 在线模式下不要在前端再叠加 CSS `blur`：`previewFilter` 只在后端离线时用于本地近似（`src/stores/editor.ts:180-203`）；后端在线时 `overlayFilter` 返回 `'none'`（208-212 行）。验收时以页面顶部状态/后端渲染结果为准。

---

## 第 8 章 文字

### 8.1 在网页上怎么用

左侧点 **文字**，面板有：

- 文字图层开关；
- 内容（多行文本框）；
- 字号 12～160，不透明度 10～100%；
- 5 个快捷颜色（白、浅黄、粉、浅蓝、深色）；
- 九宫格位置（左上、上中、右上、左中、正中、右中、左下、下中、右下）。

> 摘自 `src/components/panels/TextPanel.vue:14-25`（commit bdc6450）

```html
    <ToggleRow v-model="store.ops.text.enabled" label="文字图层" hint="叠加在画面之上，不改变像素" />

    <div class="group">
      <span class="section-label">内容</span>
      <textarea v-model="store.ops.text.content" class="field textarea" rows="2" :disabled="!store.ops.text.enabled" />
    </div>

    <div class="group">
      <span class="section-label">字号与不透明度</span>
      <SliderRow v-model="store.ops.text.size" label="字号" :min="12" :max="160" unit="px" :disabled="!store.ops.text.enabled" />
      <SliderRow v-model="store.ops.text.opacity" label="不透明度" :min="10" :max="100" unit="%" :disabled="!store.ops.text.enabled" />
    </div>
```

> **注意文案不一致**：这一行提示写着“叠加在画面之上，不改变像素”，但**后端实际会把文字写进像素**（见下面的 `overlay.py`），导出的图片里当然也有文字。这是旧提示文案，验收和写报告时以后端代码为准；后端在线时前端不会再用 HTML 图层叠加（`EditorStage.vue` 里 HTML 文字层只在后端离线时出现）。

### 8.2 为什么文字不是随便画上去的

如果直接把文字贴到图片上，会遇到几个问题：

1. **中文字体**：服务器里可能没有中文字体，必须准备字体路径；
2. **预览/导出一致**：预览是 1024 长边，导出是原图，字号如果按固定像素会显得大小不同；
3. **透明度和边框**：文字在浅色背景上要看得清，需要描边；
4. **位置**：九宫格锚点要正确处理文字宽高。

项目的解决办法（都在 `backend/app/algorithms/overlay.py`）：

- 字体按候选路径查找，缓存已加载字体（15-34 行）；
- 字号按图片长边缩放：`scale = long_edge / 1024.0`，所以预览和导出比例一致（109-112 行）；
- 先用一块 RGBA 透明图层画字，再按 alpha 混合回原图（89-96、127-133 行）；
- 先画一圈深色描边，再画正文，浅色背景上也清楚（117-125 行）。

### 8.3 项目里的代码

#### 字体加载

> 摘自 `backend/app/algorithms/overlay.py:15-34`（commit bdc6450）

```python
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    # Linux 容器：文泉驿正黑（支持中文），必须排在 DejaVu 之前——DejaVu 没有中文字形
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


@lru_cache(maxsize=16)
def load_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, max(8, int(size)))
            except OSError:
                continue
    return ImageFont.load_default()
```

> 部署提醒：Docker 容器里装了 `fonts-wqy-zenhei`（README 有说明），所以 Linux 上也能渲染中文；如果你换服务器镜像，记得检查这个字体包。

#### 文字大小与九宫格位置

`_anchor` 把 `tl/tc/tr/ml/mc/mr/bl/bc/br` 转成 (x, y) 坐标：

> 摘自 `backend/app/algorithms/overlay.py:50-60`（commit bdc6450）

```python
def _anchor(position: str, text_w: int, text_h: int, width: int, height: int, margin: int):
    vertical = position[:1] if position else "b"
    horizontal = position[1:2] if len(position) > 1 else "r"
    if position == "mc":
        vertical, horizontal = "m", "c"
    elif position in ("tl", "tc", "tr", "ml", "bl", "bc", "br"):
        vertical, horizontal = position[0], position[1]

    x = margin if horizontal == "l" else (width - text_w - margin if horizontal == "r" else (width - text_w) // 2)
    y = margin if vertical == "t" else (height - text_h - margin if vertical == "b" else (height - text_h) // 2)
    return int(x), int(y)
```

`margin = int(round(long_edge * 0.015))`（`overlay.py:91`），即长边的 1.5%。

#### 画文字

> 摘自 `backend/app/algorithms/overlay.py:109-125`（commit bdc6450）

```python
    # ---- 文字图层：字号随长边缩放，保证与预览一致 ----
    if text.enabled and text.content.strip():
        scale = long_edge / 1024.0
        font = load_font(max(8, int(round(text.size * scale))))
        text_w, text_h, offset_x, offset_y = _text_size(draw, text.content, font)
        x, y = _anchor(text.position, text_w, text_h, width, height, margin)
        red, green, blue = _parse_color(text.color)
        alpha = int(round(255 * max(0.05, min(1.0, text.opacity / 100.0))))
        # 描边：先画一圈深色，再画主体，保证浅色背景上也看得清
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            draw.text(
                (x - offset_x + dx, y - offset_y + dy),
                text.content,
                font=font,
                fill=(0, 0, 0, int(alpha * 0.45)),
            )
        draw.text((x - offset_x, y - offset_y), text.content, font=font, fill=(red, green, blue, alpha))
```

最后在 `overlay.py:127-133` 把 RGBA 图层混合回原图（第 1 章已经引用过）：

```
输出 = 原图 × (1 − alpha) + 文字图层颜色 × alpha
```

参数定义在 `backend/app/schemas.py:113-121`；`overlay` 阶段只有在 `text.enabled` 且内容非空时才生效（`backend/app/pipeline/stages/overlay.py:7-11`）。

### 8.4 测试

`backend/tests/test_overlay.py`：

- `test_disabled_returns_same_image`（13-15 行）：关闭时不改像素；
- `test_watermark_changes_only_its_corner`（18-26 行）：画在某个角时，另一个角像素保持逐位不变（也适用于文字/水印之外的判断）；
- `test_text_is_drawn_with_its_color`（56-66 行）：文字区域内被修改的像素明显偏红（测试用 #ff0000）；
- `test_text_opacity_and_size_scale_with_image_edge`（69-79 行）：小图（160）和大图（320）用同一 `size=40`，被文字覆盖的面积比例应接近，证明字号按长边缩放。

### 8.5 你可以做的实验

1. 英文 “PhotoLab” 和中文 “图像处理实验” 各写一组，检查中文不出乱码；
2. 字号 12、48、160，位置分别选左上、正中、右下，共 9 个位置验证；
3. 透明度 10/50/100，颜色白/黑（背景分别用浅色和深色图），看描边效果；
4. 导出 PNG（无损）和 JPEG（有损），确认文字都在、位置一致；
5. 如果要在报告里说明预览/导出，记录长边比例：预览 1024 与导出原图（如 3000）的字体大小比例。

### 8.6 常见坑

- 服务器缺中文字体时，`ImageFont.load_default()` 回退可能只支持英文，截图里中文会变成方块——报错前先检查字体路径；
- `size` 是相对于 1024 长边的基准字号，不是最终像素字号；
- 文字不是“只在端上叠图”：在默认在线模式下，后端把文字写进像素，导出也有；
- 极长文本可能超出画面，项目没有自动换行；做实验时控制长度。

---
## 第 9 章 图像去雾

### 9.1 在网页上怎么用

左侧点 **高级**，最上面是「去雾」，滑杆 0～100，右边有公式 `J = (I − A) / max(t, t₀) + A`。

> 摘自 `src/components/panels/AdvancedPanel.vue:12-23`（commit bdc6450）

```html
    <div class="card">
      <div class="card-head">
        <span class="card-title">去雾</span>
        <span class="tag">暗通道先验 DCP</span>
      </div>
      <SliderRow v-model="store.ops.advanced.dehaze" label="去雾强度" :min="0" :max="100" />
      <p class="algo">J = (I − A) / max(t, t₀) + A</p>
      <p class="note">
        估算大气光 A 与透射率 t，用引导滤波细化 t 以去除块效应；0 表示关闭。可与 CLAHE / Retinex
        做对比实验。
      </p>
    </div>
```

> 注意：面板文案提到 Retinex，但仓库里目前**没有** Retinex 实现；“直方图均衡”章节的 CLAHE 是已有的可对比基线。如果报告要对比 Retinex，需要自己补一个实验级实现，不能假装仓库已有。

### 9.2 雾是怎么让照片变灰的

在雾霾天，光线从物体到相机之前会被空气中的颗粒散射，同时空气本身也有“环境光”。经典的大气散射模型是：

```
I(x) = J(x) · t(x) + A · (1 − t(x))
```

- `I`：相机看到的雾图；
- `J`：我们想恢复的无雾真实场景；
- `A`：大气光（雾霾里那种灰白色/亮色，通常是图里远处的亮色）；
- `t`：透射率（0～1），雾越浓 t 越小，物体真实颜色被遮得越多。

可以这样理解：你看到的 = 物体真实颜色 × “能穿透多少雾” + 雾的白色 × “被遮住多少”。

如果能估计 `A` 和 `t`，就能反解：

```
J = (I − A) / max(t, t₀) + A
```

`t₀` 是防止除 0 的最小值。

### 9.3 暗通道先验：怎么估 A 和 t

**暗通道先验（Dark Channel Prior, DCP）** 的观察是：在没有雾的户外照片里，绝大多数局部小区域（例如 15×15）中，至少有一个颜色通道的值会非常接近 0（比如深色物体、阴影、阴影里的树叶）。公式上：

```
暗通道 I_dark(x) = min over 通道 { min over 邻域 { I_c(y) } }
```

有雾时，暗通道值会被雾抬高。所以暗通道越亮，说明雾越浓。

项目实现步骤（都在 `backend/app/algorithms/dehaze.py`）：

1. **可分离最小值滤波**（19-30 行）得到暗通道（`dark_channel` 33-35 行）；
2. **大气光 A**（38-45 行）：取暗通道最亮的 0.1% 像素，回原图求平均颜色；
3. **透射率**：`t = 1 − ω × min_channel(I / A)`，其中 `ω = 0.95 × strength`；`ω` 越大去雾越强；
4. **引导滤波细化**：原始透射率是块状的，用 `guided_filter`（`backend/app/algorithms/filters.py:81-96`）平滑，去掉块效应（`dehaze.py:71-75`）；
5. **上采样**：透射率在缩小图上算，然后再放大回原尺寸（`dehaze.py:48-51`、`54-79`）；
6. **按公式恢复 J**，最后 `np.clip` 到 0～1。

常量（`dehaze.py:14-16`）：

```
WINDOW = 15      # 局部窗口半径
T0 = 0.1         # 透射率下限
MAX_MAP_SIDE = 512  # 估计透射率时缩到长边最多 512，省时间
```

代码核心：

> 摘自 `backend/app/algorithms/dehaze.py:19-45`（commit bdc6450）

```python
def _min1d(values: np.ndarray, radius: int, axis: int) -> np.ndarray:
    radius = max(1, int(radius))
    pad = [(0, 0)] * values.ndim
    pad[axis] = (radius, radius)
    padded = np.pad(values, pad, mode="edge")
    window = sliding_window_view(padded, 2 * radius + 1, axis=axis)
    return window.min(axis=-1)


def min_filter(values: np.ndarray, radius: int) -> np.ndarray:
    """可分离最小值滤波：滑动窗口视图 + reduce，比逐次 np.minimum 快数倍。"""
    return _min1d(_min1d(values, radius, axis=0), radius, axis=1)


def dark_channel(img: np.ndarray, radius: int = WINDOW) -> np.ndarray:
    """暗通道 = 各通道最小值，再做局部最小值滤波。"""
    return min_filter(np.min(img, axis=2), radius)


def atmospheric_light(img: np.ndarray, dark: np.ndarray) -> np.ndarray:
    """取暗通道最亮的 0.1% 像素，回到原图求平均颜色。"""
    flat = dark.ravel()
    count = max(1, int(flat.size * 0.001))
    idx = np.argpartition(flat, -count)[-count:]
    pixels = img.reshape(-1, 3)[idx]
    light = pixels.mean(axis=0)
    return np.clip(light, 0.05, 0.99).astype(np.float32)
```

> 摘自 `backend/app/algorithms/dehaze.py:54-79`（commit bdc6450）

```python
def dehaze(img: np.ndarray, strength: float) -> np.ndarray:
    """strength ∈ [0,1] 映射到 ω ∈ [0, 0.95]。"""
    if strength <= 0:
        return img
    omega = 0.95 * float(np.clip(strength, 0.0, 1.0))

    height, width = img.shape[:2]
    stride = max(1, int(np.ceil(max(height, width) / MAX_MAP_SIDE)))
    small = img[::stride, ::stride]

    dark = dark_channel(small, WINDOW)
    light = atmospheric_light(small, dark)

    normalized = small / light
    transmission_small = 1.0 - omega * min_filter(np.min(normalized, axis=2), WINDOW)
    transmission_small = np.clip(transmission_small, 0.05, 1.0).astype(np.float32)

    # 引导滤波细化，去掉块噪声
    gray_small = (small @ LUMA).astype(np.float32)
    radius = max(4, 40 // stride)
    transmission_small = guided_filter(gray_small, transmission_small, radius=radius, eps=1e-3)
    transmission_small = np.clip(transmission_small, T0, 1.0)

    transmission = _upsample(transmission_small, height, width)[..., None]
    recovered = (img - light) / transmission + light
    return np.clip(recovered, 0.0, 1.0).astype(np.float32)
```

阶段包装在 `backend/app/pipeline/stages/dehaze.py:7-16`：

> 摘自 `backend/app/pipeline/stages/dehaze.py:7-16`（commit bdc6450）

```python
def active(ops: Ops) -> bool:
    return ops.advanced.dehaze > 0


def signature(ops: Ops) -> str:
    return f'{{"dehaze":{ops.advanced.dehaze}}}'


def apply(img, ops: Ops):
    return dehaze_algo.dehaze(img, ops.advanced.dehaze / 100.0)
```

> **缓存提醒**：`signature` 是手写的，只包含 `dehaze` 字段。以后如果你给去雾加了别的参数（如 `window`、`t0`），必须把它加进这个 JSON 字符串，否则缓存会命中旧图。参数模型在 `backend/app/schemas.py:95-100`（`AdvancedOps.dehaze`）。

### 9.4 测试

`backend/tests/test_dehaze.py`：

- `test_min_filter_takes_local_minimum`（8-11 行）：3×3 窗口里取到最小值；
- `test_dark_channel_of_constant_image`（14-17 行）：纯色图暗通道 = 最小通道值；
- `test_zero_strength_is_noop`（20-23 行）：强度 0 完全不改；
- `test_dehaze_recovers_contrast_from_haze`（26-33 行）：构造 `hazy = scene*0.35 + 0.62`，去雾后标准差 > 原雾图 1.3 倍；
- `test_dehaze_preserves_shape_and_dtype`（36-40 行）；
- `test_atmospheric_light_is_plausible`（43-47 行）：A 在 0.05～0.99。

### 9.5 你可以做的实验

1. 用 `public/samples/` 的雾天照片（或自己找一张）；
2. 去雾滑杆取 0、30、60、100，保存截图和输出图；
3. 记录指标：
   - 平均亮度、标准差（对比度）、信息熵；
   - 色彩是否偏色（可看 R/G/B 均值，或目测天空/白墙）；
   - 暗处是否出现噪声/彩色噪点；
   - 运行时间；
4. **对比基线**：与“直方图均衡（全局/CLAHE）”比较——CLAHE 只是拉对比度，DCP 会同时估计 A、t；可讨论各自优缺点；
5. 可选扩展：你可以在实验脚本里实现一个简单 Retinex 作为对比，但注意它不是项目已有功能，报告里要标明“实验自写”。

### 9.6 常见坑

- 雾图里如果本来就有大片白色（天空、雪、白墙），大气光 A 可能估计得偏高，结果会偏暗/偏色；
- 强去雾后图像可能过饱和、暗部噪点被放大，这是 DCP 的常见副作用，可以写进报告的“不足”；
- 这道题的 `strength` 最大只对应 `ω=0.95`，不是 1.0；
- 去雾阶段在 `hsl` 之后、`filter` 之前（`engine.py:36-38`），所以会先改色再降噪/锐化；
- 别把它和前面“直方图均衡”搞混：两个都是增强对比度，但数学模型完全不同。

---

## 第 10 章 可见水印

### 10.1 在网页上怎么用

左侧点 **高级**，下方「可见水印」：

- 开关；
- 水印文字（默认 “PhotoLab · 数字信号与图像处理实践”）；
- 不透明度 5～80%；
- 九宫格位置。

> 摘自 `src/components/panels/AdvancedPanel.vue:25-58`（commit bdc6450）

```html
    <div class="card">
      <ToggleRow v-model="store.ops.advanced.watermark.enabled" label="可见水印" hint="不影响主体观感" />
      <input
        v-model="store.ops.advanced.watermark.text"
        class="field"
        :disabled="!store.ops.advanced.watermark.enabled"
        placeholder="水印文字"
      />
      <SliderRow
        v-model="store.ops.advanced.watermark.opacity"
        label="不透明度"
        :min="5"
        :max="80"
        unit="%"
        :disabled="!store.ops.advanced.watermark.enabled"
      />
      <div class="pos-wrap">
        <div class="pos-grid">
          <button
            v-for="pos in watermarkPositions"
            :key="pos.id"
            class="pos"
            :class="{ 'is-active': store.ops.advanced.watermark.position === pos.id }"
            :title="pos.label"
            @click="store.ops.advanced.watermark.position = pos.id"
          />
        </div>
        <span class="pos-label">位置</span>
      </div>
      <p class="note">
        水印由后端用 Pillow 直接写入像素（alpha 混合，按落点局部亮度自适应透明度），预览与导出一致。
        加分项可扩展 DCT 域盲水印。
      </p>
    </div>
```

> 和文字一样：这里也是**写进像素**，不是网页上的半透明图层；所以导出图里一定有水印。`DCT 域盲水印` 只是“加分项可扩展”，当前仓库没有实现，不要误以为已有不可见水印。

### 10.2 它和“文字”有什么区别

两者都在 `overlay` 阶段、都用 Pillow 画到 RGBA 图层再混合，但：

| 对比 | 文字（text） | 可见水印（watermark） |
|---|---|---|
| 用途 | 用户想加的标题/说明 | 版权/来源标识 |
| 颜色 | 可选 5 种颜色 + 描边 | 固定白色 |
| 字号 | 用户滑杆 12～160（再按长边缩放） | 固定长边的 2.2% |
| 不透明度 | 用户设置 10～100% | 用户设置后，还会根据落点背景亮度自动变淡 |
| 主要验收 | 内容、颜色、位置、导出可见 | 位置、透明度、暗处可见/亮处不抢镜、不改变范围外像素 |

### 10.3 项目里的代码

公共准备（长边、边距、透明图层）在 `backend/app/algorithms/overlay.py:83-96`。水印部分在 `98-107`：

> 摘自 `backend/app/algorithms/overlay.py:83-107`（commit bdc6450）

```python
def apply_overlay(img: np.ndarray, ops) -> np.ndarray:
    watermark = ops.advanced.watermark
    text = ops.text
    if not watermark.enabled and not text.enabled:
        return img

    height, width = img.shape[:2]
    long_edge = max(height, width)
    margin = int(round(long_edge * 0.015))

    # 在透明图层上绘制，再按 alpha 混合回浮点图，
    # 这样 alpha 为 0 的像素逐位不变（不会因为整体转 8bit 而引入量化误差）
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    # ---- 可见水印：亮背景自动降低透明度 ----
    if watermark.enabled and watermark.text.strip():
        size = max(12, int(round(long_edge * 0.022)))
        font = load_font(size)
        text_w, text_h, offset_x, offset_y = _text_size(draw, watermark.text, font)
        x, y = _anchor(watermark.position, text_w, text_h, width, height, margin)
        luma = _local_luma(img, x, y, text_w, text_h)
        alpha0 = max(0.05, min(0.9, watermark.opacity / 100.0))
        alpha = int(round(255 * max(0.04, alpha0 * (1.0 - 0.6 * luma))))
        draw.text((x - offset_x, y - offset_y), watermark.text, font=font, fill=(255, 255, 255, alpha))
```

`_local_luma` 计算水印落点矩形内的平均亮度（`overlay.py:63-68`）：

> 摘自 `backend/app/algorithms/overlay.py:63-68`（commit bdc6450）

```python
def _local_luma(img: np.ndarray, x: int, y: int, w: int, h: int) -> float:
    height, width = img.shape[:2]
    patch = img[max(0, y) : min(height, y + max(1, h)), max(0, x) : min(width, x + max(1, w))]
    if patch.size == 0:
        return 0.5
    return float((patch @ LUMA).mean())
```

自适应透明度公式：

```
alpha0 = clamp(opacity / 100, 0.05, 0.9)
alpha = max(0.04, alpha0 × (1 − 0.6 × 局部亮度)) × 255
```

- 背景越亮（`luma` 越接近 1），水印越淡，避免亮处太扎眼；
- 背景越暗，水印越明显；
- 最终 alpha 至少保留 0.04 左右，确保不是完全消失；
- 这个“自适应”就是你报告里可以写的实现细节/小创新：固定透明度在亮背景可能看不见、暗背景可能太抢；自适应让两端更平衡。

水印和文字画在同一透明层上，最后统一混合（`overlay.py:127-133`，第 1 章已引用）。因为没画到字的地方 alpha=0，所以混合结果等于原图——测试专门验证了“右下角水印只改右下角，左上角逐位不变”。

参数模型在 `backend/app/schemas.py:86-92`（`WatermarkOps`）；默认 `enabled=false`、`opacity=18`、`position="br"`。`overlay` 阶段只要水印或文字之一启用且内容非空就运行（`backend/app/pipeline/stages/overlay.py:7-11`）。

### 10.4 测试

`backend/tests/test_overlay.py`：

- `test_watermark_changes_only_its_corner`（18-26 行）：右下角水印改变右下角，左上角不变；
- `test_watermark_position_is_respected`（29-41 行）：换位置后，新旧位置的变化范围不同；
- `test_watermark_is_weaker_on_bright_background`（44-53 行）：同一滑杆值下，亮背景的变化量小于暗背景；
- `test_disabled_returns_same_image`（13-15 行）：关闭时逐像素不变。

### 10.5 你可以做的实验

1. 不透明度取 5、18、50、80，固定右下角，分别测试暗图（均值 0.1）和亮图（0.95）背景；
2. 位置取九个角落/中心，确认水印出现在预期位置且其他区域像素不变；
3. 用 Python 比较 `out - img` 的变化区域，确认只在水印矩形内（`test_watermark_changes_only_its_corner` 就是这么做的）；
4. 记录：滑杆值、背景亮度、实际平均变化量、截图；
5. 讨论：为什么不透明度滑杆 50 在亮背景下看起来仍然很淡（自适应公式）。

### 10.6 常见坑

- 水印不是“不可见盲水印”，是可见的；盲水印需要 DCT/DWT 等频域方法，仓库没做；
- 不透明度和最终 alpha 不是同一个数；报告里要解释自适应公式；
- 水印和文字同时开启时，文字后画（在 `overlay.py:109-125` 在 `98-107` 之后），会叠在水印上层；
- 字体缺失时白水印可能显示成方块，先检查 `load_font` 的候选路径。

---
## 第 11 章 测试、调试与做实验

### 11.1 最常用的四条命令

在仓库根目录（`photo-editor`）打开 PowerShell：

```powershell
# 1. 跑全部后端测试（当前基线：142 passed）
.venv\Scripts\python.exe -m pytest -q

# 2. 只跑某个测试文件 / 某个关键字（调试时非常快）
.venv\Scripts\python.exe -m pytest -q backend/tests/test_curve.py
.venv\Scripts\python.exe -m pytest -q -k "watermark"

# 3. 构建前端（确认 Vue/TypeScript 没写坏）
corepack pnpm build

# 4. 查看当前代码版本（写报告时记下它）
git log -1 --oneline
```

如果进入 `backend` 目录再运行，对应命令是 `python -m pytest -q`。测试如果生成 `pytest-of-*` 目录，提交前记得删除（见根 README 的测试说明）。

### 11.2 测试是怎么“假装登录”的

后端接口除了健康检查都需要登录。测试用了一个很聪明的办法：`backend/tests/test_api.py:14-20` 的 `client` fixture 在模块开始时注册一个随机账号，自动带上 cookie：

> 摘自 `backend/tests/test_api.py:14-20`（commit bdc6450）

```python
@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        name = "api_" + uuid.uuid4().hex[:8]
        resp = c.post("/api/v1/auth/register", json={"username": name, "password": "password-123"})
        assert resp.status_code == 201, resp.text
        yield c
```

所以你跑 `pytest` 不需要手动登录；测试使用临时数据库并关闭限流（见 `backend/tests/conftest.py`），不会污染你的本地账号。

### 11.3 你的功能对应哪些测试

| 功能 | 测试文件 | 重点测试函数/行号 |
|---|---|---|
| 曲线 | `backend/tests/test_curve.py` | 单调性 14-22、S 曲线 31-34、阴影 37-41、查表 44-48 |
| 直方图均衡 | `backend/tests/test_equalize.py` | 低对比提升 22-28、强度 38-43、CLAHE 块边界 53-58 |
| 色温 / 色调 | `backend/tests/test_color.py` | 暖/冷 19-30、tint 33-37、亮度稳定 40-43 |
| 锐化 / 平滑 | `backend/tests/test_filters.py` | USM 47-53、导向滤波保边 56-67、降噪强度 70-77 |
| 文字 / 水印 | `backend/tests/test_overlay.py` | 角落范围 18-26、位置 29-41、亮背景 44-53、文字颜色 56-66、字号缩放 69-79 |
| 去雾 | `backend/tests/test_dehaze.py` | 暗通道 14-17、对比度 26-33、雾参数 20-23 |
| 管线顺序/缓存 | `backend/tests/test_pipeline.py` | 阶段顺序 25-45、曲线单通道 114-120 |

**记住：测试通过 ≠ 视觉效果一定好**。自动测试检查“方向对不对、范围对不对、边界对不对”；视觉效果、对比实验、截图评价，还是要自己跑出来写进报告。

### 11.4 一个零基础也能用的调试方法

不用一开始就打开整个网站。可以直接在 Python 里读一张图，看它的形状/范围/类型：

```powershell
cd backend
..\.venv\Scripts\python.exe
```

然后在 Python 交互环境里（把路径换成你本机图片，Windows 下反斜杠用原始字符串或正斜杠）：

```python
from app.algorithms import codec
img = codec.decode_file('../public/samples/你的图片.jpg')
print(img.shape, img.dtype, img.min(), img.max())
```

你应该看到类似：

```
(905, 1260, 3) float32 0.0 1.0
```

含义：高 905、宽 1260、3 个通道、float32、数值在 0～1。换成你自己的算法函数也可以这样单独测试：

```python
from app.algorithms import filters
out = filters.unsharp_mask(img, sigma=2.0, amount=0.8)
print(out.shape, out.dtype, out.min(), out.max())
```

### 11.5 常见“改了没效果”排查顺序

1. **前端有没有把参数传出去？** 看 `store.ops` 的字段是否绑定到滑杆；看 `src/types/index.ts` 的类型是否新增；
2. **后端有没有这个字段？** 看 `backend/app/schemas.py` 的类；没有的话 Pydantic 会当多余字段忽略（`extra="ignore"`），不会报错但也不会生效；
3. **阶段的 `active()` 是否返回 True？** 比如 `dehaze > 0`、`equalize.enabled and strength > 0`；
4. **`signature()` 有没有包含新参数？** 没包含会命中旧缓存；
5. **是不是只改了前端本地模拟？** 后端在线时预览来自后端渲染（`EditorStage.vue:40-51`），本地 CSS 滤镜只在后端离线时用；
6. **是不是浏览器缓存了旧渲染？** 后端 render 接口用 `renderToken` 和 `renderUrl` 更新；刷新/重新上传可以排除；
7. **接口报 401/404？** 401 = 没登录/会话过期；404 = imageId 不属于当前用户或已过期；
8. **改完跑一遍 `pytest -q` 和 `pnpm build`**，别只测一个函数。

### 11.6 九项功能的实验矩阵（报告直接可用）

| 功能 | 自变量（滑杆/参数） | 对比组 | 建议记录 | 产出 |
|---|---|---|---|---|
| 曲线 | 控制点、通道、预设 | 无曲线 / 提亮 / S 曲线 / R 通道 | 关键输入输出值、直方图、是否单调 | 参数表 + 4 张对比图 |
| 直方图均衡 | enabled、strength、clahe、clipLimit | 原图 / HE / CLAHE / 不同强度 | 均值、标准差、熵、耗时 | 对比图 + 直方图 |
| 色温 | temperature -100..100 | 冷 / 中性 / 暖 | R/G/B 均值、亮度均值 | 5 档对比图 + 数据 |
| 色调 | tint -100..100 | 绿 / 中性 / 洋红 | G 通道均值、目测偏色 | 5 档对比图 |
| 锐化 | sharpen 0..100 | 0/30/60/100 | 边缘对比、噪点、光晕、耗时 | 对比图 + 边缘剖面 |
| 平滑 | denoise 0..100、噪声强度 | 干净/加噪/不同降噪 | 平坦区噪声 std、边缘保留、PSNR（可选） | 对比图 + 指标 |
| 文字 | 内容、字号、透明度、颜色、位置 | 中文/英文、9 个位置 | 导出是否一致、范围外像素是否不变 | 导出文件 + 截图 |
| 去雾 | dehaze 0..100 | 0/30/60/100、与 CLAHE 对比 | 均值、std、熵、颜色、耗时 | 对比图 + 参数表 |
| 可见水印 | opacity 5..80、位置、背景亮度 | 暗图/亮图、九宫格 | 变化区域、可见度、范围外是否不变 | 对比图 + 像素差图 |

**几个指标的白话解释：**

- **均值**：整张图平均亮度，反映整体明暗；
- **标准差（std）**：亮度分散程度，常用来近似对比度，越大反差越大；
- **信息熵**：`H = −Σ p_i log2 p_i`，`p_i` 是 256 个亮度桶的比例；分布越均匀熵越高；
- **PSNR**：用分贝衡量“输出和干净参考图有多接近”，越小说明差得越多；没有参考图（比如去雾、锐化）不必硬用；
- **SSIM**：从亮度、对比度、结构三方面比较两张图，越接近 1 越相似；实现较复杂，报告中可选；
- **运行时间**：接口渲染返回的 `renderTimeMs`，记录时要注明测试机配置和图片尺寸（预览是 1024 长边）。

### 11.7 论文/报告结构怎么落到你的 9 项上

任务书要求报告包含问题分析、程序设计、实现与调试等部分，并且报告一人一份、写自己负责的部分。建议你的个人报告这样组织：

1. **引言/任务分析**：说明你负责的是图像增强、滤波、去雾与图像合成，9 项功能各自的输入输出；说明与团队其他模块的接口（`ops` JSON、统一后端管线）。
2. **总体设计**：前端滑杆 → `ops` → `/api/v1/render` → 10 阶段管线；画一个数据流图；说明 `active/signature` 和缓存。
3. **各功能算法与实现**（每项一小节，按第 3～10 章）：
   - 问题与生活化动机；
   - 数学公式/参数映射；
   - 代码位置（用本文的 `文件:行号` 写法）；
   - 关键实现技巧（如 LUT、可分离卷积、积分图、双线性插值、RGBA 合成、引导滤波、暗通道）；
   - 单元测试。
4. **实验与结果**：用 11.6 的矩阵，给出参数表、指标、前后对比图、耗时和结论；至少覆盖你的 9 项。
5. **创新点/工程亮点**：如单调三次插值防过冲、只对 V 通道均衡避免偏色、自适应水印透明度、Fast Guided Filter 加速、预览导出同管线等。
6. **不足与展望**：如没有 Retinex 对比/盲水印/自动白平衡、DCP 可能偏色等；不要编造没做的功能。
7. **结论**。

> 写报告时请标代码版本（`git log -1 --oneline` 的结果）；如果 teammate 后来合入了光感/自由裁剪等改动，重新跑一次测试并更新截图，避免“报告版本”和“仓库版本”对不上。

### 11.8 修改代码时的流程

- 不要直接在 `main` 上乱改；按项目惯例开分支（如 `feat/curve-improve`），改完跑测试、构建，再提 PR 让同伴看；
- 新增参数要同时改：`src/types/index.ts`（前端类型）→ `backend/app/schemas.py`（后端模型）→ 算法/阶段（使用参数）→ `signature`（缓存包含参数）→ 前端面板 → 测试；
- 截至本文写作时，仓库还有一个未合入的 PR #11（光感 + 自由裁剪 + README），它不属于你这 9 项；如果它后来被关闭或合并，以实际状态为准；不要把它当成当前 `main` 已上线内容；
- 不要往公开仓库写服务器地址/密码/密钥；证书部署信息只放在你自己的私有笔记里。

---

## 第 12 章 术语表

| 术语 | 用大白话说 | 本项目对应 |
|---|---|---|
| 像素（pixel） | 图片上的一个小点，带颜色值 | 矩阵的一个位置 `img[y, x]` |
| 通道（channel） | 颜色的一个分量；RGB 有 3 个通道 | `img[..., 0/1/2]` |
| 分辨率 | 图片宽×高（单位像素）；长边是宽高中较大者 | `width/height`，预览长边最多 1024 |
| 归一化 | 把 0～255 换成 0.0～1.0 的浮点数 | `codec.py:11-18` 的 `/255.0` |
| float32 / uint8 | 32 位小数 / 0～255 整数 | 算法内部 float32，编码前转 uint8 |
| 亮度 / Luma | 人眼感觉的明暗，项目用加权和近似 | `color.py:22` 的 `LUMA` |
| RGB | 红绿蓝三通道加色模型 | `colorspace`、整个管线输入 |
| HSV / HSL | 色相、饱和度、明度/亮度三参数的颜色表示 | `colorspace.rgb_to_hsv`；`equalize`、`hsl` 阶段 |
| 色相（Hue） | 是什么颜色（红、黄、绿……） | HSV 的 H（角度 0～360°） |
| 饱和度（Saturation） | 颜色纯不纯/鲜艳不鲜艳 | HSV 的 S，或 `basic.saturation` |
| 明度/亮度（V/L） | 有多亮 | HSV 的 V；HE 只改它 |
| 直方图（histogram） | 统计每个亮度值有多少像素 | 后端 `histogram.rgb_histogram`，前端 `HistogramChart` |
| 累积分布 CDF | 亮度≤k 的像素比例 | `equalize.py:11-28` 的 `cumsum` |
| 直方图均衡（HE） | 按 CDF 把亮度分布拉均匀 | `equalize.hist_lut` |
| CLAHE | 分块、限制对比度、插值边界，局部均衡 | `equalize.clahe_channel`（8×8 块） |
| clipLimit（裁剪系数） | CLAHE 每个灰度桶允许的最大计数比例 | `EqualizeOps.clipLimit` 默认 2 |
| 双线性插值 | 四个邻近点的值按距离加权平均 | CLAHE 块中心插值、缩小/放大 |
| LUT / 查找表 | 预先算好的 256 个映射值 | 曲线 `build_lut`、`apply_lut` |
| 控制点 | 曲线上的给定坐标 (x,y) | `CurvePoint`，`ops.curve.points` |
| Hermite 插值 | 用端点和斜率算平滑曲线的数学方法 | `curve.py`、`curve.ts` 的 `Interpolator/buildInterpolator` |
| 单调（monotonic） | 输入变大，输出不会变小 | 曲线 LUT 的非降约束、测试 |
| 卷积 | 用一个小窗口在图上滑动加权求和 | `filters.py:_convolve_axis` |
| 核 / kernel | 卷积用的权重小窗口 | `gaussian_kernel` |
| sigma（σ） | 高斯核“胖瘦”参数，越大越模糊 | `gaussian_blur(img, sigma)` |
| 高斯模糊 | 用高斯权重做平均，边缘变柔 | `filters.gaussian_blur` |
| USM / 反锐化掩模 | 原图 + 强度×(原图−模糊图)，边缘增强 | `filters.unsharp_mask`，`DetailPanel` 锐化 |
| 清晰度（clarity） | 大半径局部对比，不是锐化 | `filters.clarity`，`DetailPanel` 清晰度 |
| 高频 / 低频 | 变化快的细节/噪声 vs 变化慢的大块明暗 | 锐化抓高频，模糊去高频 |
| 边缘 | 亮度/颜色突然变化的地方 | 锐化增强、导向滤波保留 |
| 噪声 | 画面中随机的颗粒 | 平滑/降噪抑制 |
| 平滑 / 降噪 | 让像素接近邻居，抑制噪声 | `filters.denoise` |
| 导向滤波 | 用导向图约束的保边平滑算法 | `filters.guided_filter`、`guided_filter_self` |
| 保边 | 平滑平坦区但尽量不糊边缘 | `denoise` 的测试重点 |
| 点操作 | 只依赖当前像素的运算 | 曲线、白平衡增益、曝光 |
| 空间滤波 / 邻域操作 | 依赖周围像素的运算 | 高斯、USM、导向滤波、CLAHE 插值 |
| 色温（白平衡） | 整体偏冷/偏暖的校正 | `color.temperature`，R/B 增益 |
| 色调 tint | 整体偏绿/偏洋红的校正 | `color.tint`，G 增益 |
| 白平衡 | 让白色看起来是白色 | 色温+色调的共同作用 |
| 暗通道先验 DCP | 无雾图局部至少一个通道很暗的观察 | `dehaze.dark_channel` |
| 大气光 A | 雾霾的环境光颜色 | `dehaze.atmospheric_light` |
| 透射率 t | 物体光能穿过雾到达相机的比例 | `dehaze.py:67-75` |
| omega（ω） | 去雾强度系数，项目里 = 0.95×strength | `dehaze.py:58` |
| 引导滤波细化 | 用图像引导把粗糙透射率平滑成边缘感知图 | `dehaze.py:71-75` |
| alpha（α） | 透明度 0～1，0 透明 1 不透明 | `overlay.py:127-133` |
| 合成 / overlay | 前景按 alpha 叠到背景上 | `overlay` 阶段 |
| 字体回退 | 首选字体不存在时按候选列表找下一个 | `overlay.py:15-34` |
| 九宫格位置 | tl/tc/tr/ml/mc/mr/bl/bc/br 九个锚点 | `_anchor`、`src/data/presets.ts` |
| 阶段（stage） | 管线里的一个处理步骤 | `backend/app/pipeline/stages/*.py` |
| active | 该阶段本次是否需要执行 | 每个阶段文件里的 `active(ops)` |
| signature | 该阶段参数的字符串指纹，用于缓存 | 每个阶段文件里的 `signature(ops)` |
| ops | 前端传给后端的所有操作参数 JSON | `src/types/index.ts`、`backend/app/schemas.py` |
| appliedStages | 本次实际执行的阶段列表 | `/api/v1/render` 响应，`engine.run` 返回 |
| 缓存（cache） | 已算过的阶段结果复用 | `pipeline/cache.py`、`NodeCache` |
| 预览 / 导出 | 1024 长边 JPEG vs 全尺寸文件 | `routers/render.py:28-61,89-105` |

---

## 第 13 章 自测题与接手检查清单

### 13.1 自测题（先遮住答案）

1. 一张 RGB 图在项目里是什么形状、什么数据类型、范围是多少？
2. 曲线为什么用单调插值，而不是普通三次样条？
3. LUT 是什么？为什么曲线可以用 LUT？
4. 为什么直方图均衡只对 HSV 的 V 通道做，而不分别均衡 RGB？
5. CLAHE 的“分块、裁剪、插值”分别解决什么问题？
6. 调色温后为什么要做亮度归一？如果不做会怎样？
7. USM 锐化公式是什么？为什么它会让噪点变明显？
8. 导向滤波和高斯模糊的关键区别是什么？
9. 为什么文字的字体大小要按图片长边缩放？
10. 水印在亮背景上为什么更淡？这个“自适应”发生在代码哪里？
11. 去雾中的 A 和 t 各代表什么？暗通道先验基于什么观察？
12. 你在前端加了一个滑杆，但后端完全没反应，请按顺序列出可能原因。

**参考答案（简明版）：**

1. `(高, 宽, 3)` 的 `np.ndarray`，`float32`，范围 `[0,1]`（`codec.py:11-18`）；
2. 防止控制点之间过冲、亮度倒挂，避免色带/伪影（`curve.py` Fritsch–Carlson 约束）；
3. 256 个输入值到输出值的映射表；曲线是点操作，每个输入只对应一个输出（`curve.py:79-99`）；
4. 三个通道分别均衡会改变比值导致偏色；只改 V 保持 H/S（`stages/equalize.py:16-24`）；
5. 分块：适应局部对比；裁剪：限制单块对比度、防噪声放大；插值：消除块边界（`equalize.py:31-77`）；
6. 红蓝增益不同会改变整体亮度；亮度归一让色温只改颜色、不明显改明暗（`stages/color.py:56-64`）；
7. `out = src + amount×(src − GaussianBlur(src))`；高频里既有边缘也有噪声，所以一起被放大（`filters.py:69-78`）；
8. 高斯对所有邻居平均，会糊边；导向滤波根据局部方差/协方差调整，平坦区平滑、边缘尽量保留（`filters.py:81-96`）；
9. 预览是 1024 长边、导出是原图；按比例缩放才能保持相对大小一致（`overlay.py:109-112`）；
10. 亮背景上白色水印对比小、容易看不清/抢眼；代码按落点平均亮度和 `alpha0*(1-0.6*luma)` 降低 alpha（`overlay.py:63-68,98-107`）；
11. A 是大气环境光颜色，t 是透射率；无雾户外图局部至少一个通道很暗，所以有雾时暗通道被抬高（`dehaze.py:33-45,54-79`）；
12. 前端字段/类型没改 → 后端 `schemas.py` 没加字段（`extra=ignore` 会静默忽略）→ `active()` 没判断新参数 → `signature()` 没包含新参数导致旧缓存 → 浏览器未刷新/请求失败（401、404）→ 只改了前端离线近似（`EditorStage.vue` 在线模式使用后端渲染图）。

### 13.2 接手检查清单

- [ ] 本地能跑起来：后端 8000、前端 5273，能注册/登录；
- [ ] 能跑通全量 `pytest -q`（当前 142 passed）和 `corepack pnpm build`；
- [ ] 能说清一次 `/api/v1/render` 从滑杆到图片的完整流程；
- [ ] 知道自己的 9 项分别对应哪个阶段、哪个算法文件、哪个测试；
- [ ] 能独立跑一遍第 3～10 章任意一章的“实验”，得到数据/截图；
- [ ] 知道改参数时要同步前端类型、后端 schema、阶段 `signature`、测试；
- [ ] 知道预览 1024 与导出原图的关系；
- [ ] 知道自己的功能是“写进像素”还是“仅预览叠加”（文字/水印都是写进像素）；
- [ ] 知道当前 `main` 的版本号和报告要记录它；
- [ ] 知道截至本文写作时未合入的 PR #11（光感/自由裁剪）不属于自己的 9 项，不要混淆；
- [ ] 需要改代码时开分支、跑测试、提交 PR，不直接改 `main`。

### 13.3 答辩时可能被追问的 8 个问题

1. **为什么曲线用 Fritsch–Carlson？** → 防止过冲，保证映射单调，避免色带。
2. **CLAHE 为什么分 8×8 块？** → 经验值：块太少退化成全局，块太多易出现局部噪声/块效应；项目固定 `TILES=8`，`clipLimit` 调节强度。
3. **为什么均衡后颜色不偏？** → 只在 HSV 的 V 通道做，H、S 不变。
4. **USM 和清晰度有什么不同？** → USM 用高斯提取高频，增强边缘；clarity 用大半径盒式滤波增强局部对比。
5. **导向滤波为什么能保边？** → 它用局部方差/协方差求线性系数，边缘处 `a` 大、平坦处 `a` 小，输出自适应。
6. **去雾为什么会偏色/有噪点？** → A 估计和 t 估计都是启发式；去雾放大了对比度/暗部噪声，可能导致颜色过饱和。
7. **水印如何保证不影响整体视觉？** → 只画局部（长边 2.2% 字号、1.5% 边距）、alpha 混合、亮背景自动降透明；没有画到的像素逐位不变。
8. **怎么证明代码正确？** → 列测试：曲线单调、CLAHE 插值、保边、水印范围/位置/亮度自适应、去雾对比度、导出接口冒烟；再补上自己的实验数据。

---

## 附录 A 你的 9 项功能与文件/测试对照

> 行号均按 `main @ bdc6450`；如果以后行号变了，用函数名搜索。

| 功能 | 后端阶段与算法（文件:行号） | 前端入口（文件:行号） | 主要测试（文件:行号） |
|---|---|---|---|
| 曲线 | `stages/curve.py:21-55`（active/复合 LUT/apply）；`algorithms/curve.py:18-111`（Interpolator/build_lut/apply_lut/is_identity） | `utils/curve.ts:10-91`；`stores/editor.ts:167-171`；`panels/CurvePanel.vue:34-72` | `test_curve.py:8-53`；`test_pipeline.py:114-120` |
| 直方图均衡 | `stages/equalize.py:8-24`；`algorithms/equalize.py:11-89`（hist_lut/clahe_channel/equalize_v） | `panels/AdjustPanel.vue:42-61`；默认值 `stores/editor.ts:43` | `test_equalize.py:8-65` |
| 色温 / 色调 | `stages/color.py:29-36,43-79`（active/apply；预设表 12-20） | `panels/ColorPanel.vue:24-31`；默认值 `stores/editor.ts:42` | `test_color.py:13-70` |
| 锐化 | `stages/filter.py:18-35`；`algorithms/filters.py:9-13,16-36,69-78`（高斯/USM） | `panels/DetailPanel.vue:10-14`；默认值 `stores/editor.ts:44` | `test_filters.py:34-53` |
| 平滑 | `stages/filter.py:22-23`；`algorithms/filters.py:39-66,81-96,99-140`（盒式/导向/自导向/降噪） | `panels/DetailPanel.vue:16-26`；默认值 `stores/editor.ts:44` | `test_filters.py:12-31,56-77` |
| 文字 | `stages/overlay.py:7-19`；`algorithms/overlay.py:15-34,50-60,71-80,109-133` | `panels/TextPanel.vue:14-52`；默认值 `stores/editor.ts:48` | `test_overlay.py:13-15,56-79` |
| 图像去雾 | `stages/dehaze.py:7-16`；`algorithms/dehaze.py:14-79`（暗通道/A/t/恢复） | `panels/AdvancedPanel.vue:12-23`；默认值 `stores/editor.ts:50` | `test_dehaze.py:8-48` |
| 可见水印 | `stages/overlay.py:7-19`；`algorithms/overlay.py:63-68,83-107,127-133` | `panels/AdvancedPanel.vue:25-58`；默认值 `stores/editor.ts:51` | `test_overlay.py:13-53` |

**文档结束。**

> 最后提醒：这份讲义的所有代码摘录都来自当前 `main @ bdc6450`。如果 teammate 合入了新功能，行号或测试数量可能变化；请以你实际运行 `pytest -q` 的结果和 `git log -1` 的输出为准。遇到看不懂的地方，最有效的办法是：把对应图片缩小到一张很小的图（比如 8×8），手算一个像素的变换，再和代码打印出来的数字对照——数字不会骗人。
