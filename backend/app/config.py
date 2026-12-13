"""全局配置：路径、容量上限、体检参数。"""

from pathlib import Path

VERSION = "0.1.0"

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# 上传限制
MAX_IMAGE_BYTES = 30 * 1024 * 1024
MAX_IMAGE_SIDE = 8000
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

# 预览
PREVIEW_MAX_SIZE = 1024
PREVIEW_MAX_SIZE_LIMIT = 2048
PREVIEW_QUALITY = 82

# 节点缓存（float32 中间结果，按字节淘汰）
CACHE_MAX_ENTRIES = 120
CACHE_MAX_BYTES = 384 * 1024 * 1024

# 渲染结果缓存（编码后的字节）
RENDER_CACHE_ENTRIES = 64
RENDER_CACHE_BYTES = 160 * 1024 * 1024

# 会话与 TTL
IMAGE_TTL_SECONDS = 6 * 3600
