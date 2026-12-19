# 光感与自由裁剪 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 PhotoLab 补齐任务书要求的「光感」滑杆与可交互的「自由裁剪」，并把根 README 与 backend/README 同步到当前状态。

**Architecture:** 光感复用现有 `tone` 阶段：`BasicOps` 增加 `light`，按 γ 校正实现；自由裁剪复用后端已有的归一化 `CropOps.rect`，前端新增选区/手柄交互与合成逻辑（在当前预览上继续裁剪时把选区与已有 rect/ratio 合成为绝对 rect）。

**Tech Stack:** Python 3.10+/FastAPI/numpy/pytest；Vue 3 + TypeScript + Vite + Pinia（Pointer Events 实现裁剪框）。

**Spec:** `docs/superpowers/specs/2026-12-19-light-freecrop-design.md`

## Global Constraints

- 光感算法固定为：`gamma = 2 ** (clamp(light, -100, 100) / 100 * 0.7)`；`light != 0` 时 `out = clip(out, 0, 1) ** (1 / gamma)`；`light=0` 不改变行为；在 tone 阶段的 exposure/brightness/contrast 之后、highlights/shadows 之前执行。
- 后端 `CropOps.rect` 语义与阶段顺序（rotate/flip → rect → ratio）不变；前端 `applyCropDraft` 必须按同一顺序合成，保证所见即所得。
- 不新增第三方依赖；不修改账号/部署配置；不向 PUBLIC 仓库提交服务器 IP/域名/密码。
- 保持现有 137 个后端测试全绿；本计划新增 5 个测试后为 142。
- 前端无自动化测试框架：以 `corepack pnpm build` + 浏览器验收为准；UI 沿用现有深色主题和 `.btn`/`.chip` 等样式。
- 所有命令在仓库根目录执行：后端 `& .venv\Scripts\python.exe -m pytest -q`，前端 `corepack pnpm build`。

## Review Focus

- 光感边界：`light=0` 恒等、±1000 被 clamp 成 ±100、纯黑/纯白端点保持不变；由 Task 1 的 `test_light_positive_brightens_midtones_and_preserves_endpoints`、`test_light_negative_darkens_midtones`、`test_light_clamps_to_range` 覆盖。
- 光感与其他 tone 参数叠加：输出仍在 [0,1] 且 dtype 为 float32；由 Task 1 更新现有 `test_output_in_range`（加入 `light=50`）覆盖。
- 已有比例/自由裁剪上继续裁剪不偏位：合成函数必须按 rotate/flip→rect→ratio 顺序；Task 3 提供纯函数 `composeCropRect`，Task 7 浏览器验收逐项检查「比例裁剪后自由裁剪」「自由裁剪后再自由裁剪」。
- 极小手柄拖动与越界：选区必须限制在 [0,1]，宽高不小于显示框约 16px；Task 4 的 CropOverlay 实现 clamp/min-size，Task 7 浏览器验收拖到画布外与单点点击。
- 状态清理：切换工具/切换图片/撤销重做/重置面板/退出登录后未提交的 cropDraft 消失，不带到下一张图或下一个用户；Task 3 加入清理 hook，Task 7 浏览器验收。

---

### Task 1: 后端「光感」（γ 校正）

**Files:**
- Modify: `backend/app/schemas.py`（`BasicOps`）
- Modify: `backend/app/pipeline/stages/tone.py`
- Modify: `backend/tests/test_tone.py`
- Modify: `backend/tests/test_api.py`

**Interfaces:**
- Produces: `BasicOps.light: int = 0`；`tone.apply/active/signature` 支持 `light`；不新增函数。
- Consumes: 现有 `BasicOps`、`Ops`、`tone.apply(img, ops)`。

- [ ] **Step 1: 写失败测试** `backend/tests/test_tone.py` 追加：

