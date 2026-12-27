"""接口冒烟测试：上传 → 渲染 → 取图 → 导出。"""

import io
import uuid
from pathlib import Path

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
    assert body["backend"] == "mediapipe"
    assert body["available"] is True
    assert isinstance(body["faces"], list)
    assert body["timeMs"] >= 0


@pytest.mark.parametrize("sample, count", [
    ("portrait-01.jpg", 1),
    ("group-01.jpg", 5),
    ("landscape-01.jpg", 0),
])
def test_mediapipe_sample_boxes(client, sample, count):
    import mediapipe as mp

    image = Path(__file__).resolve().parents[2] / "public" / "samples" / sample
    meta = upload(client, image.read_bytes())
    resp = client.post("/api/v1/faces/detect", json={"imageId": meta["imageId"], "maxSize": 640})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    boxes, landmarks = data["faces"], data["landmarks"]
    assert len(boxes) == len(landmarks) == count
    for box, points in zip(boxes, landmarks):
        assert len(points) == 478
        xs, ys = zip(*points)
        assert max(0, min(xs)) == pytest.approx(box["x"])
        assert max(0, min(ys)) == pytest.approx(box["y"])
        assert min(1, max(xs)) == pytest.approx(box["x"] + box["w"])
        assert min(1, max(ys)) == pytest.approx(box["y"] + box["h"])
        assert set(box) == {"x", "y", "w", "h"}
        assert 0 <= box["x"] < box["x"] + box["w"] <= 1
        assert 0 <= box["y"] < box["y"] + box["h"] <= 1
    if count:
        edges = mp.tasks.vision.FaceLandmarksConnections.FACE_LANDMARKS_FACE_OVAL
        faces = [dict(box, outline=[points[edge.start] for edge in edges])
                 for box, points in zip(boxes, landmarks)]
        ops = {"portrait": {"faces": faces, "whiten": 20}}
        preview = client.post("/api/v1/render", json={"imageId": meta["imageId"], "ops": ops})
        assert preview.status_code == 200, preview.text
        assert len(preview.json()["faceBoxes"]) == count
        for source, mapped in zip(faces, preview.json()["faceBoxes"]):
            assert len(mapped["outline"]) == 36
            np.testing.assert_allclose(mapped["outline"], source["outline"])
        assert preview.json()["faceViewport"] == [0, 0, 1, 1]
        assert "portrait" in preview.json()["appliedStages"]


def test_faces_detect_unknown_image(client):
    resp = client.post("/api/v1/faces/detect", json={"imageId": "img_nope"})
    assert resp.status_code == 404


def test_face_detector_unavailable_is_not_an_empty_detection(client, image_bytes, monkeypatch):
    from app.algorithms import face

    meta = upload(client, image_bytes)
    monkeypatch.setattr(face, "available", lambda: False)
    resp = client.post("/api/v1/faces/detect", json={"imageId": meta["imageId"]})
    assert resp.status_code == 503
    assert resp.json()["code"] == "FACE_MODEL_UNAVAILABLE"


def test_portrait_preview_and_export_share_the_same_face_coordinates(client, image_bytes):
    meta = upload(client, image_bytes)
    ops = {
        "crop": {"rotate": 90},
        "portrait": {"faces": [{"x": 0.1, "y": 0.15, "w": 0.2, "h": 0.3}], "whiten": 100},
    }
    payload = {"imageId": meta["imageId"], "ops": ops}
    preview = client.post("/api/v1/render", json=payload).json()
    assert preview["faceBoxes"] == [pytest.approx(dict(x=0.55, y=0.1, w=0.3, h=0.2))]
    assert preview["appliedStages"] == ["geometry", "portrait"]
    resp = client.post("/api/v1/export", json={**payload, "options": {"format": "png"}})
    out = np.array(Image.open(io.BytesIO(resp.content)))
    original = np.rot90(np.array(Image.open(io.BytesIO(image_bytes))), k=-1)
    changed = np.any(out != original, axis=-1)
    assert changed[24, 56]
    changed[12:36, 44:68] = False
    assert not changed.any()


def test_contour_changes_the_mask_even_when_the_box_stays_the_same(client, image_bytes):
    meta = upload(client, image_bytes)
    face = dict(x=0.1, y=0.1, w=0.8, h=0.8)
    ops = {"portrait": {"faces": [face], "whiten": 100}}
    payload = {"imageId": meta["imageId"], "ops": ops}
    face["outline"] = [(0.1, 0.1), (0.9, 0.1), (0.1, 0.9)]
    first = client.post("/api/v1/render", json=payload).json()
    face["outline"] = [(0.9, 0.9), (0.9, 0.1), (0.1, 0.9)]
    second = client.post("/api/v1/render", json=payload).json()
    assert first["histogram"] != second["histogram"]
    response = client.post("/api/v1/export", json={**payload, "options": {"format": "png"}})
    assert response.status_code == 200
    exported = np.array(Image.open(io.BytesIO(response.content)))
    original = np.array(Image.open(io.BytesIO(image_bytes)))
    changed = np.any(exported != original, axis=-1)
    y, x = np.indices(changed.shape)
    u, v = (x + 0.5) / 120, (y + 0.5) / 80
    assert changed[54, 90]
    assert not changed[(u > 0.9) | (v > 0.9) | (u + v < 1)].any()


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
