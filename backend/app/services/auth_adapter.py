"""Authentication adapter for Member 3 routes.

Defers cleanly to Member 2's authentication middleware when present:
1. Uses ``flask.g.user_id`` or ``flask.g.current_user`` if already populated by
   a ``before_request`` hook or upstream decorator.
2. Delegates to ``app.utils.auth.require_auth`` / ``token_required`` if Member 2
   exposes it.
3. Otherwise verifies ``Authorization: Bearer <jwt>`` using PyJWT against
   ``JWT_SECRET_KEY`` (or ``SECRET_KEY``).
"""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from bson import ObjectId
from flask import current_app, g, request

from app.services.responses import error_response


def _extract_user_id_from_g() -> str | None:
    for attr in ("user_id", "current_user_id"):
        val = getattr(g, attr, None)
        if val:
            return str(val)

    current_user = getattr(g, "current_user", None)
    if isinstance(current_user, dict):
        for key in ("_id", "id", "user_id", "sub"):
            if current_user.get(key):
                return str(current_user[key])
    elif current_user is not None:
        for attr in ("id", "_id", "user_id"):
            val = getattr(current_user, attr, None)
            if val:
                return str(val)
    return None


def _verify_bearer_token() -> tuple[str | None, str | None]:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, "Authorization header with Bearer token is required."

    token = auth_header[len("Bearer ") :].strip()
    if not token:
        return None, "Bearer token is empty."

    secret = current_app.config.get("JWT_SECRET_KEY") or current_app.config.get("SECRET_KEY")
    if not secret:
        return None, "Server JWT secret is not configured."

    try:
        import jwt  # PyJWT
    except ImportError:
        return None, "PyJWT is required for token verification when Member 2 auth middleware is absent."

    algorithm = current_app.config.get("JWT_ALGORITHM", "HS256")
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm])
    except jwt.ExpiredSignatureError:
        return None, "Authentication token has expired."
    except jwt.InvalidTokenError:
        return None, "Invalid authentication token."

    for key in ("sub", "user_id", "id", "_id"):
        if payload.get(key):
            return str(payload[key]), None
    return None, "Authentication token does not contain a user identifier."


def get_current_user_id() -> str:
    """Return the authenticated user's ID string from Flask ``g``."""
    uid = _extract_user_id_from_g()
    if not uid:
        raise PermissionError("Authenticated user context is missing.")
    return uid


def get_current_user_oid() -> ObjectId:
    """Return the authenticated user's MongoDB ObjectId."""
    uid = get_current_user_id()
    if not ObjectId.is_valid(uid):
        raise ValueError("Authenticated user ID is not a valid MongoDB ObjectId.")
    return ObjectId(uid)


def _load_member2_decorator() -> Callable[..., Any] | None:
    try:
        from app.utils import auth as member2_auth  # type: ignore[import-not-found]
    except ImportError:
        return None

    for name in ("auth_required", "require_auth", "jwt_required", "token_required"):
        candidate = getattr(member2_auth, name, None)
        if callable(candidate):
            return candidate
    return None


def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Protect a Member 3 endpoint, integrating smoothly with Member 2 auth."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        # 1. Custom override hook for tests or custom deployments
        custom_resolver = current_app.config.get("AUTH_USER_RESOLVER")
        if callable(custom_resolver):
            uid = custom_resolver()
            if not uid:
                return error_response(
                    "Authentication required.", "UNAUTHORIZED", status_code=401
                )
            g.user_id = str(uid)
            return fn(*args, **kwargs)

        # 2. Upstream hook already populated flask.g
        if _extract_user_id_from_g():
            return fn(*args, **kwargs)

        # 3. Delegate to Member 2 decorator when available
        member2_dec = _load_member2_decorator()
        if member2_dec is not None:
            return member2_dec(fn)(*args, **kwargs)

        # 4. Standard Bearer JWT verification fallback
        uid, err = _verify_bearer_token()
        if err or not uid:
            return error_response(
                err or "Authentication required.", "UNAUTHORIZED", status_code=401
            )
        g.user_id = uid
        return fn(*args, **kwargs)

    return wrapper
