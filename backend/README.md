# PhotoLab 后端

FastAPI + numpy 像素管线，已实现十个阶段：
**geometry → equalize → tone → curve → color → hsl → dehaze → filter → portrait → overlay**。

## 运行

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

启动后：

- 接口文档（Swagger）：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/v1/health>

前端在仓库根目录执行 `pnpm dev`，Vite 会把 `/api` 代理到 8000 端口，无需额外配置 CORS。

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/images` | 上传图片（multipart），返回 `imageId` 与尺寸 |
| POST | `/api/v1/render` | 按操作栈渲染预览，返图 URL + 直方图 + 耗时 |
| GET | `/api/v1/renders/{id}` | 取渲染结果字节（带 ETag，命中返回 304） |
| POST | `/api/v1/export` | 全分辨率导出，直接回流字节 |
| GET | `/api/v1/cache/stats` | 节点缓存命中统计（调试用） |

## 结构

```
app/
├── main.py              # 入口、CORS、统一错误体
├── schemas.py           # 与前端共享的 ops 契约（Pydantic）
├── storage.py           # 上传文件 + 渲染结果的内存存储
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
└── routers/             # images / render
```

## 设计要点

1. **级联前缀哈希缓存**：第 k 个阶段的 key 包含前面所有阶段的哈希，改后面不会让前面失效。
   滑动同一个滑块时，前面阶段全部命中，只重算当前阶段。
2. **内部 float32**：所有中间结果都在 `[0,1]` 浮点域，最后一步才转 uint8，避免截断累积。
3. **恒等通道跳过**：曲线只对真正被修改的通道查表，其余通道保持浮点精度。
4. **中文路径**：Windows 上 `cv2.imread` 不支持非 ASCII 路径，统一用 `np.fromfile + cv2.imdecode`。

## 测试

```bash
cd backend
python -m pytest -q
```

98 个用例覆盖：曲线单调性、点运算边界、几何变换方向、HSV 往返可逆性、CLAHE 块边界连续性、
HSL 区间平滑加权、导向滤波保边、去雾对比度恢复、**掩膜外像素逐位不变**、水印位置与自适应透明度、
导出图片里能检测到水印/文字像素、级联缓存行为、接口冒烟（上传→渲染→取图→导出→304）。
