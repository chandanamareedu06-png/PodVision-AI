"""Unit tests for authentication endpoints and JWT lifecycle."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from app.database import mongodb
from tests.conftest import register_and_login


def test_register_success_hashes_password_and_hides_hash(client, fake_collections):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Sharma",
            "email": "Aarav@Example.com",
            "password": "Password123",
        },
    )
    body = res.get_json()

    assert res.status_code == 201
    assert body["success"] is True
    user = body["data"]["user"]
    assert user["email"] == "aarav@example.com"
    assert user["name"] == "Aarav Sharma"
    assert "password_hash" not in user
    assert "password" not in user

    stored = fake_collections[mongodb.USERS_COLLECTION].docs[0]
    assert stored["password_hash"] != "Password123"
    assert stored["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_register_duplicate_email_returns_409(client, fake_collections):
    payload = {
        "name": "Aarav",
        "email": "dup@example.com",
        "password": "Password123",
    }
    first = client.post("/api/auth/register", json=payload)
    second = client.post("/api/auth/register", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.get_json()["error_code"] == "EMAIL_ALREADY_EXISTS"


def test_register_validation_errors(client, fake_collections):
    missing = client.post("/api/auth/register", json={"email": "a@b.com"})
    assert missing.status_code == 400
    assert missing.get_json()["error_code"] == "MISSING_FIELDS"

    bad_email = client.post(
        "/api/auth/register",
        json={"name": "Aarav", "email": "not-an-email", "password": "Password123"},
    )
    assert bad_email.status_code == 400
    assert bad_email.get_json()["error_code"] == "INVALID_EMAIL"

    weak_pw = client.post(
        "/api/auth/register",
        json={"name": "Aarav", "email": "aarav@example.com", "password": "short"},
    )
    assert weak_pw.status_code == 400
    assert weak_pw.get_json()["error_code"] == "WEAK_PASSWORD"

    non_json = client.post("/api/auth/register", data="plain text")
    assert non_json.status_code == 415
    assert non_json.get_json()["error_code"] == "INVALID_CONTENT_TYPE"


def test_login_valid_and_invalid_credentials(app, client, fake_collections):
    client.post(
        "/api/auth/register",
        json={
            "name": "Priya",
            "email": "priya@example.com",
            "password": "Password123",
        },
    )

    ok_res = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "Password123"},
    )
    ok_body = ok_res.get_json()
    assert ok_res.status_code == 200
    assert ok_body["success"] is True
    assert "access_token" in ok_body["data"]
    assert ok_body["data"]["token_type"] == "Bearer"
    assert "password_hash" not in ok_body["data"]["user"]

    decoded = jwt.decode(
        ok_body["data"]["access_token"],
        app.config["JWT_SECRET_KEY"],
        algorithms=["HS256"],
    )
    assert decoded["sub"] == ok_body["data"]["user"]["id"]
    assert decoded["type"] == "access"
    assert "jti" in decoded
    assert "exp" in decoded

    bad_pw = client.post(
        "/api/auth/login",
        json={"email": "priya@example.com", "password": "WrongPassword1"},
    )
    bad_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert bad_pw.status_code == 401
    assert bad_email.status_code == 401
    assert bad_pw.get_json()["error_code"] == "INVALID_CREDENTIALS"
    assert bad_pw.get_json()["message"] == bad_email.get_json()["message"]


def test_me_requires_valid_token_and_handles_expiry(app, client, fake_collections):
    token, user = register_and_login(client, email="me@example.com")

    # Missing token
    res_missing = client.get("/api/auth/me")
    assert res_missing.status_code == 401
    assert res_missing.get_json()["error_code"] == "MISSING_TOKEN"

    # Bad header format
    res_bad_hdr = client.get("/api/auth/me", headers={"Authorization": token})
    assert res_bad_hdr.status_code == 401
    assert res_bad_hdr.get_json()["error_code"] == "INVALID_AUTH_HEADER"

    # Expired token
    expired_payload = {
        "sub": user["id"],
        "jti": "expired-jti-123",
        "type": "access",
        "iat": datetime.now(timezone.utc) - timedelta(hours=2),
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),
    }
    expired_token = jwt.encode(
        expired_payload, app.config["JWT_SECRET_KEY"], algorithm="HS256"
    )
    res_expired = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert res_expired.status_code == 401
    assert res_expired.get_json()["error_code"] == "TOKEN_EXPIRED"

    # Valid token
    res_ok = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res_ok.status_code == 200
    assert res_ok.get_json()["data"]["user"]["email"] == "me@example.com"
    assert "password_hash" not in res_ok.get_json()["data"]["user"]


def test_logout_revokes_token(client, fake_collections):
    token, _user = register_and_login(client, email="logout@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert logout_res.get_json()["success"] is True

    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert me_after.get_json()["error_code"] == "TOKEN_REVOKED"


def test_rejects_wrong_token_type_and_non_string_claims(app, client, fake_collections):
    _token, user = register_and_login(client, email="claims@example.com")
    now = datetime.now(timezone.utc)

    wrong_type = jwt.encode(
        {
            "sub": user["id"],
            "jti": "refresh-jti",
            "type": "refresh",
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        app.config["JWT_SECRET_KEY"],
        algorithm="HS256",
    )
    res_type = client.get("/api/auth/me", headers={"Authorization": f"Bearer {wrong_type}"})
    assert res_type.status_code == 401
    assert res_type.get_json()["error_code"] == "INVALID_TOKEN"

    blank_jti = jwt.encode(
        {
            "sub": user["id"],
            "jti": "   ",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        app.config["JWT_SECRET_KEY"],
        algorithm="HS256",
    )
    res_jti = client.get("/api/auth/me", headers={"Authorization": f"Bearer {blank_jti}"})
    assert res_jti.status_code == 401
    assert res_jti.get_json()["error_code"] == "INVALID_TOKEN"