```python
def test_light_positive_brightens_midtones_and_preserves_endpoints():
    img = np.array([[[0.0] * 3, [0.25] * 3, [0.5] * 3, [1.0] * 3]], dtype=np.float32)
    gamma = 2 ** (100 / 100 * 0.7)
    out = tone.apply(img, make_ops(light=100))
    assert np.allclose(out[0, 0], 0.0, atol=1e-6)
    assert np.allclose(out[0, 3], 1.0, atol=1e-6)
    assert np.allclose(out[0, 1], 0.25 ** (1 / gamma), atol=1e-5)
    assert np.allclose(out[0, 2], 0.5 ** (1 / gamma), atol=1e-5)
    assert np.allclose(tone.apply(img, make_ops(light=0)), img, atol=1e-6)

def test_light_negative_darkens_midtones():
    img = np.full((4, 4, 3), 0.5, dtype=np.float32)
    gamma = 2 ** (-100 / 100 * 0.7)
    out = tone.apply(img, make_ops(light=-100))
    assert np.allclose(out, 0.5 ** (1 / gamma), atol=1e-5)
    assert float(out.mean()) < 0.5

def test_light_clamps_to_range():
    img = gradient()
    assert np.allclose(tone.apply(img, make_ops(light=1000)), tone.apply(img, make_ops(light=100)))
    assert np.allclose(tone.apply(img, make_ops(light=-1000)), tone.apply(img, make_ops(light=-100)))

def test_light_activates_tone_stage():
    assert tone.active(make_ops(light=1))
    assert not tone.active(make_ops())
```

并把现有 `test_output_in_range` 的 `make_ops(...)` 改为 `make_ops(exposure=80, brightness=70, contrast=60, saturation=90, light=50)`。

`backend/tests/test_api.py` 追加（复用现有 `client`、`upload`、`image_bytes`）：

```python
def test_light_runs_through_api(client, image_bytes):
    meta = upload(client, image_bytes)
    resp = client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {"basic": {"light": 80}}, "maxSize": 256})
    assert resp.status_code == 200, resp.text
    assert resp.json()["appliedStages"] == ["tone"]
```

