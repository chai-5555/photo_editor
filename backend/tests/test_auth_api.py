import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException, Response
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import auth, config, db, rate_limit
from app.dependencies import get_client_ip
from app.main import app
from app.routers import auth as auth_router
from app.schemas import LoginRequest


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


def test_login_clears_failure_counter_after_success(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    name = unique_name()
    headers = {"X-Forwarded-For": "203.0.113.101"}
    assert client.post(
        "/api/v1/auth/register",
        json={"username": name, "password": "password-123"},
        headers=headers,
    ).status_code == 201
    client.cookies.clear()
    for _ in range(3):
        assert client.post(
            "/api/v1/auth/login",
            json={"username": name, "password": "wrong-pass-1"},
            headers=headers,
        ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"username": name, "password": "password-123"},
        headers=headers,
    ).status_code == 200
    client.cookies.clear()
    for _ in range(5):
        assert client.post(
            "/api/v1/auth/login",
            json={"username": name, "password": "wrong-pass-1"},
            headers=headers,
        ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"username": name, "password": "wrong-pass-1"},
        headers=headers,
    ).status_code == 429


def test_total_login_attempt_limit(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    headers = {"X-Forwarded-For": "203.0.113.102"}
    codes = [
        client.post(
            "/api/v1/auth/login",
            json={"username": f"!{i}", "password": "password-123"},
            headers=headers,
        ).status_code
        for i in range(31)
    ]
    assert codes[:30] == [401] * 30
    assert codes[30] == 429


def test_login_accepts_outer_whitespace_and_uppercase(client):
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    client.cookies.clear()
    r = client.post(
        "/api/v1/auth/login",
        json={"username": f"  {name.upper()}  ", "password": "password-123"},
    )
    assert r.status_code == 200


def test_invalid_login_input_is_rejected_before_password_check(client, monkeypatch):
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    client.cookies.clear()
    called = []

    def boom(*args, **kwargs):
        called.append(1)
        raise AssertionError("authenticate should not be called")

    monkeypatch.setattr(auth, "authenticate", boom)
    for username, password in [
        ("!", "password-123"),
        ("用户", "password-123"),
        ("a" * 64, "password-123"),
        (name, "p" * 200),
    ]:
        r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert r.status_code == 401 and r.json()["code"] == "INVALID_CREDENTIALS"
    assert called == []


def test_cross_site_auth_posts_are_rejected(client):
    name = unique_name()
    assert client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"}).status_code == 201
    client.cookies.clear()

    evil = {"Origin": "https://evil.example", "Host": "photo.example"}
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"username": name, "password": "password-123"},
        headers=evil,
    )
    assert bad_login.status_code == 403 and bad_login.json()["code"] == "CSRF_REJECTED"
    assert "set-cookie" not in bad_login.headers
    assert client.post(
        "/api/v1/auth/register",
        json={"username": unique_name(), "password": "password-123"},
        headers=evil,
    ).status_code == 403
    assert client.post("/api/v1/auth/logout", headers=evil).status_code == 403

    cross_site = {"Sec-Fetch-Site": "cross-site", "Host": "photo.example"}
    assert client.post(
        "/api/v1/auth/login",
        json={"username": name, "password": "password-123"},
        headers=cross_site,
    ).status_code == 403

    same_origin = {"Origin": "https://photo.example", "Host": "photo.example"}
    assert client.post(
        "/api/v1/auth/login",
        json={"username": name, "password": "password-123"},
        headers=same_origin,
    ).status_code == 200


def test_logout_without_session_does_not_delete_cookie(client):
    client.cookies.clear()
    r = client.post("/api/v1/auth/logout")
    assert r.status_code == 204
    assert "set-cookie" not in r.headers


def test_malformed_cookie_variants_return_401(client):
    client.cookies.clear()
    for value in ["", "x" * 5000, '"quoted"', "not-a-real-token"]:
        r = client.get("/api/v1/auth/me", headers={"Cookie": f"photolab_session={value}"})
        assert r.status_code == 401


def test_old_session_token_rejected_after_logout(client):
    name = unique_name()
    r = client.post("/api/v1/auth/register", json={"username": name, "password": "password-123"})
    assert r.status_code == 201
    token = r.headers["set-cookie"].split("photolab_session=", 1)[1].split(";", 1)[0]
    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.clear()
    replay = client.get("/api/v1/auth/me", headers={"Cookie": f"photolab_session={token}"})
    assert replay.status_code == 401


def test_login_failure_limit_is_atomic_under_concurrency(monkeypatch):
    name = unique_name()
    auth.create_user(name, "password-123")
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    ip = "203.0.113.199"
    barrier = threading.Barrier(6)

    def attempt(_):
        request = Request(
            {
                "type": "http",
                "headers": [(b"x-forwarded-for", ip.encode())],
                "client": ("127.0.0.1", 1234),
            }
        )
        barrier.wait()
        try:
            auth_router.login(
                LoginRequest(username=name, password="wrong-pass-1"),
                request,
                Response(),
            )
        except HTTPException as exc:
            return exc.status_code
        return 200

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(attempt, range(6)))
    assert sorted(codes) == [401] * 5 + [429]


def test_login_rate_limit_keys_are_bounded(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_DISABLED", False)
    headers = {"X-Forwarded-For": "203.0.113.150"}
    r = client.post(
        "/api/v1/auth/login",
        json={"username": "a" * 3000, "password": "wrong-pass-1"},
        headers=headers,
    )
    assert r.status_code == 401
    assert all(len(key) <= 120 for key in rate_limit.limiter._events)
