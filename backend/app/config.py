"""全局配置：路径、容量上限、体检参数。"""

import os
from pathlib import Path

VERSION = "0.1.0"

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# 账号数据库（SQLite）与会话
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("PHOTOLAB_DB_PATH", str(DATA_DIR / "photolab.db")))
SESSION_COOKIE_NAME = "photolab_session"
SESSION_DAYS = int(os.environ.get("PHOTOLAB_SESSION_DAYS", "7"))
COOKIE_SECURE = os.environ.get("PHOTOLAB_COOKIE_SECURE", "0") == "1"
RATE_LIMIT_DISABLED = os.environ.get("PHOTOLAB_RATE_LIMIT_DISABLED", "0") == "1"
CORS_ORIGINS = [o.strip() for o in os.environ.get("PHOTOLAB_CORS_ORIGINS", "").split(",") if o.strip()]

# 每用户上传配额（仅统计未过期图片）
MAX_ACTIVE_UPLOADS_PER_USER = 50
MAX_ACTIVE_STORAGE_BYTES_PER_USER = 300 * 1024 * 1024

# 上传限制
MAX_IMAGE_BYTES = 30 * 1024 * 1024
MAX_IMAGE_SIDE = 4096
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

# 预览
PREVIEW_MAX_SIZE = 1024
PREVIEW_MAX_SIZE_LIMIT = 2048
PREVIEW_QUALITY = 82

# 节点缓存（float32 中间结果，按字节淘汰）
CACHE_MAX_ENTRIES = 120
CACHE_MAX_BYTES = 128 * 1024 * 1024

# 渲染结果缓存（编码后的字节）
RENDER_CACHE_ENTRIES = 64
RENDER_CACHE_BYTES = 64 * 1024 * 1024

# 会话与 TTL
IMAGE_TTL_SECONDS = 6 * 3600
