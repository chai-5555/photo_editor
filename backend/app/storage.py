"""临时文件存储：上传的图片与渲染结果都放在这里，进程退出即失效。"""

import io
import shutil
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from .config import (
    ALLOWED_FORMATS,
    IMAGE_TTL_SECONDS,
    MAX_ACTIVE_STORAGE_BYTES_PER_USER,
    MAX_ACTIVE_UPLOADS_PER_USER,
    MAX_IMAGE_SIDE,
    RENDER_CACHE_BYTES,
    RENDER_CACHE_ENTRIES,
    STORAGE_DIR,
)

_LOCK = threading.Lock()


@dataclass
class ImageRecord:
    id: str
    dir: Path
    original: Path
    source: Path
    width: int
    height: int
    format: str
    bytes: int
    created: float
    owner_id: int
    storage_bytes: int


class ImageError(Exception):
    """上传相关错误，带 HTTP 语义。"""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


_IMAGES: dict[str, ImageRecord] = {}


def _usage_locked(owner_id: int, now: float) -> tuple[int, int]:
    count = 0
    total = 0
    for record in _IMAGES.values():
        if record.owner_id == owner_id and now - record.created <= IMAGE_TTL_SECONDS:
            count += 1
            total += record.storage_bytes
    return count, total


def get_user_usage(owner_id: int) -> tuple[int, int]:
    """返回用户未过期上传的数量与存储字节数。"""
    now = time.time()
    with _LOCK:
        return _usage_locked(owner_id, now)


def save_image(data: bytes, owner_id: int, filename: str = "upload") -> ImageRecord:
    try:
        pil = Image.open(io.BytesIO(data))
        pil.load()
    except Exception as exc:  # noqa: BLE001
        raise ImageError("DECODE_FAILED", f"无法解析图片: {exc}", 422) from exc

    fmt = (pil.format or "JPEG").upper()
    if fmt == "JPG":
        fmt = "JPEG"
    if fmt not in ALLOWED_FORMATS:
        raise ImageError("UNSUPPORTED_FORMAT", f"不支持的格式: {fmt}", 415)

    # EXIF 方向归一 + 统一转 RGB
    pil = ImageOps.exif_transpose(pil).convert("RGB")
    width, height = pil.size
    if max(width, height) > MAX_IMAGE_SIDE:
        raise ImageError("IMAGE_TOO_LARGE", f"尺寸超过 {MAX_IMAGE_SIDE} px", 413)

    image_id = "img_" + uuid.uuid4().hex[:12]
    directory = STORAGE_DIR / image_id
    directory.mkdir(parents=True, exist_ok=True)

    original_path = directory / f"original.{fmt.lower()}"
    original_path.write_bytes(data)
    source_path = directory / "source.png"
    pil.save(source_path, format="PNG")
    storage_bytes = original_path.stat().st_size + source_path.stat().st_size

    record = ImageRecord(
        id=image_id,
        dir=directory,
        original=original_path,
        source=source_path,
        width=width,
        height=height,
        format=fmt.lower(),
        bytes=len(data),
        created=time.time(),
        owner_id=owner_id,
        storage_bytes=storage_bytes,
    )
    quota_error: str | None = None
    with _LOCK:
        count, used = _usage_locked(owner_id, record.created)
        if count >= MAX_ACTIVE_UPLOADS_PER_USER:
            quota_error = f"最多保留 {MAX_ACTIVE_UPLOADS_PER_USER} 张未过期图片"
        elif used + storage_bytes > MAX_ACTIVE_STORAGE_BYTES_PER_USER:
            quota_error = f"存储空间超过 {MAX_ACTIVE_STORAGE_BYTES_PER_USER // (1024 * 1024)} MiB"
        else:
            _IMAGES[image_id] = record
    if quota_error is not None:
        shutil.rmtree(directory, ignore_errors=True)
        raise ImageError("QUOTA_EXCEEDED", quota_error, 429)
    return record


def get_image(image_id: str, owner_id: int | None = None) -> ImageRecord | None:
    with _LOCK:
        record = _IMAGES.get(image_id)
    if record is None:
        return None
    if time.time() - record.created > IMAGE_TTL_SECONDS:
        return None
    if owner_id is not None and record.owner_id != owner_id:
        return None
    return record


def cleanup() -> int:
    """清理过期图片的内存记录与磁盘目录，返回删除数量。"""
    now = time.time()
    expired: list[ImageRecord] = []
    with _LOCK:
        for image_id, record in list(_IMAGES.items()):
            if now - record.created > IMAGE_TTL_SECONDS:
                _IMAGES.pop(image_id, None)
                expired.append(record)
    for record in expired:
        shutil.rmtree(record.dir, ignore_errors=True)
    return len(expired)


def cleanup_orphans() -> int:
    """清理磁盘上没有内存记录的目录（仅适合在服务启动、无并发上传时调用）。"""
    with _LOCK:
        known = set(_IMAGES)
    removed = 0
    if not STORAGE_DIR.exists():
        return 0
    for child in STORAGE_DIR.iterdir():
        if child.is_dir() and child.name not in known:
            shutil.rmtree(child, ignore_errors=True)
            removed += 1
    return removed


class RenderStore:
    """渲染结果（编码后的字节）缓存，供 GET /renders/{id} 取图。"""

    def __init__(self, max_entries: int = RENDER_CACHE_ENTRIES, max_bytes: int = RENDER_CACHE_BYTES):
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._data: OrderedDict[str, tuple[bytes, str, int]] = OrderedDict()
        self._bytes = 0
        self._lock = threading.Lock()

    def put(self, data: bytes, media_type: str, owner_id: int) -> str:
        render_id = "rd_" + uuid.uuid4().hex[:16]
        with self._lock:
            self._data[render_id] = (data, media_type, owner_id)
            self._bytes += len(data)
            while self._data and (self._bytes > self.max_bytes or len(self._data) > self.max_entries):
                _, (payload, _, _) = self._data.popitem(last=False)
                self._bytes -= len(payload)
        return render_id

    def get(self, render_id: str, owner_id: int) -> tuple[bytes, str] | None:
        with self._lock:
            item = self._data.get(render_id)
            if item is None or item[2] != owner_id:
                return None
            self._data.move_to_end(render_id)
            return item[0], item[1]
