import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import config, storage
from app.main import app


def _png(width: int = 8, height: int = 8) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (10, 20, 30)).save(buf, format="PNG")
    return buf.getvalue()


def suffix() -> str:
    return uuid.uuid4().hex[:8]


def register(client, name: str) -> dict:
    resp = client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"})
    assert resp.status_code == 201, resp.text
    return resp.json()


def upload(client) -> dict:
    resp = client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")})
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_protected_endpoints_require_login(client):
    client.cookies.clear()
    assert client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")}).status_code == 401
    assert client.post("/api/v1/render", json={"imageId": "img_x", "ops": {}}).status_code == 401
    assert client.get("/api/v1/renders/rd_x").status_code == 401
    assert client.post("/api/v1/export", json={"imageId": "img_x", "ops": {}, "options": {}}).status_code == 401
    assert client.post("/api/v1/faces/detect", json={"imageId": "img_x"}).status_code == 401
    assert client.get("/api/v1/cache/stats").status_code == 401
    assert client.get("/api/v1/health").status_code == 200


def test_users_cannot_access_each_others_images_or_renders(client):
    register(client, "owner_" + suffix())
    meta = upload(client)
    render = client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {}}).json()
    assert client.post("/api/v1/auth/logout").status_code == 204
    register(client, "other_" + suffix())
    for resp in [
        client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {}}),
        client.post("/api/v1/export", json={"imageId": meta["imageId"], "ops": {}, "options": {}}),
        client.post("/api/v1/faces/detect", json={"imageId": meta["imageId"]}),
    ]:
        assert resp.status_code == 404 and resp.json()["code"] == "IMAGE_NOT_FOUND"
    stolen = client.get(render["url"])
    assert stolen.status_code == 404 and stolen.json()["code"] == "RENDER_NOT_FOUND"
    own = upload(client)
    assert client.post("/api/v1/render", json={"imageId": own["imageId"], "ops": {}}).status_code == 200


def test_render_and_export_no_store_headers(client):
    register(client, "hdr_" + suffix())
    meta = upload(client)
    r = client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": {}}).json()
    img = client.get(r["url"])
    assert img.headers["cache-control"] == "private, no-store"
    etag = img.headers["etag"]
    again = client.get(r["url"], headers={"If-None-Match": etag})
    assert again.status_code == 304 and again.headers["cache-control"] == "private, no-store"
    exported = client.post(
        "/api/v1/export",
        json={"imageId": meta["imageId"], "ops": {}, "options": {"format": "png"}},
    )
    assert "no-store" in exported.headers["cache-control"]


def test_upload_count_and_byte_quotas(client, monkeypatch):
    register(client, "quota_" + suffix())
    monkeypatch.setattr(storage, "MAX_ACTIVE_UPLOADS_PER_USER", 1)
    assert upload(client).get("imageId")
    second = client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")})
    assert second.status_code == 429 and second.json()["code"] == "QUOTA_EXCEEDED"
    register(client, "bytes_" + suffix())
    monkeypatch.setattr(storage, "MAX_ACTIVE_STORAGE_BYTES_PER_USER", 1)
    over = client.post("/api/v1/images", files={"file": ("t.png", _png(), "image/png")})
    assert over.status_code == 429 and over.json()["code"] == "QUOTA_EXCEEDED"


def test_quota_ignores_expired_records(client, monkeypatch):
    register(client, "expired_" + suffix())
    meta = upload(client)
    storage._IMAGES[meta["imageId"]].created -= config.IMAGE_TTL_SECONDS + 1
    monkeypatch.setattr(storage, "MAX_ACTIVE_UPLOADS_PER_USER", 1)
    assert upload(client).get("imageId")
