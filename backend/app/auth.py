"""用户与会话：用户名规则、Argon2 密码哈希、随机 Session token。"""

from __future__ import annotations

import hashlib
import re
import secrets
import sqlite3
import threading
import time

from argon2 import PasswordHasher

from . import db
from .config import SESSION_DAYS

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,32}$")
PASSWORD_MIN = 8
PASSWORD_MAX = 128

_HASH_SEMAPHORE = threading.BoundedSemaphore(2)
_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)
_DUMMY_HASH = _hasher.hash("photo-editor-dummy-password")


class AuthError(Exception):
    """账号相关错误，带 HTTP 语义。"""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def normalize_username(username: str) -> str:
    return username.strip().lower()


def validate_username(username: str) -> str:
    name = normalize_username(username)
    if not USERNAME_RE.fullmatch(name):
        raise AuthError("INVALID_USERNAME", "用户名需为 3-32 位字母、数字或下划线", 400)
    return name


def validate_password(password: str) -> None:
    if not (PASSWORD_MIN <= len(password) <= PASSWORD_MAX):
        raise AuthError("WEAK_PASSWORD", "密码长度需为 8-128 个字符", 400)


def _verify_password(password_hash: str, password: str) -> bool:
    try:
        with _HASH_SEMAPHORE:
            _hasher.verify(password_hash, password)
        return True
    except Exception:  # noqa: BLE001 - 哈希格式异常也按密码错误处理
        return False


def create_user(username: str, password: str) -> dict:
    name = validate_username(username)
    validate_password(password)
    with _HASH_SEMAPHORE:
        password_hash = _hasher.hash(password)
    now = int(time.time())
    conn = db.connect()
    try:
        cur = conn.execute(
            "INSERT INTO users(username, password_hash, created_at) VALUES (?, ?, ?)",
            (name, password_hash, now),
        )
        conn.commit()
        return {"id": int(cur.lastrowid), "username": name}
    except sqlite3.IntegrityError as exc:
        raise AuthError("USERNAME_TAKEN", "用户名已被注册", 409) from exc
    finally:
        conn.close()


def authenticate(username: str, password: str) -> dict:
    name = normalize_username(username)
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?", (name,)
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        _verify_password(_DUMMY_HASH, password)
        raise AuthError("INVALID_CREDENTIALS", "用户名或密码错误", 401)
    if not _verify_password(row["password_hash"], password):
        raise AuthError("INVALID_CREDENTIALS", "用户名或密码错误", 401)
    return {"id": int(row["id"]), "username": row["username"]}


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id: int) -> tuple[str, int]:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    expires_at = now + SESSION_DAYS * 86400
    conn = db.connect()
    try:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "INSERT INTO sessions(token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (_hash_token(token), user_id, now, expires_at),
        )
        conn.commit()
    finally:
        conn.close()
    return token, expires_at


def get_user_by_session_token(token: str | None) -> dict | None:
    if not token:
        return None
    now = int(time.time())
    conn = db.connect()
    try:
        row = conn.execute(
            """
            SELECT u.id, u.username
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (_hash_token(token), now),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {"id": int(row["id"]), "username": row["username"]}


def delete_session(token: str) -> None:
    if not token:
        return
    conn = db.connect()
    try:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))
        conn.commit()
    finally:
        conn.close()
