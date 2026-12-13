# PhotoLab · 数字信号与图像处理实践

一个前后端分离的在线修图系统，参考醒图 / Snapseed / 泼辣修图的交互，用于《数字信号与图像处理》课程实践作业。

> **当前状态：前端界面原型（Demo）**
> 只包含界面与交互，所有像素运算尚未接入。界面里的预览使用浏览器端 CSS / SVG 滤镜近似模拟，
> 正式版本会由后端 FastAPI + numpy 管线逐像素渲染，前端只负责发送「操作栈」。

## 界面预览

| 调节（直方图 + 滑杆） | 曲线（单调三次插值 + LUT） |
| --- | --- |
| ![调节面板](docs/screenshots/01-overview.jpg) | ![曲线面板](docs/screenshots/02-curve.jpg) |
| **人像（仅人脸区域磨皮）** | **高级（暗通道去雾 / 可见水印）** |
| ![人像面板](docs/screenshots/03-portrait.jpg) | ![高级面板](docs/screenshots/04-advanced.jpg) |

## 功能规划

| 分类 | 功能 | 状态 |
| --- | --- | --- |
| 构图 | 比例裁剪、90° 旋转、水平/垂直翻转 | 界面完成 |
| 调节 | 曝光、亮度、对比度、高光、阴影、饱和度、鲜艳度 | 界面完成 |
| 曲线 | RGB / R / G / B 四通道，单调三次插值生成 256 级 LUT | 界面完成 + LUT 已生效 |
| HSL | 8 个色相区间分别调整色相 / 饱和度 / 明度 | 界面完成 |
| 色调 | 色温、色调、7 组预设滤镜 | 界面完成 |
| 细节 | 锐化（USM）、降噪平滑、清晰度 | 界面完成 |
| 文字 | 文字图层、字号、颜色、透明度、九宫格定位 | 界面完成 |
| 高级 | 去雾（暗通道先验）、可见水印 | 界面完成 |
| 人像 | 人脸检测、仅人脸区域磨皮 / 美白 / 瘦脸 | 界面完成（检测框为占位） |
| 通用 | 撤销 / 重做、按住对比原图、缩放、导出弹窗 | 界面完成 |

## 技术栈

- **前端**：Vue 3（`<script setup>`）+ TypeScript + Vite + Pinia
- **后端（规划中）**：FastAPI + numpy / OpenCV + Pillow

选择「像素运算放后端」的原因：算法只有一份实现，报告里的公式、数据与答辩演示能对得上；
前端只传操作栈（JSON），天然满足前后端分离。

## 目录结构

```
photo-editor/
├── public/samples/          # 演示用素材
├── src/
│   ├── components/          # 布局组件（顶栏 / 工具轨 / 画布 / 胶片条）
│   │   ├── controls/        # 通用控件（滑杆、开关）
│   │   └── panels/          # 九类参数面板
│   ├── data/presets.ts      # 工具定义、滤镜、曲线预设、色相区间
│   ├── stores/editor.ts     # Pinia：操作栈、撤销重做、LUT、预览滤镜
│   ├── utils/               # 曲线插值、直方图统计
│   ├── styles/main.css      # 主题变量与基础控件样式
│   └── App.vue              # 三栏布局与导出弹窗
└── vite.config.ts
```

## 本地运行

```bash
pnpm install
pnpm dev      # http://127.0.0.1:5273
```

端口固定为 `5273`（本机的 `5173` 被系统保留，监听会报 `EACCES`）。

生产构建：

```bash
pnpm build
```

## 设计要点

1. **操作栈**：所有编辑动作都写在 `stores/editor.ts` 的 `ops` 对象里，后端拿到它就是一条可以按序执行的管线。
2. **色调曲线**：控制点经 Fritsch–Carlson 单调三次 Hermite 插值生成 256 项 LUT，
   再通过 SVG `feComponentTransfer` 应用到图像——保证映射单调、不过冲，也不会产生色带。
3. **直方图**：对图像做 320px 降采样后统计 RGB 三通道，Y 轴用平方根压缩，暗部细节可见。
4. **撤销 / 重做**：以 350ms 防抖保存操作栈快照，最多保留 80 步。
5. **人脸只做人脸**：检测框 → 椭圆掩膜 → 只在掩膜内做平滑与提亮，掩膜外像素保持不变。

## 素材来源

`public/samples/` 中的三张图片来自 [Lorem Picsum](https://picsum.photos)（Unsplash 授权），
仅用于界面演示，正式提交时替换为自摄或课堂提供的测试图。

## 分支与提交规范

- 分支：`main` 为主干，功能开发走 `feat/xxx`，修复走 `fix/xxx`，每个分支通过 PR 合并。
- 提交：采用 [Conventional Commits](https://www.conventionalcommits.org/)，
  例如 `feat(editor): 增加曲线预设`、`fix(api): 修正导出时的 EXIF 方向`。
