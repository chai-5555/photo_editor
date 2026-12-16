import uuid

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import config, db
from app.dependencies import get_client_ip
from app.main import app


def unique_name() -> str:
    return f"u_{uuid.uuid4().hex[:10]}"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_register_login_me_logout_flow(client):
    name = unique_name()
    r = client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"})
    assert r.status_code == 201 and r.json()["username"] == name
    cookie = r.headers["set-cookie"].lower()
    assert "photolab_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie and "max-age=" in cookie
    assert client.get("/api/v1/auth/me").json()["username"] == name
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.post("/api/v1/auth/logout").status_code == 204  # 无会话也幂等
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": name, "password": "wrong-pass-1"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": name, "password": "password-123"}).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_register_duplicate_and_validation_errors(client):
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    dup = client.post("/api/v1/auth/register", json={"username": name.upper(), "password": "password-123"})
    assert dup.status_code == 409 and dup.json()["code"] == "USERNAME_TAKEN"
    bad = client.post("/api/v1/auth/register", json={"username": "a!", "password": "password-123"})
    assert bad.status_code == 400 and bad.json()["code"] == "INVALID_USERNAME"
    weak = client.post("/api/v1/auth/register", json={"username": unique_name(), "password": "short"})
    assert weak.status_code == 400 and weak.json()["code"] == "WEAK_PASSWORD"


def test_forged_and_expired_cookie_return_401(client):
    client.cookies.clear()
    client.cookies.set("photolab_session", "forged-" + "x" * 200)
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.clear()
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    conn = db.connect()
    try:
        conn.execute("UPDATE sessions SET expires_at = 0")
        conn.commit()
    finally:
        conn.close()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_get_client_ip_prefers_forwarded_for_then_real_ip_then_client():
    req = Request({"type": "http", "headers": [(b"x-forwarded-for", b"203.0.113.7, 10.0.0.1")], "client": ("10.0.0.2", 1234)})
    assert get_client_ip(req) == "203.0.113.7"
    req2 = Request({"type": "http", "headers": [(b"x-real-ip", b"203.0.113.8")], "client": ("10.0.0.2", 1234)})
    assert get_client_ip(req2) == "203.0.113.8"
    req3 = Request({"type": "http", "headers": [], "client": ("10.0.0.2", 1234)})
    assert get_client_ip(req3) == "10.0.0.2"


def test_register_rate_limit_wiring(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    headers = {"X-Forwarded-For": "198.51.100.77"}
    codes = [
        client.post(
            "/api/v1/auth/register",
            json={"username": unique_name(), "password": "password-123"},
            headers=headers,
        ).status_code
        for _ in range(6)
    ]
    assert codes[:5] == [201] * 5
    assert codes[5] == 429


def test_login_failure_rate_limit_wiring(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    name = unique_name()
    headers = {"X-Forwarded-For": "198.51.100.78"}
    assert client.post(
        "/api/v1/auth/register",
        json={"username": name, "password": "password-123"},
        headers=headers,
    ).status_code == 201
    client.cookies.clear()
    codes = [
        client.post(
            "/api/v1/auth/login",
            json={"username": name, "password": "wrong-pass-1"},
            headers=headers,
        ).status_code
        for _ in range(6)
    ]
    assert codes[:5] == [401] * 5 and codes[5] == 429
