# PhotoLab「光感」与「自由裁剪」设计

> 日期：2026-12-19
> 状态：待负责人确认
> 范围：补齐任务书基本功能「光感」、增加可拖拽自由裁剪、同步更新 README（含 backend/README）

## 1. 意图

任务书基本功能列出了「光感」和「构图（裁剪）」。当前版本已有曝光/亮度/高光/阴影等明暗控制，但没有独立的「光感」入口；裁剪只有预设比例，后端已有归一化 `crop.rect` 能力但前端没有交互。本次在不改动账号/部署/其他算法的前提下补齐这两项，并把 README 更新到当前状态。

## 2. 方案选择

- **光感**：采用 **γ 校正**（方案 A）。商业修图 App 的具体公式不公开，公开教程普遍描述「光感」比亮度和曝光更温和，主要影响中间调；γ 校正黑白端点不变、只抬/压中间调，和设计文档 5.2 已有的「γ 校正用于光感微调」一致。
- **自由裁剪**：采用「**选框 + 8 个手柄 + 应用裁剪**」。在预览画面上拖拽出选框，可移动/缩放后再提交；比「松手即裁剪」可控，误触可通过「取消」丢弃。

## 3. 详细设计

### 3.1 光感（γ 校正）

- 请求契约：`BasicOps` 新增 `light: int = 0`，范围 -100..100；后端在 `tone` 阶段内部 clamp 到该范围。
- 算法（在 exposure/brightness/contrast 之后、highlights/shadows 之前）：
  - `gamma = 2 ** (light / 100 * 0.7)`（light=+100 约 1.62，-100 约 0.62）
  - 若 `light != 0`：`out = clip(out, 0, 1) ** (1 / gamma)`
  - `light = 0` 时不改变行为；0/1 端点保持不变；`tone.active` 包含 `light`，缓存签名自动包含它。
- 前端：
  - `BasicOps` 类型与默认操作栈增加 `light: 0`。
  - `AdjustPanel`「光影」分组增加「光感」滑杆（`-100..100`，默认 0），建议排在曝光/亮度之后。
  - 后端离线时的本地模拟：把同样的 γ 写进 256 级 LUT（SVG toneFilter 与直方图共用），不再额外叠 CSS brightness 近似（真实效果以后端为准）。
- 测试：γ 在 0 时恒等、正/负方向对中间调分别提亮/压暗、0/1 端点不变、范围 clamp、`tone` 阶段被激活；API 契约接受 `basic.light` 并走 tone 阶段。

### 3.2 自由裁剪

- **后端**：`CropOps.rect: list[float] | None` 和 `geometry` 的归一化裁剪已有（顺序：rotate/flip → rect → ratio → 其他阶段），本次不需要改后端语义；现有 geometry 测试继续覆盖 rect。
- **前端类型与 store**：
  - `CropOps` 增加 `rect: [number, number, number, number] | null`（默认 null）；新增 `CropRect` 类型 `{x, y, w, h}`（归一化，0..1）。
  - `editor` store 增加 `cropDraft: Ref<CropRect | null>`，以及 `setCropDraft`、`clearCropDraft`、`applyCropDraft`。
  - `applyCropDraft()`：在当前**已显示**的预览坐标内，把选区与当前已生效的 `rect`/`ratio` 组合为原始图坐标的绝对 rect——先取当前 `rect`（或全图 [0,0,1,1]），再按后端相同的 `_center_crop_to_ratio` 逻辑叠加 ratio 中心裁剪（用旋转后的有效图像宽高比），最后叠加选区；结果写入 `ops.crop.rect`，并把 `ops.crop.ratio` 设为 `'free'`，清空 draft。这样保证「所见即所得」，与后端顺序一致。
  - draft 清理时机：离开「构图」工具、重置当前面板/全部重置、切换图片、`resetSession()`、以及 ratio/rotate/flip 变化时。应用裁剪后 draft 清空，图片回显裁剪结果。
- **交互组件 `CropOverlay.vue`**（在 `EditorStage` 中 `tool === 'crop'` 时渲染在 `.photo` 上）：
  - 未框选时显示淡 3×3 网格；在画面上按下并拖拽创建选区。
  - 已有选区：显示选区边框、内部 3×3 网格、暗化遮罩、8 个手柄（4 角 + 4 边）；拖动手柄缩放，按住选区内部移动，点击选区外部重新画。
  - 使用 Pointer Events + `setPointerCapture` + `touch-action: none`；坐标以覆盖层 `getBoundingClientRect()` 归一化；选区最小尺寸约 16 个显示像素（至少 0.02 归一化），防止误点产生无意义选区；始终裁到 [0,1]。
  - 风格沿用现有深色主题（白色选区边框、半透明暗遮罩、圆形/小方块手柄）。
- **`CropPanel.vue`**：保留现有比例、旋转、镜像；新增「自由裁剪」分组：
  - 无 draft：提示「在预览图上拖拽框选区域」。
  - 有 draft：显示选区尺寸百分比，提供「应用裁剪」（主按钮）与「取消」。
  - 应用后会更新 `ratio` 为 `free`；用户可再次框选在当前结果上继续裁剪；右上角「重置当前面板」可还原比例/自由裁剪/旋转/翻转。
- **预览与导出**：都走现有后端管线，`crop.rect` 已进入 ops；无需改导出实现。

### 3.3 README 同步

- 根 `README.md`：
  - 更新状态说明与功能表：增加「光感」、自由裁剪、账号体系。
  - 环境要求：Node 需满足 Vite 8（`^20.19.0 || >=22.12.0`），Python 3.10+，包管理器 pnpm（corepack）。
  - 运行命令改为 `corepack pnpm install --frozen-lockfile` / `corepack pnpm dev`；说明首次使用需注册账号，本地账号库默认 `backend/data/photolab.db`。
  - 技术栈/目录/文档链接补充账号相关文件与 design/spec/plan 文档；测试数量更新为完成后的真实数字。
- `backend/README.md`：
  - 补充账号依赖（`argon2-cffi`、SQLite）与认证接口、受保护接口说明；测试命令与用例数更新；结构补充 `auth.py/db.py/rate_limit.py/dependencies.py/routers/auth.py`。
- 不在 README 写入服务器 IP、域名、密码或部署凭据（PUBLIC 仓库）。

## 4. 非目标

- 不改后端裁剪语义与阶段顺序，不改账号/安全/部署配置。
- 不做报告、实验数据、答辩材料，不新增图片持久化或云存储。
- 不改「光感」以外的其他算法；不追求 CSS 本地模拟与后端逐像素一致（真实渲染以后端为准）。

## 5. 约束与验收

- 不新增第三方依赖；不破坏 137 个现有测试；不把服务器信息写进仓库。
- 后端测试：新增 `light` 行为/API 测试 + 现有 geometry rect 测试全绿。
- 前端：`corepack pnpm build` 通过；部署后用浏览器验收：光感 +100/-100 对中间调明显提亮/压暗、端点不变；自由裁剪拖框→移动/缩放手柄→应用→预览和导出与原图一致；取消/重置/切换工具/退出登录状态正确；账号登录与旧功能回归正常。
- README 更新后与实际命令、测试数量一致。

## 6. 留待实现者决定

- 手柄视觉细节、选区最小像素值、百分比显示精度、CSS 近似系数；不改变上述行为约定。
