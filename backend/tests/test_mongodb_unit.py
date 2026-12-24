"""Tests for MongoDB collection/index setup and optional live Atlas integration."""

from __future__ import annotations

import os

import pytest

from app import create_app
from app.database import mongodb


class _FakeIndexCollection:
    def __init__(self) -> None:
        self.indexes: list[tuple[list[tuple[str, int]], dict]] = []

    def create_index(self, keys, **kwargs):
        self.indexes.append((list(keys), kwargs))
        return kwargs.get("name", "idx")


class _FakeIndexDB:
    def __init__(self) -> None:
        self.created_collections: list[str] = []
        self.collections: dict[str, _FakeIndexCollection] = {}

    def list_collection_names(self):
        return list(self.created_collections)

    def create_collection(self, name: str):
        self.created_collections.append(name)
        self.collections[name] = _FakeIndexCollection()

    def __getitem__(self, name: str) -> _FakeIndexCollection:
        if name not in self.collections:
            self.collections[name] = _FakeIndexCollection()
        return self.collections[name]


def test_ensure_collections_and_indexes_creates_all_required_collections():
    fake_db = _FakeIndexDB()
    summary = mongodb.ensure_collections_and_indexes(fake_db)

    expected = set(mongodb.REQUIRED_COLLECTIONS) | {mongodb.REVOKED_TOKENS_COLLECTION}
    assert set(fake_db.created_collections) == expected
    assert summary["total_collections"] == 12

    # Check unique email index on users
    user_indexes = fake_db[mongodb.USERS_COLLECTION].indexes
    assert any(
        keys == [("email", 1)] and opts.get("unique") is True
        for keys, opts in user_indexes
    )

    # Check user_id index on podcasts
    podcast_indexes = fake_db[mongodb.PODCASTS_COLLECTION].indexes
    assert any(keys == [("user_id", 1)] for keys, _ in podcast_indexes)

    # Check podcast_id & created_at indexes on all podcast-related collections
    for col_name in (
        mongodb.TRANSCRIPTS_COLLECTION,
        mongodb.SPEAKERS_COLLECTION,
        mongodb.SUMMARIES_COLLECTION,
        mongodb.TOPICS_COLLECTION,
        mongodb.CHAPTERS_COLLECTION,
        mongodb.QUOTATIONS_COLLECTION,
        mongodb.SENTIMENTS_COLLECTION,
        mongodb.GENERATED_ASSETS_COLLECTION,
        mongodb.QUIZZES_COLLECTION,
    ):
        indexes = fake_db[col_name].indexes
        assert any(keys == [("podcast_id", 1)] for keys, _ in indexes), col_name
        assert any(keys == [("created_at", -1)] for keys, _ in indexes), col_name

    # Check TTL index on revoked_tokens
    revoked_indexes = fake_db[mongodb.REVOKED_TOKENS_COLLECTION].indexes
    assert any(
        keys == [("jti", 1)] and opts.get("unique") is True
        for keys, opts in revoked_indexes
    )
    assert any(
        keys == [("expires_at", 1)] and opts.get("expireAfterSeconds") == 0
        for keys, opts in revoked_indexes
    )


def test_init_mongodb_with_placeholder_uri_returns_false():
    app = create_app(config_name="testing", init_db=False)
    app.config["MONGO_URI"] = "mongodb+srv://<username>:<password>@<cluster>/<database>"
    assert mongodb.init_mongodb(app) is False
    status = mongodb.test_connection()
    assert status["connected"] is False
    assert status["status"] == "not_configured"


def test_init_mongodb_sanitizes_connection_error_message(monkeypatch):
    from pymongo.errors import ConfigurationError

    def _boom(*_args, **_kwargs):
        raise ConfigurationError("secret-user:secret-pass@bad-host.example")

    monkeypatch.setattr(mongodb, "MongoClient", _boom)
    app = create_app(config_name="testing", init_db=False)
    app.config["MONGO_URI"] = "mongodb+srv://realuser:realpass@cluster0.mongodb.net/podvision_ai"

    assert mongodb.init_mongodb(app) is False
    status = mongodb.test_connection()
    assert status["connected"] is False
    assert "secret-pass" not in status["message"]
    assert "realpass" not in status["message"]
    mongodb.close_mongodb()


@pytest.mark.integration
def test_live_mongodb_atlas_connection():
    """Real MongoDB Atlas connectivity check (skipped unless MONGO_URI is configured)."""
    uri = os.getenv("MONGO_URI", "")
    if mongodb._is_placeholder_uri(uri):
        pytest.skip("MONGO_URI is not configured with real MongoDB Atlas credentials.")

    app = create_app(config_name="development", init_db=True)
    assert app is not None
    status = mongodb.test_connection()
    assert status["connected"] is True, status["message"]
