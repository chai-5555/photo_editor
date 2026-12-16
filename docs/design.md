# 修图系统设计文档

> 《数字信号与图像处理》实践作业 · 前后端分离在线修图系统
>
> 版本 v1.0 ｜ 2026-12-13 ｜ 状态：待评审 ｜ 远端仓库：`chai-5555/photo_editor`

**当前进度（2026-12-13）**

- ✅ 前端界面：三栏布局、9 类面板、曲线编辑器、直方图、撤销重做、步进输入、5 张实拍素材；
- ✅ 后端管线：`geometry → equalize → tone → curve → color → hsl → dehaze → filter → portrait → overlay`
  十个阶段全部实现，98 个 pytest 用例通过；预览与导出走同一条管线；
- ⬜ 待办：`crop.rect` 拖动裁剪框、DCT 盲水印（加分项）、实验矩阵 E1–E8。

---

## 目录

1. [需求分析](#1-需求分析)
2. [总体架构](#2-总体架构)
3. [操作栈与管线](#3-操作栈与管线)
4. [REST 接口契约](#4-rest-接口契约)
5. [算法设计](#5-算法设计)
6. [性能策略](#6-性能策略)
7. [目录结构](#7-目录结构)
8. [开发计划与分工](#8-开发计划与分工)
9. [测试与实验设计](#9-测试与实验设计)
10. [报告章节大纲](#10-报告章节大纲)
11. [风险与备案](#11-风险与备案)
12. [附录](#12-附录)

---

## 1. 需求分析

### 1.1 任务书拆解

任务书的三条硬性要求直接决定了架构：

| 任务书要求 | 系统上的体现 | 技术落点 |
| --- | --- | --- |
| 参考醒图 / Snapseed 完成基本 + 高级功能 | 15 个以上可调参数、9 类面板 | 操作栈 + 管线 |
| 前后端分离、必须使用框架 | 浏览器端 Vue 3，服务端 FastAPI | REST + JSON |
| 界面美观、功能完善 | 深色编辑器、实时预览、撤销重做 | 交互设计 + 缓存 |

任务书里 **没有** 要求：登录、云端作品库、分享链接、移动端适配。这些一律不做（见 1.5）。

### 1.2 功能清单与优先级

**基本功能（P0，全部必须完成）**

| 编号 | 功能 | 参数范围 | DSP 知识点 |
| --- | --- | --- | --- |
| F1 | 裁剪 / 旋转 / 镜像 | 比例、0/90/180/270° | 几何变换、插值 |
| F2 | 曝光 | EV ∈ [−2, 2] | 线性增益 |
| F3 | 亮度 | [−100, 100] | 点运算 |
| F4 | 对比度 | [−100, 100] | 线性拉伸 |
| F5 | 高光 / 阴影 | [−100, 100] | 分区 tone mapping |
| F6 | 曲线 | RGB + 3 通道，任意控制点 | 单调插值、LUT |
| F7 | 直方图均衡化 | 开关 + 强度 | CDF 变换、CLAHE |
| F8 | 饱和度 / 鲜艳度 | [−100, 100] | 颜色空间 |
| F9 | HSL | 8 色相 × 3 参数 | HSV/HSL |
| F10 | 锐化 | [0, 100] | USM、空域高通 |
| F11 | 平滑 / 降噪 | [0, 100] | 双边/导向滤波 |
| F12 | 色温 / 色调 | [−100, 100] | 白平衡、LAB |
| F13 | 文字 | 内容/字号/颜色/位置 | 字体渲染、alpha 混合 |

**高级功能（P1）**

| 编号 | 功能 | 要求 | DSP 知识点 |
| --- | --- | --- | --- |
| F14 | 去雾 | 独立强度调节，可对比 | 大气散射模型、暗通道先验 |
| F15 | 水印 | 可见、不影响整体观感 | alpha 混合 |
| F16 | 人脸检测 | 返回人脸框 | 积分图、Haar 级联 |
| F17 | 局部美颜 | **仅人脸区域**磨皮/美白 | 掩膜、保边滤波、羽化 |

**加分项（P2，时间允许再做）**

| 编号 | 功能 | 价值 |
| --- | --- | --- |
| F18 | 频域滤波页（FFT 低通/高通 + 频谱图） | 直接把课程的"数字信号"部分讲出来 |
| F19 | DCT 域盲水印 | 不可见水印，答辩亮点 |
| F20 | 预设保存 / 参数 JSON 导入导出 | 体现工程完整性 |

### 1.3 使用场景

唯一场景：**答辩现场，教师在演示笔记本上操作浏览器**。

由此推出三条非功能约束：

- 必须能离线启动（人脸检测用 OpenCV 自带的 Haar 模型，不依赖下载）；
- 单张 4000×3000 照片的预览响应必须肉眼可接受（目标 ≤ 300 ms）；
- 启动命令必须一条，不能现场 pip 装包。

### 1.4 非功能需求

| 指标 | 目标 | 说明 |
| --- | --- | --- |
| 预览延迟（1024 px，基础调节） | ≤ 150 ms | 含网络往返 |
| 预览延迟（含去雾/美颜） | ≤ 450 ms | 允许降级到 800 px |
| 导出耗时（4000 px） | ≤ 3 s | 全分辨率 |
| 单次会话内存占用 | ≤ 1.5 GB | 缓存上限 |
| 支持格式 | JPEG / PNG / WebP | EXIF 方向自动校正 |
| 最大输入 | 4096 × 4096 | 超出返回 413 |

### 1.5 非目标（明确不做）

- 不做用户系统、登录、注册；
- 不做云端作品库与分享链接；
- 不做移动端布局（只保证 1366×768 以上可正常使用）；
- 不做多图层合成、蒙版画笔（超出课程范围）。

### 1.6 约束条件

- 小组 2 人，四周（约 28 个工作日，两人合计约 160 人时）；
- 老师未指定语言与框架，允许使用 OpenCV，核心算法仍自研以保证答辩可解释；
- 允许联网（但人脸检测不依赖网络）。

---

## 2. 总体架构

### 2.1 架构图

```mermaid
flowchart TB
  subgraph FE["前端 · Vue 3 + TypeScript（浏览器）"]
    FE_UI["编辑器界面<br/>9 类面板 / 曲线 / 直方图"]
    FE_Store["Pinia 操作栈<br/>ops + 撤销重做"]
    FE_Canvas["预览画布<br/>前后对比 / 直方图绘制"]
    FE_UI --> FE_Store
    FE_Canvas --> FE_Store
  end

  subgraph BE["后端 · FastAPI + Python"]
    BE_Render["/api/v1/render"]
    BE_Export["/api/v1/export"]
    BE_Cache["节点缓存<br/>LRU + 前缀哈希"]
    BE_Pipe["像素管线<br/>float32 顺序执行"]
    BE_Algo["算法层<br/>tone / curve / color / filter / dehaze / beauty"]
    BE_Face["/api/v1/faces/detect"]
    BE_Haar["Haar 级联检测器"]
    BE_Render --> BE_Cache
    BE_Cache --> BE_Pipe
    BE_Pipe --> BE_Algo
    BE_Algo --> BE_Cache
    BE_Export --> BE_Pipe
    BE_Face --> BE_Haar
  end

  FE_Store -->|"POST /render {imageId, ops, maxSize:1024}"| BE_Render
  BE_Render -->|"200 {url, histogram, timeMs}"| FE_Canvas
  FE_Store -->|"POST /export"| BE_Export
```

### 2.2 关键决策：像素运算放后端

三个候选方案：

| 方案 | 交互延迟 | 算法实现成本 | 报告可信度 | 结论 |
| --- | --- | --- | --- | --- |
| A. 全部后端渲染（**采用**） | 100–300 ms（有缓存） | 低，numpy 直接对应公式 | 高，公式与代码一一对应 | ✅ |
| B. 前端 WebGL/Canvas 实时 | < 16 ms | 高，15+ 功能要写 shader | 低，难讲清实现 | ❌ |
| C. 前端实时预览 + 后端精修 | < 16 ms | 极高，两套实现需保持一致 | 中，但一致性难保证 | ❌（工期不允许） |

选 A 的核心理由是**课程项目里"讲清楚"比"跑得快"重要**：算法只有一份实现，报告里的伪代码、公式、耗时数据和答辩演示全部对得上。延迟问题用第 6 节的降采样 + 前缀缓存解决，实测在 1024 px 下可以做到"拖动即响应"的体验。

### 2.3 职责边界

| 能力 | 前端 | 后端 |
| --- | --- | --- |
| 参数组织与校验 | ✅ 产生 ops | ✅ 二次校验（防止非法参数） |
| 撤销 / 重做 | ✅ 操作栈快照 | ❌ |
| 像素运算 | ❌ | ✅ 全部 |
| 直方图统计 | 显示 | ✅ 计算（预览时一并返回） |
| 人脸检测 | 显示框 | ✅ 执行 |
| 导出 | 触发下载 | ✅ 编码 |
| 文件存储 | 上传 | ✅ 临时目录，会话结束清理 |

### 2.4 部署形态

本地单机、两进程：

```
uvicorn app.main:app --port 8000     # 后端
pnpm dev / pnpm preview --port 5273   # 前端
```

前端 `.env` 配置 `VITE_API_BASE=http://127.0.0.1:8000/api/v1`，后端开启 CORS 允许 `127.0.0.1:5273`。

答辩演示建议用 `pnpm build` 产物 + `uvicorn` 同时启动，避免 Vite 开发服务器在弱网机器上首次编译卡顿。

### 2.5 技术选型

| 层 | 选型 | 版本 | 理由 |
| --- | --- | --- | --- |
| 前端框架 | Vue 3（`<script setup>`） | 3.5 | 组合式 API 适合大量面板 |
| 构建 | Vite | 8.x | 冷启动快 |
| 状态 | Pinia | 4.x | 操作栈集中管理 |
| 语言 | TypeScript | 7.x | 契约类型化 |
| 后端框架 | FastAPI | 0.115+ | 自动生成 OpenAPI 文档，便于答辩展示 |
| 数值 | numpy | 2.x | 向量化，公式直译 |
| 图像 IO / 检测 | OpenCV（headless） | 4.x | 编解码、插值、人脸检测器 |
| 字体渲染 | Pillow | 12.x | ImageFont + 描边 |
| 测试 | pytest + hypothesis | — | 算法对拍 |

---

## 3. 操作栈与管线

### 3.1 设计原则

1. **操作栈是唯一真相**：前端不保存任何"渲染结果"，只保存参数；任何时刻把 ops 发给后端都能复现出同一张图。
2. **管线顺序固定**：参数按语义分组，执行顺序由后端写死，不随前端面板顺序变化。
3. **可缓存**：管线按阶段切分，每个阶段结束后可以命中缓存。

### 3.2 数据结构

```ts
// 前端与后端共享的契约（前端 src/types/ops.ts，后端 app/schemas.py 一一对应）
type Ops = {
  crop:     { rect?: [number, number, number, number]; ratio: string; rotate: 0|90|180|270; flipH: boolean; flipV: boolean }
  basic:    { exposure: number; brightness: number; contrast: number; highlights: number; shadows: number; saturation: number; vibrance: number }
  curve:    { channel: 'rgb'|'r'|'g'|'b'; points: Record<Channel, {x:number;y:number}[]> }
  equalize: { enabled: boolean; strength: number; clahe: boolean; clipLimit: number }
  color:    { temperature: number; tint: number; filterId: string; filterStrength: number }
  hsl:      { range: string; hue: Record<string, number>; saturation: Record<string, number>; luminance: Record<string, number> }
  detail:   { sharpen: number; denoise: number; clarity: number }
  advanced: { dehaze: number; watermark: { enabled, text, opacity, position } }
  portrait: { detected: boolean; smooth: number; whiten: number; slim: number; faceBox?: [number,number,number,number] }
  text:     { enabled: boolean; content: string; size: number; color: string; opacity: number; position: string }
}
```

约定：

- 所有滑块参数统一为 `int ∈ [−100, 100]`（百分比/偏移量），后端负责映射到物理量；
- 坐标一律**归一化**到 `[0,1]`，与分辨率解耦；
- 布尔开关表示"该步骤是否进入管线"，参数为 0 时等价于关闭（幂等）。

### 3.3 管线阶段顺序

执行顺序固定为 9 段，理由写在"为什么"一列：

| # | 阶段 | 做什么 | 为什么在这个位置 |
| --- | --- | --- | --- |
| 1 | decode | 解码、EXIF 方向归一、转 float32 | 后续全部在 [0,1] 浮点域 |
| 2 | geometry | 旋转 → 翻转 → 裁剪 → 插值 | 先几何后色调，避免在旋转插值上重复计算颜色 |
| 3 | equalize | 全局/CLAHE 均衡 | 改变整体分布，必须早于色调映射 |
| 4 | tone | 曝光 → 亮度 → 对比度 → 曲线 LUT → 高光阴影 | 都是点运算，可合并成一张 256 级 LUT |
| 5 | color | 白平衡 → HSL → 饱和度/鲜艳度 | 依赖 tone 后的亮度分布 |
| 6 | dehaze | 暗通道去雾 | 必须在锐化之前，否则雾的噪声被放大 |
| 7 | filter | 降噪 → 锐化（USM） | 锐化接近输出端，避免被后续平滑抹掉 |
| 8 | portrait | 检测 → 掩膜 → 磨皮 / 美白 / 瘦脸 | 需要干净的底图 |
| 9 | overlay | 水印 → 文字 | 属于合成层，最后做 |
| 10 | encode | 限幅、转 uint8、编码 | — |

**为什么顺序不能乱**：这些算子大多不可交换。例如先锐化再去雾，锐化会把雾的梯度当成细节放大，恢复出的图像出现光晕；先美颜再调色，掩膜外的肤色会被一起拉动。报告中要用一组对照图说明这一点。

### 3.4 管线执行伪代码

```python
STAGES = [geometry, equalize, tone, color, dehaze, filter, portrait, overlay]

def render(img: np.ndarray, ops: Ops, max_size: int | None) -> np.ndarray:
    img = decode_and_orient(img)                 # float32, [0,1], HxWx3
    if max_size:
        img = resize_long_edge(img, max_size)    # 预览降采样

    key_prefix = hashlib.sha256(f"{image_id}".encode()).hexdigest()
    for stage in STAGES:
        params = getattr(ops, stage.__name__)
        if is_noop(params):
            continue
        key = hashlib.sha256((key_prefix + canonical(params)).encode()).hexdigest()
        cached = cache.get(key)
        if cached is not None:
            img = cached
        else:
            img = stage(img, params)
            cache.put(key, img)
        key_prefix = key
    return encode(clip(img))
```

注意 `key_prefix` 是**级联**的：某一阶段命中缓存后，后续阶段的 key 包含"到此为止"的全部历史，因此只要改了第 5 个阶段，第 6 阶段之后的缓存自动失效，前面的继续命中。

### 3.5 数值约定

- 内部一律 `float32`，范围 `[0,1]`，通道顺序 `H×W×3`（RGB）；
- 仅在 `exposure` 与 `gamma` 上做"物理近似"（按线性域理解），其余点运算在 sRGB 编码域进行——这是工程折中，报告里需说明；
- 输出前 `np.clip(img, 0, 1) * 255` 转 `uint8`；
- 所有滤波在 `float32` 上做，避免 uint8 截断累积误差。

---

## 4. REST 接口契约

### 4.1 通用约定

- 前缀 `/api/v1`，全部返回 UTF-8 JSON（除图片字节接口）；
- 时间字段单位 ms，图片尺寸单位 px；
- 错误体统一：

```json
{ "code": "INVALID_OPS", "message": "curve.points 至少需要 2 个点", "detail": { "path": "ops.curve.points" } }
```

| HTTP | code | 场景 |
| --- | --- | --- |
| 400 | `INVALID_OPS` | 参数越界 / 结构不合法 |
| 404 | `IMAGE_NOT_FOUND` | imageId 过期或不存在 |
| 413 | `IMAGE_TOO_LARGE` | 超过 4096×4096 或 30 MB |
| 415 | `UNSUPPORTED_FORMAT` | 非 JPEG/PNG/WebP |
| 422 | `DECODE_FAILED` | 文件损坏 |
| 500 | `RENDER_FAILED` | 管线异常（带 traceId） |
| 504 | `RENDER_TIMEOUT` | 超过 20 s |

### 4.2 上传

```
POST /api/v1/images
Content-Type: multipart/form-data
file: <binary>

201 Created
{
  "imageId": "img_7f3a...",
  "width": 4000, "height": 3000,
  "format": "jpeg",
  "bytes": 3241120,
  "expiresAt": "2026-12-13T17:30:00+08:00"
}
```

后端把原图存到 `storage/{imageId}/original.{ext}`，解码后的缩略图缓存到内存。

### 4.3 预览渲染

```
POST /api/v1/render
{
  "imageId": "img_7f3a...",
  "ops": { ... },
  "maxSize": 1024,
  "quality": 82
}

200 OK
{
  "renderId": "rd_9c21...",
  "url": "/api/v1/renders/rd_9c21...",
  "width": 1024, "height": 768,
  "histogram": { "r": [...256], "g": [...], "b": [...] },
  "renderTimeMs": 87,
  "fromCache": false
}
```

- 返回 JSON 而非图片字节，好处是**直方图与渲染一次返回**，前端少一次往返；
- 图片通过 `GET /api/v1/renders/{renderId}` 取，响应带 `ETag`，二次请求返回 `304`；
- `histogram` 在 256 桶上统计，前端直接绘制。

### 4.4 导出

```
POST /api/v1/export
{ "imageId": "...", "ops": {...}, "options": { "format": "jpeg", "quality": 92, "maxSize": null } }

200 OK
Content-Type: image/jpeg
Content-Disposition: attachment; filename="photolab-edited.jpg"
X-Render-Time-Ms: 1834
<binary>
```

导出直接回流字节，前端用 `URL.createObjectURL` 触发下载。

### 4.5 人脸检测

```
POST /api/v1/faces/detect
{ "imageId": "img_7f3a...", "maxSize": 1024, "minNeighbors": 5, "scaleFactor": 1.12 }

200 OK
{
  "faces": [ { "x": 0.36, "y": 0.10, "w": 0.28, "h": 0.30, "score": 0.97 } ],
  "backend": "haar",
  "timeMs": 142
}
```

返回归一化坐标，前端直接乘以画布尺寸绘制。

### 4.6 其他

| 接口 | 用途 |
| --- | --- |
| `GET /api/v1/health` | 健康检查，返回 `{status, version}` |
| `GET /api/v1/images/{id}/thumb?max=320` | 素材条缩略图 |
| `DELETE /api/v1/images/{id}` | 主动清理（可选） |

### 4.7 交互时序

```mermaid
sequenceDiagram
  participant U as 用户
  participant FE as 前端
  participant BE as 后端
  participant C as 缓存

  U->>FE: 拖动"曝光"滑块（防抖 120ms）
  FE->>BE: POST /render (ops, maxSize=1024)
  BE->>C: 查前缀哈希
  alt 命中
    C-->>BE: 返回中间结果
  else 未命中
    BE->>BE: 从最近命中阶段开始重算
  end
  BE-->>FE: 200 {url, histogram, renderTimeMs}
  FE->>FE: 设置 img.src = url
  U->>FE: 抬起滑块
  FE->>FE: 350ms 后写入撤销快照
```

---

## 5. 算法设计

> 统一记号：输入 $I \in [0,1]^{H\times W\times3}$，$x,y$ 为像素坐标，$N$ 为像素数。所有公式都在 sRGB 编码域讨论（除特别标注）。

### 5.1 几何变换（F1）

**旋转 90° 的整数倍**不需要插值，用 `np.rot90` + 翻转即可，零损失。

**任意角度旋转 / 裁剪**用仿射变换 + 反向映射：

$$
\begin{pmatrix} x \\ y \\ 1 \end{pmatrix}
= T \cdot R \cdot S \cdot
\begin{pmatrix} x' \\ y' \\ 1 \end{pmatrix}
$$

对每个输出像素 $(x',y')$ 求源坐标，再插值：

- 双线性：$\;f(x,y) = (1-a)(1-b)f_{00} + a(1-b)f_{10} + (1-a)b f_{01} + ab f_{11}$，其中 $a=x-\lfloor x\rfloor,\; b=y-\lfloor y\rfloor$；
- 双三次：$4\times4$ 邻域 + 三次卷积核 $W(t)$，质量更好、慢约 3 倍。

实现上用 `cv2.warpAffine` 的 `INTER_LINEAR / INTER_CUBIC`，边界 `BORDER_REFLECT_101`。裁剪框以归一化 `rect=[x,y,w,h]` 保存，最后按原图分辨率还原。

### 5.2 点运算（F2–F5）

| 功能 | 公式 | 说明 |
| --- | --- | --- |
| 曝光 | $I' = I \cdot 2^{EV}$ | 等价于线性域的亮度倍增 |
| 亮度 | $I' = \mathrm{clip}(I + b,\ 0,\ 1)$ | $b$ 由滑块 −100..100 映射到 ±0.5 |
| 对比度 | $I' = \mathrm{clip}((I-0.5)\cdot c + 0.5)$ | $c = 1 + \text{contrast}/100$ |
| γ 校正 | $I' = I^{1/\gamma}$ | 用于"光感"微调 |

**高光 / 阴影**不是简单加减，而是按亮度加权的局部调整：

$$
w_{\text{sh}}(I) = (1 - \bar I)^2,\qquad
w_{\text{hl}}(I) = \bar I^{\,2}
$$

$$
I' = I + s_{\text{sh}}\cdot k \cdot w_{\text{sh}}(I)\cdot(1-I) + s_{\text{hl}}\cdot k \cdot w_{\text{hl}}(I)
$$

其中 $\bar I$ 为亮度（$0.2126R+0.7152G+0.0722B$），$k=0.22$。它与曲线共用同一张 LUT，保证映射连续。

### 5.3 曲线与 LUT（F6）

给定控制点 $(x_i,y_i)$，要生成一条**单调**映射，否则会出现色带与反转。采用 Fritsch–Carlson 单调三次 Hermite 插值：

1. 差分斜率：$d_i = \dfrac{y_{i+1}-y_i}{x_{i+1}-x_i}$；
2. 初始切线：$m_0=d_0,\; m_{n-1}=d_{n-2},\; m_i=\dfrac{d_{i-1}+d_i}{2}$；
3. 单调约束：若 $d_i=0$，则 $m_i=m_{i+1}=0$；否则令 $a=\dfrac{m_i}{d_i},\; b=\dfrac{m_{i+1}}{d_i}$，
   若 $a^2+b^2>9$，取 $\tau=\dfrac{3}{\sqrt{a^2+b^2}}$，则 $m_i \leftarrow \tau a d_i,\; m_{i+1}\leftarrow \tau b d_i$；
4. 求值（$h=x_{i+1}-x_i,\; t=\dfrac{x-x_i}{h}$）：

$$
S(x)= h_{00}y_i + h_{10}h\,m_i + h_{01}y_{i+1} + h_{11}h\,m_{i+1}
$$

$$
h_{00}=2t^3-3t^2+1,\quad h_{10}=t^3-2t^2+t,\quad h_{01}=-2t^3+3t^2,\quad h_{11}=t^3-t^2
$$

采样 256 点得到 LUT：$\text{LUT}[k] = \mathrm{round}(255\cdot S(k/255))$，之后整幅图只查表：

$$
I'[x,y,c] = \text{LUT}_c\big[\mathrm{round}(I[x,y,c]\cdot 255)\big]
$$

复杂度 $O(N)$，256 次插值只在参数变化时算一次。四个通道（RGB + 单通道）分别建表后按通道查表。

### 5.4 直方图与均衡化（F7）

**灰度直方图**：$n_k = \#\{p \mid I(p)=k\}$，归一化 $p_k = n_k/N$。

**全局均衡化**：

$$
s_k = (L-1)\sum_{j=0}^{k} p_j,\qquad I' = s_{I}
$$

直接对 RGB 三通道分别均衡会导致偏色，正确做法是转 HSV 只对 V 通道（或对亮度 Y）均衡。

**CLAHE**：把图像分成 $8\times8$ 个子块，每块独立算 CDF，用 `clipLimit` 截断直方图峰值（超出部分均摊），再对块边界做双线性插值消除块效应。它能显著改善雾天/逆光照片的局部对比度，作为去雾的对照算法。

**直方图返回**：预览渲染时顺带统计 256 桶三通道直方图，前端用平方根压缩绘制。

### 5.5 色彩调整（F8、F9、F12）

**饱和度**：在 HSV 空间缩放 S 分量，或与灰度做线性混合：

$$
I' = \bar I + k\,(I-\bar I),\qquad k = 1 + \frac{\text{sat}}{100}
$$

后者更快且保持亮度，采用它。**鲜艳度**（vibrance）对低饱和像素加权，避免肤色过饱和：

$$
k(p) = 1 + \frac{\text{vib}}{100}\cdot\big(1 - \mathrm{sat}(p)\big)
$$

**HSL 分区调整**：把色相环切成 8 段（红橙黄绿青蓝紫品红），每段中心 $h_i$，用余弦窗加权：

$$
w_i(h) = \max\left(0,\ \cos\left(\frac{\pi}{2}\cdot\frac{\Delta(h,h_i)}{\Delta_{\max}}\right)\right)
$$

$\Delta$ 为色相环上的环形距离，$\Delta_{\max}=30°$。对每段分别施加 $\Delta h,\Delta s,\Delta l$ 后按权重混合，相邻段平滑过渡，避免调色产生色带（这是"分色相调色"和"整体调色"的本质区别）。

**色温 / 色调**：先在 LAB 空间做 a/b 偏移（视觉均匀），再用灰世界白平衡做自动校正：

$$
\text{gain}_c = \frac{\bar G}{\bar c},\qquad c\in\{R,G,B\}
$$

色温滑块在 LAB 的 b\* 上偏移、色调在 a\* 上偏移，转换公式：

$$
\text{RGB}\to\text{XYZ}\to L^*a^*b^* \to \text{XYZ} \to \text{RGB}
$$

### 5.6 空域滤波（F10、F11）

**高斯核**（可分离，先横后竖，$O(Nr)$ 而非 $O(Nr^2)$）：

$$
G(x,y)=\frac{1}{2\pi\sigma^2}e^{-\frac{x^2+y^2}{2\sigma^2}} = g(x)\,g(y)
$$

**USM 锐化**：

$$
I' = I + a\cdot\big(I - G_\sigma * I\big)
$$

$a$ 为强度，$\sigma$ 随半径变化；可加阈值 $T$ 只锐化强边缘：仅当 $|I-G_\sigma*I|>T$ 时生效。

**双边滤波**（保边平滑）：

$$
I'(p) = \frac{1}{W_p}\sum_{q\in\Omega} G_{\sigma_s}(\|p-q\|)\,G_{\sigma_r}\big(|I(p)-I(q)|\big)\,I(q)
$$

$$
W_p = \sum_{q\in\Omega} G_{\sigma_s}(\|p-q\|)\,G_{\sigma_r}\big(|I(p)-I(q)|\big)
$$

复杂度 $O(N r^2)$，1024 px、$r=9$ 时约 40–60 ms（OpenCV 的 `bilateralFilter` 已高度优化）。

**导向滤波**（$O(N)$，替代双边做磨皮，避免梯度反转）：

$$
a_k = \frac{\frac{1}{|\omega|}\sum_{i\in\omega_k}I_i p_i - \mu_k \bar p_k}{\sigma_k^2+\varepsilon},
\qquad b_k = \bar p_k - a_k\mu_k
$$

$$
q_i = \bar a_i I_i + \bar b_i
$$

其中 $I$ 为导向图（这里取原图），$p$ 为输入（原图），$\bar a_i,\bar b_i$ 为窗口内均值。

### 5.7 去雾（F14）

采用 He 等人 2009 年的暗通道先验。**大气散射模型**：

$$
I(x) = J(x)\,t(x) + A\big(1-t(x)\big)
$$

- $I$：观测图像，$J$：无雾图像，$A$：大气光，$t$：透射率。

**暗通道**：

$$
J^{\text{dark}}(x) = \min_{c\in\{R,G,B\}}\left(\min_{y\in\Omega(x)} J^c(y)\right)
$$

无雾图像的暗通道接近 0（至少一个通道很暗）。

**估计透射率**（$\omega$ 保留少量雾，取 0.95）：

$$
\tilde t(x) = 1 - \omega \cdot \min_{c}\left(\min_{y\in\Omega(x)}\frac{I^c(y)}{A^c}\right)
$$

**估计大气光** $A$：取暗通道中最亮的 0.1% 像素，回到原图取这些位置的平均颜色。

**引导滤波细化** $\tilde t$，去除块效应（窗口 $r=40$，$\varepsilon=10^{-3}$）。

**恢复**（$t_0=0.1$ 防止除零）：

$$
J(x) = \frac{I(x)-A}{\max\big(t(x),t_0\big)} + A
$$

参数：暗通道窗口 15×15、$\omega=0.95$、$t_0=0.1$，引导滤波窗口 $r=40$、$\varepsilon=10^{-3}$。强度滑块映射到 $\omega\in[0,0.95]$：$\omega=0$ 即关闭。

复杂度：最小值滤波可用 `cv2.erode` 实现，1024 px 全流程约 120–200 ms。

**对照组**：CLAHE、Retinex（MSRCR）、直接对比度拉伸，报告中给出 PSNR/SSIM/信息熵对比表。

### 5.8 人脸检测（F16）

**Haar 级联**（离线、免模型下载、原理可讲）：

1. **积分图**：$\text{ii}(x,y)=\sum_{x'\le x,\ y'\le y} I(x',y')$，任意矩形和 = 四个角点加减，$O(1)$；
2. **Haar 特征**：黑白矩形对，特征值 = 白区均值 − 黑区均值；
3. **AdaBoost 弱分类器**：每个特征配一个阈值，加权组合成强分类器；
4. **级联**：前几层拒绝大部分背景窗口，只有少数进入后续层，形成"由粗到细"的检测流程。

OpenCV 自带 `haarcascade_frontalface_default.xml`，调用：

```python
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
faces = face_cascade.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(48, 48))
```

**备选**：`cv2.dnn` + ResNet-10 SSD（精度更高，需要模型文件，只有联网环境可用）。设计上做接口抽象，`backend` 字段区分。

**输出**：归一化矩形，前端画框。

### 5.9 局部美颜（F17）

**核心要求：只改人脸，其他像素一个都不能动。** 流程：

```mermaid
flowchart LR
  A["检测框 [x,y,w,h]"] --> B["椭圆掩膜 M0"]
  B --> C["高斯羽化 M = G_σ * M0"]
  C --> D["掩膜内保边平滑"]
  D --> E["掩膜内提亮/美白"]
  E --> F["掩膜外原样合成<br/>I' = M·f(I) + (1-M)·I"]
```

**掩膜**：在检测框内画椭圆（人脸近似椭圆），二值化后做高斯羽化，$\sigma = 0.02\cdot\min(W,H)$，保证边缘自然过渡（硬掩膜会留下明显"塑料脸"边界）。

**磨皮（频率分离）**：

$$
L = \text{Guided}(I,\ r=8,\ \varepsilon=10^{-2}),\qquad H = I - L
$$

$$
I' = \text{Guided}(L,\ r=12,\ \varepsilon=10^{-1}) + k\,H,\qquad k = 1 - 0.6\cdot\frac{\text{smooth}}{100}
$$

即"低频更平滑、高频按比例保留"，既能去掉痘印又不糊掉五官边缘。

**美白**：在 LAB 的 L 通道上做提亮曲线，$\alpha$ 为强度：

$$
L' = L + \alpha\,(1-L)\,(0.6+0.4L)
$$

同时轻微提升 a\*（气色），但限制幅度避免偏红。

**瘦脸（局部 warp）**：以检测框中心 $c$ 为圆心、$R=0.55\cdot w$ 为半径，做向内收缩的反向映射：

$$
p = c + \frac{q-c}{1 - s\left(1-\frac{\|q-c\|}{R}\right)^2},\qquad \|q-c\|<R
$$

$s$ 由滑块控制（0–0.08）。只对检测框内区域做重采样，框外保持原坐标。

**合成**：$I' = M\cdot \tilde I + (1-M)\cdot I$，$M$ 为羽化掩膜。

### 5.10 水印（F15）

可见水印：文字/Logo 以 alpha 混合写入：

$$
I' = \alpha\,W + (1-\alpha)\,I
$$

**自适应透明度**：按水印区域的局部亮度调整，保证"看得见但不抢眼"：

$$
\alpha = \alpha_0\cdot\big(1 - 0.5\cdot|L_{\text{local}} - L_{\text{wm}}|\big)
$$

$\alpha_0$ 由滑块控制（默认 0.18），$L_{\text{local}}$ 为水印位置的局部亮度，$L_{\text{wm}}$ 为水印颜色亮度。亮背景上自动降低透明度。

**加分项：DCT 盲水印**。8×8 分块 DCT，修改中频系数（如 (3,4)、(4,3)）嵌入伪随机序列：

$$
C'_{u,v} = C_{u,v} + \alpha\, w_k,\qquad w_k\in\{-1,+1\}
$$

提取时用相同序列做相关检测。报告里可与"可见水印"形成"空域/频域"两组实验。

### 5.11 文字渲染（F13）

用 Pillow 在 RGBA 画布上渲染：`ImageFont.truetype` + `ImageDraw.text`，支持描边（先画偏移的描边色再画主体）。九宫格定位按归一化坐标计算，字号按图像长边缩放，保证不同分辨率下视觉一致。

---

## 6. 性能策略

### 6.1 预览降采样

预览统一把长边缩到 **1024 px**（可配置到 800/1280）。图像数据量降为原图的 1/6~1/15，是所有优化里收益最大的。

### 6.2 节点缓存

- 键：`sha256(imageId + 级联前缀哈希)`；
- 存储：`OrderedDict` 做 LRU，限制 **条目数 200 / 总字节 512 MB**；
- 失效：切换图片、修改更早阶段时自动失效（因为哈希变了）；
- 命中率估算：连续拖动同一滑块时，前面阶段全部命中，只重算当前阶段。

### 6.3 numpy 向量化要点

| 做法 | 收益 |
| --- | --- |
| 整幅图矩阵运算，禁止 Python 双层循环 | 10–100× |
| LUT 用 `np.take` / 花式索引 | 5× |
| 卷积用 `cv2.filter2D` / 可分离 `sepFilter2D` | 3–5× |
| 避免 `float64`，全程 `float32` | 内存减半 |
| 少用 `np.roll`、`np.where` 嵌套 | 减少临时数组 |
| 大图分块处理（tile）控制峰值内存 | 防止 OOM |

### 6.4 并发与超时

- FastAPI 用 `run_in_threadpool` 执行 CPU 密集任务（numpy 会释放 GIL，多请求可并行）；
- 单请求 20 s 超时，返回 504；
- 导出请求单独队列，避免预览被导出阻塞。

### 6.5 性能预算

实测环境：笔记本 CPU、Python 3.12 + numpy 2.3，预览 1024×735（长边 1024）。

| 操作 | 目标 | 实测 |
| --- | --- | --- |
| 点运算 + LUT（tone） | ≤ 15 ms | 9 ms |
| 直方图统计 | ≤ 8 ms | 6 ms |
| 全局均衡化（HE） | — | 128 ms |
| CLAHE（8×8 分块） | — | 160 ms |
| HSL 分区调整 | — | 174 ms |
| 色彩 + 预设滤镜 | — | 44 ms |
| USM 锐化（σ≈1.6） | ≤ 35 ms | 101 ms |
| 导向滤波降噪（4× 下采样） | ≤ 60 ms | 59 ms |
| 清晰度（盒式局部对比） | — | 55 ms |
| 细节三件套全开 | ≤ 250 ms | 230 ms |
| 暗通道去雾（透射率 1/2 分辨率估计） | ≤ 200 ms | 182 ms |
| 人脸检测（Haar，640 px，预热后） | ≤ 150 ms | 125 ms |
| 美颜全流程（ROI 内计算） | ≤ 250 ms | 77 ms |
| 水印 / 文字（Pillow 写入像素） | — | 97 / 111 ms |
| 导出 4000 px | ≤ 3 s | 待测 |

**首次全开约 760 ms，之后每次改动只重算受影响阶段**：例如只拖 HSL 滑块，前面五个阶段全部命中缓存，
实际约 200 ms。降采样与级联缓存是达成交互体验的两个关键手段。

---

## 7. 目录结构

```
photo_editor/
├── frontend/                     # 现有 photo-editor 仓库内容迁入
│   ├── src/
│   │   ├── api/                  # 新增：HTTP 客户端与类型
│   │   │   ├── client.ts
│   │   │   └── types.ts
│   │   ├── components/           # 已有：布局 + 面板
│   │   ├── stores/editor.ts      # 已有：操作栈
│   │   └── ...
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI 入口、CORS、路由注册
│   │   ├── config.py             # 常量：缓存上限、超时、路径
│   │   ├── schemas.py            # 与前端共享的 ops 契约（Pydantic）
│   │   ├── routers/
│   │   │   ├── images.py         # 上传、缩略图
│   │   │   ├── render.py         # 预览渲染
│   │   │   ├── export.py         # 导出
│   │   │   └── faces.py          # 人脸检测
│   │   ├── pipeline/
│   │   │   ├── engine.py         # 阶段调度 + 缓存
│   │   │   ├── cache.py          # LRU
│   │   │   └── stages/
│   │   │       ├── geometry.py
│   │   │       ├── equalize.py
│   │   │       ├── tone.py
│   │   │       ├── color.py
│   │   │       ├── dehaze.py
│   │   │       ├── filter.py
│   │   │       ├── portrait.py
│   │   │       └── overlay.py
│   │   ├── algorithms/
│   │   │   ├── curve.py          # 单调三次插值 → LUT
│   │   │   ├── histogram.py      # 统计、均衡、CLAHE
│   │   │   ├── colorspace.py     # RGB/HSV/LAB
│   │   │   ├── filters.py        # 高斯、USM、双边、导向
│   │   │   ├── dark_channel.py   # 暗通道先验
│   │   │   └── face.py           # Haar 检测 + 掩膜
│   │   └── storage.py            # 临时文件管理
│   ├── tests/
│   │   ├── test_curve.py
│   │   ├── test_filters.py       # 与 OpenCV 对拍
│   │   └── test_pipeline.py
│   ├── benchmarks/
│   │   └── run_bench.py          # 生成耗时表
│   ├── requirements.txt
│   └── README.md
├── docs/
│   ├── design.md                 # 本文档
│   └── screenshots/
├── scripts/
│   ├── dev.sh                    # 同时起前后端
│   └── bench.sh
└── README.md
```

> 迁移方式：把现有前端仓库内容整体移到 `frontend/`，`main` 保留历史；新目录一次性迁移，单独一个 PR，便于回滚。

---

## 8. 开发计划与分工

### 8.1 四周里程碑

| 周次 | 目标 | 交付物 | 验收标准 |
| --- | --- | --- | --- |
| W1 | 打通链路 | 后端骨架 + 上传/渲染/导出接口；前端接真实接口 | 上传图片 → 调滑块 → 看到后端渲染结果 |
| W2 | 基本功能完成 | 几何、点运算、曲线、直方图均衡、色彩、滤波 | 任务书基本功能逐项通过 |
| W3 | 高级功能完成 | 去雾、人脸检测、局部美颜、水印、文字 | 高级功能逐项通过，掩膜外像素完全不变 |
| W4 | 优化与材料 | 缓存优化、单元测试、实验数据、报告、答辩 PPT | 耗时表与质量表齐全，演示脚本跑通 |

### 8.2 两人分工

| 成员 | 负责模块 | 报告侧重 | 答辩主讲 |
| --- | --- | --- | --- |
| A | 前端全部、接口联调、部署脚本、Demo 素材 | 系统设计、交互设计、工程实现（第 3、4 章） | 系统演示与架构 |
| B | 后端管线、全部算法、测试与性能 | 算法原理、公式推导、实验分析（第 5、6 章） | 算法问答 |

**共同**：需求分析、实验数据采集、答辩排练。

> 注意：任务书要求"报告必须一人一份"，公共章节（摘要、系统设计）不能三份雷同，两人分别从"系统与交互"和"算法与实验"两个视角组织。

### 8.3 协作规范

- 分支：`main` 主干，功能走 `feat/xxx`，修复走 `fix/xxx`，每个分支一个 PR；
- 提交：Conventional Commits（`feat(pipeline): ...`、`fix(dehaze): ...`）；
- 接口变更必须先改 `docs/design.md` 第 4 节，再改两端代码；
- 每周一次合并到 `main`，保持随时可演示。

---

## 9. 测试与实验设计

### 9.1 单元测试

| 测试 | 方法 | 通过标准 |
| --- | --- | --- |
| 曲线 LUT | 与手算样条对比 | 最大绝对误差 ≤ 1/255 |
| 直方图均衡 | 与 `cv2.equalizeHist` 对比 | 最大绝对误差 ≤ 2/255 |
| 高斯/双边滤波 | 与 `cv2.GaussianBlur / bilateralFilter` 对比 | 最大绝对误差 ≤ 2/255 |
| 暗通道去雾 | 与论文复现结果对比 + 人工目检 | 无块效应、无过曝 |
| 掩膜外不变 | 直接做像素差 | 掩膜外像素差 = 0 |
| 幂等性 | 参数为 0 时渲染结果与原图对比 | PSNR = ∞ |

### 9.2 质量指标

$$
\text{MSE} = \frac{1}{MN}\sum_{i=1}^{M}\sum_{j=1}^{N}\big(I(i,j)-\hat I(i,j)\big)^2
$$

$$
\text{PSNR} = 10\log_{10}\frac{255^2}{\text{MSE}}
$$

$$
\text{SSIM}(x,y)=\frac{(2\mu_x\mu_y+C_1)(2\sigma_{xy}+C_2)}{(\mu_x^2+\mu_y^2+C_1)(\sigma_x^2+\sigma_y^2+C_2)}
$$

去雾效果还可以加**信息熵** $H=-\sum_k p_k\log_2 p_k$ 与**平均梯度**（越大越清晰、但过大意味着过增强）。

### 9.3 实验矩阵（报告第 6 章的数据来源）

| 编号 | 实验 | 产出 |
| --- | --- | --- |
| E1 | 各功能与 OpenCV 参考实现对拍 | 表：最大绝对误差、耗时 |
| E2 | 预览/导出耗时（1024 / 2048 / 4000，20 次均值） | 表 + 折线图 |
| E3 | 去雾对比：DCP / CLAHE / Retinex / 拉伸 | 表：PSNR、SSIM、信息熵、平均梯度；图：4 组前后对照 |
| E4 | 去雾参数敏感性：$\omega\in[0,0.95]$、窗口 $\in[7,31]$ | 图：信息熵随参数变化 |
| E5 | 美颜：掩膜内/外像素差、高频能量变化 | 表 + 图 |
| E6 | 人脸检测：Haar vs DNN 的召回率与耗时 | 表（若能下载模型） |
| E7 | 缓存命中率与端到端延迟 | 表：连续拖动 100 次的平均耗时 |
| E8 | 管线顺序消融：先去雾后锐化 vs 反过来 | 图：光晕对比 |

### 9.4 耗时测量方法

```python
import time, numpy as np
def bench(fn, n=20, warmup=3):
    for _ in range(warmup): fn()
    ts = []
    for _ in range(n):
        t0 = time.perf_counter(); fn(); ts.append(time.perf_counter() - t0)
    return float(np.mean(ts))*1000, float(np.std(ts))*1000
```

报告里统一用"均值 ± 标准差"，并注明测量机器配置（CPU 型号、内存、Python 版本）。

---

## 10. 报告章节大纲

| 章节 | 内容 | 建议篇幅 | 配图 |
| --- | --- | --- | --- |
| 摘要 | 系统做了什么、用了什么方法、得到了什么量化结果 | 300 字 | — |
| 1 引言 | 修图软件现状、课程意义、本文工作 | 1 页 | 醒图/Snapseed 截图 |
| 2 相关技术 | 数字图像基础、颜色空间、空域滤波、暗通道先验、Haar 检测 | 2–3 页 | 原理示意图 |
| 3 系统设计 | 需求分析、总体架构、模块划分、接口设计、数据库/存储 | 3 页 | 架构图、时序图、界面截图 |
| 4 算法实现 | 逐功能讲公式 + 伪代码 + 实现要点（本文档第 5 章可直接展开） | 6–8 页 | 公式、前后对比图 |
| 5 系统实现与调试 | 开发环境、关键代码、遇到的问题与解决（详见 10.1） | 3 页 | 代码片段、报错截图 |
| 6 实验与分析 | E1–E8 的数据与解读 | 4 页 | 表格 + 折线图 + 对比图 |
| 7 结论 | 完成情况、不足、改进方向 | 1 页 | — |
| 参考文献 | He 2009 / Tomasi 1998 / He 2010 / Viola-Jones 2001 / Zuiderveld 1994 / Fritsch-Carlson 1980 | 1 页 | — |
| 附录 | 核心代码、接口文档、运行说明 | — | — |

### 10.1 "调试情况"素材（任务书明确要求）

写报告时务必记录以下真实问题（现在就开始记）：

1. **通道顺序**：OpenCV 是 BGR、Pillow 是 RGB，混用导致颜色反转；
2. **uint8 截断**：中间结果用 uint8 存储导致严重精度损失，改为 float32；
3. **EXIF 方向**：手机照片横竖颠倒，用 `ImageOps.exif_transpose` 统一；
4. **缓存 key 设计**：最初只用整条 ops 哈希，改一个滑块全部失效，改为级联前缀哈希；
5. **掩膜边界**：硬掩膜出现"塑料脸"边界，加高斯羽化后消失；
6. **暗通道块效应**：直接四舍五入透射率图出现方块，加引导滤波后平滑。

---

## 11. 风险与备案

| 风险 | 概率 | 影响 | 应对 |
| --- | --- | --- | --- |
| 大图渲染超时 | 中 | 演示卡顿 | 预览强制 1024；导出异步 + 进度提示 |
| 现场网络不通 | 中 | 无法装包 | 提前 `pip download`，准备离线 wheel 目录 |
| OpenCV 安装失败 | 低 | 后端起不来 | 锁定 `opencv-python-headless==4.x`，提供 Dockerfile |
| 人脸检测漏检 | 中 | 美颜无效 | 提供"手动框选"兜底；调 `scaleFactor/minNeighbors` |
| 组员时间冲突 | 高 | 进度落后 | 模块解耦，A/B 可并行；每周一次对齐 |
| 算子顺序争议 | 低 | 效果异常 | 用 E8 消融实验定胜负 |

---

## 12. 附录

### 12.1 术语表

| 术语 | 含义 |
| --- | --- |
| 操作栈（Ops） | 前端产生的全部编辑参数，JSON 表示 |
| 管线（Pipeline） | 后端按固定顺序执行的算法链 |
| 节点缓存 | 管线每一阶段输出的中间结果缓存 |
| LUT | 查找表，把输入值映射为输出值 |
| USM | Unsharp Mask，反锐化掩模 |
| DCP | Dark Channel Prior，暗通道先验 |
| CLAHE | 限制对比度自适应直方图均衡 |
| 掩膜（Mask） | 标记"哪些像素参与处理"的权重图 |

### 12.2 参考文献

1. He K., Sun J., Tang X. *Single Image Haze Removal Using Dark Channel Prior*. CVPR 2009 / TPAMI 2011.
2. Tomasi C., Manduchi R. *Bilateral Filtering for Gray and Color Images*. ICCV 1998.
3. He K., Sun J., Tang X. *Guided Image Filtering*. ECCV 2010.
4. Viola P., Jones M. *Rapid Object Detection using a Boosted Cascade of Simple Features*. CVPR 2001.
5. Zuiderveld K. *Contrast Limited Adaptive Histogram Equalization*. Graphics Gems IV, 1994.
6. Fritsch F., Carlson R. *Monotone Piecewise Cubic Interpolation*. SIAM J. Numer. Anal., 1980.
7. Gonzalez R., Woods R. *Digital Image Processing*, 4th ed.

### 12.3 变更记录

| 版本 | 日期 | 变更 |
| --- | --- | --- |
| v1.0 | 2026-12-13 | 初版：需求、架构、接口、算法、计划 |
