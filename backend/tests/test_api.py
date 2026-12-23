"""接口冒烟测试：上传 → 渲染 → 取图 → 导出。"""

import io
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        name = "api_" + uuid.uuid4().hex[:8]
        resp = c.post("/api/v1/auth/register", json={"username": name, "password": "password-123"})
        assert resp.status_code == 201, resp.text
        yield c


@pytest.fixture(scope="module")
def image_bytes():
    img = Image.new("RGB", (120, 80))
    pixels = img.load()
    for y in range(80):
        for x in range(120):
            pixels[x, y] = (x * 2 % 256, y * 3 % 256, (x + y) % 256)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def upload(client, data):
    resp = client.post("/api/v1/images", files={"file": ("test.png", data, "image/png")})
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_health(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "geometry" in body["stages"]


def test_upload_returns_metadata(client, image_bytes):
    meta = upload(client, image_bytes)
    assert meta["width"] == 120
    assert meta["height"] == 80
    assert meta["format"] == "png"
    assert meta["imageId"].startswith("img_")


def test_render_and_fetch(client, image_bytes):
    meta = upload(client, image_bytes)

    resp = client.post(
        "/api/v1/render",
        json={
            "imageId": meta["imageId"],
            "ops": {"basic": {"brightness": 40, "contrast": 20}},
            "maxSize": 256,
            "quality": 80,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["width"] == 120
    assert body["height"] == 80
    assert body["appliedStages"] == ["tone"]
    assert len(body["histogram"]["r"]) == 256
    assert sum(body["histogram"]["r"]) == 120 * 80

    image = client.get(body["url"])
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert len(image.content) > 100

    # ETag 二次请求应 304
    etag = image.headers["etag"]
    again = client.get(body["url"], headers={"If-None-Match": etag})
    assert again.status_code == 304


def test_light_preview_histogram_matches_png_export(client, image_bytes):
    meta = upload(client, image_bytes)
    payload = {"imageId": meta["imageId"], "ops": {"basic": {"light": 100}}}
    preview = client.post("/api/v1/render", json=payload)
    assert preview.status_code == 200
    assert preview.json()["appliedStages"] == ["tone"]

    export = client.post("/api/v1/export", json={**payload, "options": {"format": "png"}})
    assert export.status_code == 200
    pixels = np.asarray(Image.open(io.BytesIO(export.content)))
    original = np.asarray(Image.open(io.BytesIO(image_bytes)))
    expected = np.floor(255 * (original / 255) ** (2 ** -0.6) + 0.5)
    assert np.array_equal(pixels, expected)
    for index, channel in enumerate("rgb"):
        counts = np.bincount(pixels[..., index].ravel(), minlength=256)
        assert preview.json()["histogram"][channel] == counts.tolist()


def test_render_cache_flag(client, image_bytes):
    meta = upload(client, image_bytes)
    payload = {
        "imageId": meta["imageId"],
        "ops": {"basic": {"exposure": 25}},
        "maxSize": 256,
    }
    first = client.post("/api/v1/render", json=payload).json()
    second = client.post("/api/v1/render", json=payload).json()
    assert first["fromCache"] is False
    assert second["fromCache"] is True


def test_export_returns_attachment(client, image_bytes):
    meta = upload(client, image_bytes)
    resp = client.post(
        "/api/v1/export",
        json={
            "imageId": meta["imageId"],
            "ops": {"curve": {"points": {"rgb": [{"x": 0, "y": 0}, {"x": 1, "y": 0.8}]}}},
            "options": {"format": "png", "quality": 95},
        },
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert "attachment" in resp.headers["content-disposition"]
    assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_render_with_all_stages(client, image_bytes):
    meta = upload(client, image_bytes)
    resp = client.post(
        "/api/v1/render",
        json={
            "imageId": meta["imageId"],
            "ops": {
                "equalize": {"enabled": True, "strength": 40, "clahe": True},
                "basic": {"brightness": 10},
                "color": {"temperature": 30, "tint": 10},
                "hsl": {"hue": {"red": 20}, "saturation": {"green": 30}},
                "detail": {"sharpen": 25, "denoise": 20, "clarity": 15},
            },
            "maxSize": 256,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["appliedStages"] == ["equalize", "tone", "color", "hsl", "filter"]
    assert sum(body["histogram"]["g"]) == body["width"] * body["height"]


def test_unknown_image_returns_404(client):
    resp = client.post("/api/v1/render", json={"imageId": "img_missing", "ops": {}})
    assert resp.status_code == 404
    assert resp.json()["code"] == "IMAGE_NOT_FOUND"


def test_invalid_curve_returns_422(client, image_bytes):
    meta = upload(client, image_bytes)
    resp = client.post(
        "/api/v1/render",
        json={
            "imageId": meta["imageId"],
            "ops": {"curve": {"points": {"rgb": [{"x": 0, "y": 0}, {"x": 1.5, "y": 1}]}}},
        },
    )
    assert resp.status_code == 422


def test_faces_detect_endpoint(client, image_bytes):
    meta = upload(client, image_bytes)
    resp = client.post("/api/v1/faces/detect", json={"imageId": meta["imageId"], "maxSize": 256})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["backend"] == "haar"
    assert isinstance(body["faces"], list)
    assert body["timeMs"] >= 0


def test_faces_detect_unknown_image(client):
    resp = client.post("/api/v1/faces/detect", json={"imageId": "img_nope"})
    assert resp.status_code == 404


def test_export_contains_watermark_pixels(client, image_bytes):
    meta = upload(client, image_bytes)
    clean = client.post(
        "/api/v1/export",
        json={"imageId": meta["imageId"], "ops": {}, "options": {"format": "png"}},
    )
    marked = client.post(
        "/api/v1/export",
        json={
            "imageId": meta["imageId"],
            "ops": {"advanced": {"watermark": {"enabled": True, "text": "DSP", "opacity": 85, "position": "br"}}},
            "options": {"format": "png"},
        },
    )
    assert clean.status_code == 200 and marked.status_code == 200
    assert clean.content != marked.content

    first = np.asarray(Image.open(io.BytesIO(clean.content)).convert("RGB"))
    second = np.asarray(Image.open(io.BytesIO(marked.content)).convert("RGB"))
    # 水印只影响右下角，左上角像素必须完全一致
    assert np.array_equal(first[:30, :30], second[:30, :30])
    assert not np.array_equal(first[-40:, -60:], second[-40:, -60:])


def test_export_contains_text_pixels(client, image_bytes):
    meta = upload(client, image_bytes)
    text_ops = {
        "text": {"enabled": True, "content": "AB", "size": 40, "color": "#ffffff", "opacity": 100, "position": "tl"}
    }
    plain = client.post("/api/v1/export", json={"imageId": meta["imageId"], "ops": {}, "options": {"format": "png"}})
    with_text = client.post(
        "/api/v1/export", json={"imageId": meta["imageId"], "ops": text_ops, "options": {"format": "png"}}
    )
    assert plain.content != with_text.content

    first = np.asarray(Image.open(io.BytesIO(plain.content)).convert("RGB"))
    second = np.asarray(Image.open(io.BytesIO(with_text.content)).convert("RGB"))
    assert not np.array_equal(first[:40, :60], second[:40, :60])


def test_dehaze_stage_runs_through_api(client, image_bytes):
    meta = upload(client, image_bytes)
    resp = client.post(
        "/api/v1/render",
        json={"imageId": meta["imageId"], "ops": {"advanced": {"dehaze": 70}}, "maxSize": 256},
    )
    assert resp.status_code == 200
    assert resp.json()["appliedStages"] == ["dehaze"]
