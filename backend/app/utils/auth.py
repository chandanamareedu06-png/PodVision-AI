"""JWT generation, validation, revocation (logout blocklist), and auth decorator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any
from uuid import uuid4

import jwt
from flask import current_app, g, request
from pymongo.errors import DuplicateKeyError

from app.database.mongodb import (
    REVOKED_TOKENS_COLLECTION,
    USERS_COLLECTION,
    get_collection,
)

from .responses import APIError
from .validators import parse_object_id


def create_access_token(user_id: str) -> tuple[str, int]:
    """Create a signed JWT access token containing user ID (`sub`), `jti`, and expiry.

    Returns:
        A tuple of `(token_string, expires_in_seconds)`.
    """
    now = datetime.now(timezone.utc)
    expires_hours = int(current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES_HOURS", 24))
    expires_at = now + timedelta(hours=expires_hours)

    payload = {
        "sub": str(user_id),
        "jti": str(uuid4()),
        "type": "access",
        "iat": now,
        "exp": expires_at,
    }
    token = jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config.get("JWT_ALGORITHM", "HS256"),
    )
    return token, expires_hours * 3600


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token's signature, expiry, and claims."""
    try:
        payload = jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=[current_app.config.get("JWT_ALGORITHM", "HS256")],
            options={"require": ["sub", "jti", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise APIError("Authentication token has expired.", "TOKEN_EXPIRED", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise APIError("Invalid authentication token.", "INVALID_TOKEN", 401) from exc

    if payload.get("type") != "access":
        raise APIError("Invalid token type.", "INVALID_TOKEN", 401)
    if not isinstance(payload.get("sub"), str) or not payload["sub"].strip():
        raise APIError("Invalid token subject claim.", "INVALID_TOKEN", 401)
    if not isinstance(payload.get("jti"), str) or not payload["jti"].strip():
        raise APIError("Invalid token identifier claim.", "INVALID_TOKEN", 401)

    return payload


def extract_bearer_token() -> str:
    """Extract the JWT string from the HTTP `Authorization: Bearer <token>` header."""
    auth_header = request.headers.get("Authorization", "").strip()
    if not auth_header:
        raise APIError("Authentication token is required.", "MISSING_TOKEN", 401)

    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise APIError(
            "Authorization header must follow the format: Bearer <token>.",
            "INVALID_AUTH_HEADER",
            401,
        )
    return parts[1]


def revoke_token(jti: str, exp_claim: int | float, user_id: str) -> None:
    """Persist a revoked token ID in MongoDB until its natural expiration (TTL index).

    Strategy:
        Stateless JWTs cannot be deleted on the server by themselves. On logout, we
        record the token's unique `jti` and UTC `expires_at` in `revoked_tokens`.
        A MongoDB TTL index on `expires_at` (`expireAfterSeconds=0`) automatically
        purges entries once they expire, keeping the collection bounded.
    """
    expires_at = datetime.fromtimestamp(float(exp_claim), tz=timezone.utc)
    revoked_col = get_collection(REVOKED_TOKENS_COLLECTION)
    try:
        revoked_col.insert_one(
            {
                "jti": jti,
                "user_id": parse_object_id(user_id, "user_id"),
                "revoked_at": datetime.now(timezone.utc),
                "expires_at": expires_at,
            }
        )
    except DuplicateKeyError:
        # Already revoked; treat logout as idempotent.
        pass


def is_token_revoked(jti: str) -> bool:
    """Return True if the token's `jti` exists in the revocation blocklist."""
    revoked_col = get_collection(REVOKED_TOKENS_COLLECTION)
    return revoked_col.find_one({"jti": jti}, {"_id": 1}) is not None


def auth_required(fn):
    """Decorator enforcing a valid, non-revoked JWT access token on a route.

    Populates on Flask `g`:
        - `g.current_user`: user document from MongoDB (with password_hash excluded)
        - `g.current_user_id`: BSON ObjectId of the authenticated user
        - `g.token_payload`: decoded JWT claims (including `jti` and `exp`)
    """

    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = extract_bearer_token()
        payload = decode_access_token(token)

        jti = payload["jti"]
        if is_token_revoked(jti):
            raise APIError(
                "Authentication token has been revoked. Please log in again.",
                "TOKEN_REVOKED",
                401,
            )

        user_id = parse_object_id(payload["sub"], "user_id")
        users_col = get_collection(USERS_COLLECTION)
        user_doc = users_col.find_one({"_id": user_id}, {"password_hash": 0})
        if not user_doc:
            raise APIError("User associated with this token no longer exists.", "UNAUTHORIZED", 401)
        if not user_doc.get("is_active", True):
            raise APIError("User account is disabled.", "ACCOUNT_DISABLED", 403)

        g.current_user = user_doc
        g.current_user_id = user_doc["_id"]
        g.token_payload = payload
        return fn(*args, **kwargs)

    return wrapper
