"""Pytest fixtures and in-memory collection double for route unit tests.

NOTE: Production code NEVER uses fake databases or mock auth. This test double lives
strictly inside `tests/` to exercise Flask routes, validation, Werkzeug hashing, JWT
lifecycle, and ownership enforcement when MongoDB Atlas credentials are not set.
Live MongoDB Atlas tests are marked with `@pytest.mark.integration`.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import pytest
from bson import ObjectId
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

# Ensure `backend/` is importable when pytest runs from repository root or backend/.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import create_app  # noqa: E402
from app.database import mongodb  # noqa: E402


class _InsertOneResult:
    def __init__(self, inserted_id: ObjectId) -> None:
        self.inserted_id = inserted_id


class _UpdateResult:
    def __init__(self, matched_count: int, modified_count: int) -> None:
        self.matched_count = matched_count
        self.modified_count = modified_count


class _DeleteResult:
    def __init__(self, deleted_count: int) -> None:
        self.deleted_count = deleted_count


class _InMemoryCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, field: str, direction: int = 1) -> "_InMemoryCursor":
        reverse = direction == DESCENDING
        self._docs.sort(key=lambda d: d.get(field), reverse=reverse)
        return self

    def skip(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        for doc in self._docs:
            yield copy.deepcopy(doc)


def _matches(doc: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, expected in query.items():
        if doc.get(key) != expected:
            return False
    return True


def _apply_projection(doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
    copied = copy.deepcopy(doc)
    if not projection:
        return copied
    include_keys = [k for k, v in projection.items() if v == 1]
    exclude_keys = [k for k, v in projection.items() if v == 0]
    if include_keys:
        out = {"_id": copied["_id"]}
        for key in include_keys:
            if key in copied:
                out[key] = copied[key]
        return out
    for key in exclude_keys:
        copied.pop(key, None)
    return copied


class InMemoryCollection:
    """Minimal subset of PyMongo's Collection API for unit-testing route logic."""

    def __init__(self, unique_fields: tuple[str, ...] = ()) -> None:
        self.docs: list[dict[str, Any]] = []
        self.unique_fields = unique_fields

    def insert_one(self, document: dict[str, Any]) -> _InsertOneResult:
        doc = copy.deepcopy(document)
        for field in self.unique_fields:
            value = doc.get(field)
            if any(existing.get(field) == value for existing in self.docs):
                raise DuplicateKeyError(f"Duplicate value for unique field '{field}'.")
        doc.setdefault("_id", ObjectId())
        self.docs.append(doc)
        return _InsertOneResult(doc["_id"])

    def find_one(
        self,
        query: dict[str, Any],
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        for doc in self.docs:
            if _matches(doc, query):
                return _apply_projection(doc, projection)
        return None

    def find(self, query: dict[str, Any]) -> _InMemoryCursor:
        matched = [copy.deepcopy(doc) for doc in self.docs if _matches(doc, query)]
        return _InMemoryCursor(matched)

    def count_documents(self, query: dict[str, Any]) -> int:
        return sum(1 for doc in self.docs if _matches(doc, query))

    def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> _UpdateResult:
        for doc in self.docs:
            if _matches(doc, query):
                if "$set" in update:
                    for key, value in update["$set"].items():
                        doc[key] = copy.deepcopy(value)
                return _UpdateResult(matched_count=1, modified_count=1)
        return _UpdateResult(matched_count=0, modified_count=0)

    def delete_one(self, query: dict[str, Any]) -> _DeleteResult:
        for index, doc in enumerate(self.docs):
            if _matches(doc, query):
                self.docs.pop(index)
                return _DeleteResult(deleted_count=1)
        return _DeleteResult(deleted_count=0)


@pytest.fixture()
def app():
    """Create a Flask test app configured for unit tests without connecting to Atlas."""
    application = create_app(config_name="testing", init_db=False)
    yield application


@pytest.fixture()
def client(app):
    """Flask test client without a mocked DB (useful for health/error tests)."""
    return app.test_client()


@pytest.fixture()
def fake_collections(monkeypatch):
    """Patch mongodb.get_collection with isolated in-memory collections per test."""
    collections = {
        mongodb.USERS_COLLECTION: InMemoryCollection(unique_fields=("email",)),
        mongodb.PODCASTS_COLLECTION: InMemoryCollection(),
        mongodb.REVOKED_TOKENS_COLLECTION: InMemoryCollection(unique_fields=("jti",)),
    }

    def _get_collection(name: str):
        if name not in collections:
            collections[name] = InMemoryCollection()
        return collections[name]

    monkeypatch.setattr(mongodb, "get_collection", _get_collection)
    monkeypatch.setattr("app.routes.auth.get_collection", _get_collection)
    monkeypatch.setattr("app.routes.podcasts.get_collection", _get_collection)
    monkeypatch.setattr("app.utils.auth.get_collection", _get_collection)
    return collections


def register_and_login(
    client,
    name: str = "Test User",
    email: str = "user@example.com",
    password: str = "Password123",
) -> tuple[str, dict[str, Any]]:
    """Helper to register a user, log them in, and return `(access_token, user)`."""
    reg_res = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg_res.status_code == 201, reg_res.get_json()

    login_res = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200, login_res.get_json()
    data = login_res.get_json()["data"]
    return data["access_token"], data["user"]