- [ ] **Step 2: 运行确认失败**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_tone.py backend/tests/test_api.py::test_light_runs_through_api` → `BasicOps` 不接受 `light`（ValidationError/失败）。
- [ ] **Step 3: 实现**：
  - `schemas.py` 的 `BasicOps` 加 `light: int = 0`（放在 exposure 前或后均可，字段名必须是 `light`）。
  - `tone.active` 的 any 元组加入 `b.light`。
  - `tone.apply` 在对比度计算之后、highlights/shadows 处理之前：
    ```python
    if b.light:
        light = max(-100, min(100, int(b.light)))
        gamma = 2.0 ** (light / 100.0 * 0.7)
        out = np.power(np.clip(out, 0.0, 1.0), np.float32(1.0 / gamma))
    ```
    注意 `light=0` 时不要触碰 `out`，保证现有行为完全不变。
- [ ] **Step 4: 运行通过**：`& .venv\Scripts\python.exe -m pytest -q backend/tests/test_tone.py backend/tests/test_api.py` → 全绿（全套应为 142 passed）。
- [ ] **Step 5: 提交**

```bash
git add backend/app/schemas.py backend/app/pipeline/stages/tone.py backend/tests/test_tone.py backend/tests/test_api.py
git commit -m "feat: 后端 tone 阶段增加光感 γ 校正"
```

---

### Task 2: 前端「光感」滑杆与本地模拟

**Files:**
- Modify: `src/types/index.ts`（`BasicOps`）
- Modify: `src/utils/curve.ts`（`buildLut`）
- Modify: `src/stores/editor.ts`（默认 ops + buildLut 调用）
- Modify: `src/components/panels/AdjustPanel.vue`

**Interfaces:**
- Produces: `BasicOps.light: number`；`buildLut(points: CurvePoint[], shadows = 0, highlights = 0, light = 0): Uint8ClampedArray`。
- Consumes: 现有 `buildLut`、`SliderRow`、`createDefaultOps`。

- [ ] **Step 1:** `types/index.ts` 的 `BasicOps` 加 `light: number`；`editor.ts` 的 `createDefaultOps().basic` 加 `light: 0`；`AdjustPanel.vue` 的「光影」组在亮度之后加 `<SliderRow v-model="store.ops.basic.light" label="光感" />`（其余滑杆顺序不变）。
- [ ] **Step 2:** `utils/curve.ts` 的 `buildLut` 增加第 4 个参数 `light = 0`：在 `let v = f(t)` 之后、shadows/highlights 之前，若 `light` 非零则
  `const l = Math.max(-100, Math.min(100, light)); const gamma = Math.pow(2, (l / 100) * 0.7); v = Math.pow(Math.min(1, Math.max(0, v)), 1 / gamma);`
- [ ] **Step 3:** `editor.ts` 的 `lut` computed 调用改为 `buildLut(ops.curve.points.rgb, ops.basic.shadows, ops.basic.highlights, ops.basic.light)`；`toneFn` 继续使用 `lut`，不再额外加 CSS brightness 近似（本地模拟以后端同公式的 256 级 LUT 呈现）。
- [ ] **Step 4:** 运行 `corepack pnpm build` → 成功。
- [ ] **Step 5:** 提交

```bash
git add src/types/index.ts src/utils/curve.ts src/stores/editor.ts src/components/panels/AdjustPanel.vue
git commit -m "feat: 前端调节面板增加光感并接入本地 LUT"
```

---

### Task 3: 裁剪合成工具与编辑器 store 的 cropDraft

**Files:**
- Create: `src/utils/crop.ts`
- Modify: `src/types/index.ts`（`CropOps`、`CropRect`、`NormalizedCropRect`）
- Modify: `src/stores/editor.ts`
- Modify: `src/data/presets.ts`（`free` 比例文案改为「原比例」）

**Interfaces:**
- Produces:
  - `types/index.ts`：`export type NormalizedCropRect = [number, number, number, number]`；`export interface CropRect { x: number; y: number; w: number; h: number }`；`CropOps.rect: NormalizedCropRect | null`。
  - `utils/crop.ts`：`ratioValue(ratio: string): number | null`；`composeCropRect(current: NormalizedCropRect | null, ratio: string, sourceWidth: number, sourceHeight: number, selection: CropRect): NormalizedCropRect`（`sourceWidth/sourceHeight` 为 rotate 后的有效宽高）。
  - `editor` store：`cropDraft: Ref<CropRect | null>`；`setCropDraft(rect: CropRect | null): void`；`clearCropDraft(): void`；`applyCropDraft(): void`。
- Consumes: 现有 `image.width/height`、`ops.crop`、`ratioValue`（从 store 移到 utils 并 import）；Task 2 的 `light` 不影响本任务。

- [ ] **Step 1:** 新建 `src/utils/crop.ts`：
  - `ratioValue` 从 `editor.ts` 原样迁入（1:1/4:3/3:4/16:9/9:16，其余返回 null）。
  - `composeCropRect(current, ratio, sourceWidth, sourceHeight, selection)`：
    1. 基准 rect = `current ?? [0, 0, 1, 1]`；
    2. 若 `ratioValue(ratio)` 非空，按 `aspect = base.w * sourceWidth / (base.h * sourceHeight)` 与目标比例比较，居中裁剪 base（与后端 `_center_crop_to_ratio` 相同：太宽时按 `target/aspect` 缩宽并左右居中，太高时按 `aspect/target` 缩高并上下居中）；
    3. 将 `selection`（x/y/w/h，先 clamp 到 [0,1]）映射到 base 空间：`x = bx + sx * bw, y = by + sy * bh, w = sw * bw, h = sh * bh`；
    4. 返回 clamp 到 [0,1] 的四元组（`x,y,w,h`，确保 `x+w<=1`、`y+h<=1`）。
- [ ] **Step 2:** 修改 `types/index.ts`：`CropOps` 增加 `rect: NormalizedCropRect | null`；导出 `CropRect`、`NormalizedCropRect`。`editor.ts` 默认 crop 加 `rect: null`。
- [ ] **Step 3:** `editor.ts`：
  - 从 `@/utils/crop` 引入 `ratioValue`、`composeCropRect`；删除 store 内原 `ratioValue` 定义。
  - 新增 `const cropDraft = ref<CropRect | null>(null)` 与三个函数：
    ```ts
    function setCropDraft(rect: CropRect | null) { cropDraft.value = rect }
    function clearCropDraft() { cropDraft.value = null }
    function applyCropDraft() {
      if (!cropDraft.value) return
      const turned = ops.crop.rotate % 180 !== 0
      const width = turned ? image.value.height : image.value.width
      const height = turned ? image.value.width : image.value.height
      ops.crop.rect = composeCropRect(ops.crop.rect, ops.crop.ratio, width, height, cropDraft.value)
      ops.crop.ratio = 'free'
      cropDraft.value = null
    }
    ```
  - 清理 hook：`setTool(id)` 当 `id !== 'crop'` 时 `clearCropDraft()`；`resetAll`、`resetTool` 清空；`resetSession` 设 `cropDraft.value = null`；`image.src` watcher 清空；新增 `watch(() => [ops.crop.ratio, ops.crop.rotate, ops.crop.flipH, ops.crop.flipV].join('|'), () => clearCropDraft())`。
  - return 里导出 `cropDraft`、`setCropDraft`、`clearCropDraft`、`applyCropDraft`。
- [ ] **Step 4:** `presets.ts` 的 `cropRatios` 中 `{ id: 'free', label: '自由' }` 改为 `{ id: 'free', label: '原比例' }`。
- [ ] **Step 5:** 运行 `corepack pnpm build` → 成功。
- [ ] **Step 6:** 提交

```bash
git add src/utils/crop.ts src/types/index.ts src/stores/editor.ts src/data/presets.ts
git commit -m "feat: 裁剪选区合成与 cropDraft 状态"
```

---

### Task 4: 裁剪覆盖层（CropOverlay）与构图面板

**Files:**
- Create: `src/components/CropOverlay.vue`
- Modify: `src/components/EditorStage.vue`
- Modify: `src/components/panels/CropPanel.vue`

**Interfaces:**
- Consumes: Task 3 的 `store.cropDraft`、`store.setCropDraft`、`store.clearCropDraft`、`store.applyCropDraft`；现有 `EditorStage` 的 `.photo` 容器（已按后端结果宽高比渲染）。
- Produces: 用户可拖拽/移动/缩放的 8 手柄裁剪框，以及构图面板的「应用裁剪 / 取消」。

- [ ] **Step 1:** 新建 `CropOverlay.vue`：
  - 根元素绝对覆盖 `.photo`（`inset:0; pointer-events:auto; touch-action:none; cursor:crosshair; overflow:hidden`）。
  - 无 draft 时显示淡 3×3 辅助网格。
  - 有 draft 时显示选区（绝对定位 left/top/width/height 百分比，白色细边框，`box-shadow: 0 0 0 9999px rgba(0,0,0,0.45)` 暗化选区外，内部九宫格）与 8 个小手柄（`nw,n,ne,e,se,s,sw,w`），手柄用不同 cursor。
  - 交互用 Pointer Events：
    - 根 `pointerdown`：在选区外/无选区时开始新选区；记录 `pointerId`，调用 `rootEl.setPointerCapture`。移动中把选区更新为正交（x/y/w/h）并 clamp 到 [0,1]。
    - 选区 `pointerdown.stop`：拖动整体移动，clamp 保证不越界。
    - 手柄 `pointerdown.stop`：按方向调整对应边；保证最小尺寸（约 16 个显示像素或至少 0.02 归一化），并限制在 [0,1]。
    - `pointerup/pointercancel`：结束拖动；若新选区宽容/高小于最小值则清除 draft。
    - 坐标统一用 `rootEl.getBoundingClientRect()` 归一化；缩放/窗口尺寸变化下仍正确。
- [ ] **Step 2:** `EditorStage.vue`：`import CropOverlay from '@/components/CropOverlay.vue'`；将 `<div v-if="store.tool === 'crop'" class="crop-grid" />` 换成 `<CropOverlay v-if="store.tool === 'crop'" />`；删除已不再使用的 `.crop-grid` 样式。
- [ ] **Step 3:** `CropPanel.vue` 增加「自由裁剪」分组（放在画幅比例之后、旋转之前）：
  - 无 draft：提示「在画面上按住拖拽框选要保留的区域」；`!store.backendActive` 时额外提示「后端未连接时裁剪效果需等后端恢复后显示」。
  - 有 draft：显示 `选区：宽 {{ Math.round(store.cropDraft.w * 100) }}% × 高 {{ Math.round(store.cropDraft.h * 100) }}%`，并排两个按钮：`取消`（`store.clearCropDraft()`）和 `应用裁剪`（`store.applyCropDraft()`，主按钮 `.btn-primary`）。
  - 保留原比例/旋转/镜像；底部 hint 更新为同时说明比例裁剪与自由裁剪（在预览上框选，应用后在当前结果上继续裁剪，重置当前面板可还原）。
  - 模板中对 `store.cropDraft` 的访问使用 v-if 保证非空。
- [ ] **Step 4:** 运行 `corepack pnpm build` → 成功。
- [ ] **Step 5:** 提交

```bash
git add src/components/CropOverlay.vue src/components/EditorStage.vue src/components/panels/CropPanel.vue
git commit -m "feat: 构图面板增加自由裁剪与拖拽手柄"
```

---

### Task 5: 同步 README 与设计文档

**Files:**
- Modify: `README.md`
- Modify: `backend/README.md`
- Modify: `docs/superpowers/specs/2026-12-19-light-freecrop-design.md`（3.1 本地模拟改述为 LUT γ）

- [ ] **Step 1:** 根 `README.md`：
  - 状态说明补充「已支持账号注册/登录（SQLite 会话）」「光感」「自由裁剪」。
  - 环境要求改为 Node `^20.19.0 || >=22.12.0`、Python 3.10+、pnpm 11.28.5（corepack）。
  - 手动启动命令改为 `corepack enable`、`corepack pnpm install --frozen-lockfile`、`corepack pnpm dev`；说明首次打开需在登录页注册账号，本地账号库默认 `backend/data/photolab.db`（已 gitignore）。
  - 功能表：构图行加「自由裁剪（拖拽选区 + 8 手柄）」；调节行加「光感（γ 校正）」；通用/账号行加注册/登录/退出与归属隔离。
  - 技术栈与目录结构补充 `argon2-cffi`/SQLite 与 `backend/app/{auth,db,rate_limit,dependencies}.py`、`routers/auth.py`、`src/stores/auth.ts`、`src/components/AuthScreen.vue`、`EditorShell.vue`、`CropOverlay.vue`、`src/utils/crop.ts`、`docs/superpowers/`。
  - 测试说明更新为 142 passed（如果实际运行数量不同，以实际为准并同步）。
  - 不写入服务器 IP/域名/凭据。
- [ ] **Step 2:** `backend/README.md`：
  - 接口表增加 4 个 `/api/v1/auth/*` 接口；说明除 `/api/v1/health` 外均需登录、访问他人资源 404。
  - 结构补充 `auth.py`、`db.py`、`rate_limit.py`、`dependencies.py`、`routers/auth.py`；`storage.py` 说明增加归属/配额。
  - 测试说明改为 142 passed，覆盖认证/限流/归属/配额与光感；运行命令说明 `corepack pnpm dev`。
- [ ] **Step 3:** 设计文档 3.1 的「CSS 预览用近似 brightness 因子」改为「本地模拟在 256 级 LUT 中应用同样的 γ（SVG toneFilter 与直方图共用）」。
- [ ] **Step 4:** 提交

```bash
git add README.md backend/README.md docs/superpowers/specs/2026-12-19-light-freecrop-design.md
git commit -m "docs: 更新 README 同步光感、自由裁剪与账号体系"
```

---

### Task 6: 最终验证与 PR

**Files:** 无新增源码；验证与发布。

- [ ] **Step 1:** `& .venv\Scripts\python.exe -m pytest -q` → 预期 **142 passed**（137 + 5 新增；确认无失败/跳过）。
- [ ] **Step 2:** `corepack pnpm build` → 成功。
- [ ] **Step 3:** `git status --short` 检查无临时文件（删除 `pytest-of-*` 等）；只提交预期文件。
- [ ] **Step 4:** `git push -u origin feat/light-freecrop`；`gh pr create --base main --title "feat: 添加光感与自由裁剪并更新文档"`，描述改动、测试数字、行为说明；不写服务器信息；请求用户审阅合并。
- [ ] **Step 5:** 用户合并后等待/触发 ACR 手动构建。

---

### Task 7: 合并后部署与浏览器验收（主机侧，不进 PR）

**Files:** 主机 `/opt/photolab` 既有部署文件（不改代码语义）。

- [ ] **Step 1:** 确认 `main` 已包含本次 PR；ACR frontend/backend 均手动「立即构建」成功（当前沙箱无法操作 ACR 控制台，需要用户点；自动构建若仍不触发按既有方式手动构建）。
- [ ] **Step 2:** 主机执行 `/opt/photolab/deploy.sh`；`docker compose -f docker-compose.prod.yml ps` 健康。
- [ ] **Step 3:** 浏览器（公网）验收：
  - 注册/登录新测试账号，进入编辑器；
  - 调节 → 光影出现「光感」；0 时与原图一致；+100 中间调变亮、纯黑纯白不变；-100 中间调变暗；刷新/导出后效果保持；
  - 构图 → 自由裁剪：拖出选框显示暗化遮罩+8 手柄；拖动整体移动、拖动角/边手柄缩放；框外再拖可重画；取消清空；
  - 应用裁剪：预览变为选区内画面；导出图片与原图对应区域一致（可用小图目测/下载检查）；
  - 在已有比例裁剪（如 1:1）上继续自由裁剪，结果与所见一致；
  - 连续裁剪两次、重置当前面板恢复；切换图片/切换工具/退出登录后草稿不残留；
  - 原有登录/退出/渲染/导出/人脸检测等回归正常；`/docs` 公网仍 404；
- [ ] **Step 4:** 记录部署 digest/验收结果到 `/opt/photolab/deploy.log`，清理测试账号。