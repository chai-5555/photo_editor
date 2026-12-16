import pytest

from app import auth, db
from app.auth import AuthError


@pytest.fixture(autouse=True)
def clean_db():
    db.init_db()
    conn = db.connect()
    try:
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM users")
        conn.commit()
    finally:
        conn.close()
    yield


def test_create_user_validates_username_and_password():
    for bad in ["", "ab", "a b", "用户", "a" * 33]:
        with pytest.raises(AuthError) as exc:
            auth.create_user(bad, "password-123")
        assert exc.value.code == "INVALID_USERNAME"
    with pytest.raises(AuthError) as exc:
        auth.create_user("good_name", "short")
    assert exc.value.code == "WEAK_PASSWORD"


def test_password_boundaries_and_unicode_accepted():
    for pw in ["a" * 7, "a" * 129]:
        with pytest.raises(AuthError) as exc:
            auth.create_user(f"u_bad_{len(pw)}", pw)
        assert exc.value.code == "WEAK_PASSWORD"
    for pw in ["a" * 8, "a" * 128, "密码abc12345"]:
        user = auth.create_user(f"u_ok_{len(pw)}", pw)
        assert auth.authenticate(user["username"], pw)["id"] == user["id"]


def test_create_user_hashes_password_with_argon2():
    user = auth.create_user("Alice_01", "password-123")
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT username, password_hash FROM users WHERE id = ?", (user["id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["username"] == "alice_01"
    assert row["password_hash"].startswith("$argon2")
    assert "password-123" not in row["password_hash"]
    assert auth.authenticate("alice_01", "password-123")["username"] == "alice_01"


def test_username_normalized_trimmed_and_case_insensitive():
    user = auth.create_user("  Alice_01  ", "password-123")
    assert user["username"] == "alice_01"
    with pytest.raises(AuthError) as exc:
        auth.create_user("ALICE_01", "password-456")
    assert exc.value.code == "USERNAME_TAKEN" and exc.value.status == 409
    assert auth.authenticate("  ALICE_01 ", "password-123")["id"] == user["id"]


def test_authenticate_rejects_unknown_user_and_wrong_password():
    auth.create_user("bob_01", "password-123")
    for name, pw in [("bob_01", "wrong-password"), ("nobody", "password-123")]:
        with pytest.raises(AuthError) as exc:
            auth.authenticate(name, pw)
        assert exc.value.code == "INVALID_CREDENTIALS" and exc.value.status == 401


def test_sessions_create_resolve_expire_delete():
    user = auth.create_user("carol_01", "password-123")
    token, expires_at = auth.create_session(user["id"])
    assert auth.get_user_by_session_token(token)["id"] == user["id"]
    assert auth.get_user_by_session_token("forged") is None
    assert db.cleanup_expired_sessions(now=expires_at + 1) >= 1
    assert auth.get_user_by_session_token(token) is None
    token2, _ = auth.create_session(user["id"])
    auth.delete_session(token2)
    assert auth.get_user_by_session_token(token2) is None
