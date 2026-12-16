"""加固回归测试：内存上限、过期/孤儿文件清理、上传尺寸校验。"""

import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import config, main as main_module, storage
from app.config import IMAGE_TTL_SECONDS
from app.storage import ImageError


def _png(width: int = 8, height: int = 8) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (10, 20, 30)).save(buf, format="PNG")
    return buf.getvalue()


def test_memory_limits_tightened():
    from app.pipeline.cache import NodeCache

    assert config.MAX_IMAGE_SIDE == 4096
    assert config.CACHE_MAX_BYTES == 128 * 1024 * 1024
    assert config.RENDER_CACHE_BYTES == 64 * 1024 * 1024
    assert NodeCache().max_bytes == config.CACHE_MAX_BYTES
    assert storage.RenderStore().max_bytes == config.RENDER_CACHE_BYTES


def test_save_image_rejects_oversized_before_storing(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(storage, "_IMAGES", {})

    with pytest.raises(ImageError) as exc:
        storage.save_image(_png(4097, 8), 1, "wide.png")

    assert exc.value.code == "IMAGE_TOO_LARGE"
    assert list(tmp_path.iterdir()) == []
    assert storage._IMAGES == {}


def test_cleanup_removes_expired_directories(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(storage, "_IMAGES", {})
    record = storage.save_image(_png(), 1, "expired.png")
    assert record.dir.is_dir()

    record.created -= IMAGE_TTL_SECONDS + 1
    assert storage.cleanup() == 1
    assert storage.get_image(record.id) is None
    assert not record.dir.exists()


def test_startup_removes_orphan_directories(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(storage, "_IMAGES", {})
    keep = storage.save_image(_png(), 1, "tracked.png")
    orphan = tmp_path / "img_orphan001"
    orphan.mkdir()
    (orphan / "source.png").write_bytes(_png())

    with TestClient(main_module.app):
        pass

    assert not orphan.exists()
    assert keep.dir.is_dir()


def test_lifespan_periodically_cleans_expired_images(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(storage, "_IMAGES", {})
    monkeypatch.setattr(main_module, "CLEANUP_INTERVAL_SECONDS", 0.05, raising=False)
    record = storage.save_image(_png(), 1, "stale.png")
    record.created -= IMAGE_TTL_SECONDS + 1

    with TestClient(main_module.app):
        deadline = time.time() + 3
        while time.time() < deadline and record.dir.exists():
            time.sleep(0.05)

    assert not record.dir.exists()
    assert storage.get_image(record.id) is None
