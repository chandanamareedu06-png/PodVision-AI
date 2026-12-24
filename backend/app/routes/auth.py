"""Authentication routes: register, login, logout, and current user."""

from __future__ import annotations

from flask import Blueprint, g
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from app.database.mongodb import USERS_COLLECTION, get_collection
from app.models.user import build_user_document, serialize_user
from app.utils.auth import auth_required, create_access_token, revoke_token
from app.utils.responses import APIError, success_response
from app.utils.validators import (
    get_json_body,
    validate_email,
    validate_name,
    validate_password,
    validate_required_fields,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    """Register a new user account with a Werkzeug-hashed password."""
    body = get_json_body()
    validate_required_fields(body, ["name", "email", "password"])

    name = validate_name(body["name"])
    email = validate_email(body["email"])
    password = validate_password(body["password"])

    users_col = get_collection(USERS_COLLECTION)

    # Proactive uniqueness check; backed by unique index on `email`.
    if users_col.find_one({"email": email}, {"_id": 1}):
        raise APIError(
            "An account with this email address already exists.",
            "EMAIL_ALREADY_EXISTS",
            409,
        )

    password_hash = generate_password_hash(password)
    user_doc = build_user_document(name=name, email=email, password_hash=password_hash)

    try:
        result = users_col.insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise APIError(
            "An account with this email address already exists.",
            "EMAIL_ALREADY_EXISTS",
            409,
        ) from exc

    user_doc["_id"] = result.inserted_id
    return success_response(
        data={"user": serialize_user(user_doc)},
        message="User registered successfully.",
        status_code=201,
    )


@auth_bp.post("/login")
def login():
    """Authenticate an existing user and issue a JWT access token."""
    body = get_json_body()
    validate_required_fields(body, ["email", "password"])

    email = validate_email(body["email"])
    password = body["password"]
    if not isinstance(password, str) or not password:
        raise APIError("Invalid email or password.", "INVALID_CREDENTIALS", 401)

    users_col = get_collection(USERS_COLLECTION)
    user_doc = users_col.find_one({"email": email})

    # Return identical error messages whether the email or password is wrong.
    if not user_doc or not check_password_hash(user_doc.get("password_hash", ""), password):
        raise APIError("Invalid email or password.", "INVALID_CREDENTIALS", 401)

    if not user_doc.get("is_active", True):
        raise APIError("User account is disabled.", "ACCOUNT_DISABLED", 403)

    access_token, expires_in = create_access_token(str(user_doc["_id"]))
    return success_response(
        data={
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": expires_in,
            "user": serialize_user(user_doc),
        },
        message="Login successful.",
        status_code=200,
    )


@auth_bp.post("/logout")
@auth_required
def logout():
    """Revoke the caller's current JWT access token using MongoDB blocklist."""
    payload = g.token_payload
    revoke_token(
        jti=payload["jti"],
        exp_claim=payload["exp"],
        user_id=str(g.current_user_id),
    )
    return success_response(
        data={},
        message="Logged out successfully.",
        status_code=200,
    )


@auth_bp.get("/me")
@auth_required
def get_current_user():
    """Return the currently authenticated user's safe profile information."""
    return success_response(
        data={"user": serialize_user(g.current_user)},
        message="Authenticated user retrieved successfully.",
        status_code=200,
    )
