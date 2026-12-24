"""Reusable MongoDB Atlas connection and index initialization using PyMongo."""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.errors import (
    CollectionInvalid,
    ConfigurationError,
    ConnectionFailure,
    PyMongoError,
    ServerSelectionTimeoutError,
)

logger = logging.getLogger(__name__)

# Collection name constants shared across Member 2 and Member 3 modules.
USERS_COLLECTION = "users"
PODCASTS_COLLECTION = "podcasts"
TRANSCRIPTS_COLLECTION = "transcripts"
SPEAKERS_COLLECTION = "speakers"
SUMMARIES_COLLECTION = "summaries"
TOPICS_COLLECTION = "topics"
CHAPTERS_COLLECTION = "chapters"
QUOTATIONS_COLLECTION = "quotations"
SENTIMENTS_COLLECTION = "sentiments"
GENERATED_ASSETS_COLLECTION = "generated_assets"
QUIZZES_COLLECTION = "quizzes"

# Supporting collection for stateless JWT logout/revocation (auto-cleaned via TTL index).
REVOKED_TOKENS_COLLECTION = "revoked_tokens"

REQUIRED_COLLECTIONS: tuple[str, ...] = (
    USERS_COLLECTION,
    PODCASTS_COLLECTION,
    TRANSCRIPTS_COLLECTION,
    SPEAKERS_COLLECTION,
    SUMMARIES_COLLECTION,
    TOPICS_COLLECTION,
    CHAPTERS_COLLECTION,
    QUOTATIONS_COLLECTION,
    SENTIMENTS_COLLECTION,
    GENERATED_ASSETS_COLLECTION,
    QUIZZES_COLLECTION,
)

# Module-level reusable MongoDB client and database handles.
_mongo_client: MongoClient | None = None
_database: Database | None = None
_database_name: str = "podvision_ai"
_configured: bool = False
_indexes_initialized: bool = False
_last_error: str | None = None


def _is_placeholder_uri(uri: str) -> bool:
    """Detect unset or placeholder Atlas URIs from .env.example or templates."""
    lowered = uri.strip().lower()
    placeholders = (
        "<username>",
        "<password>",
        "<cluster>",
        "your_username",
        "your_password",
        "your_cluster",
        "your-cluster",
    )
    return not lowered or lowered == "replace_me" or any(p in lowered for p in placeholders)


def init_mongodb(app: Flask) -> bool:
    """Initialize the reusable PyMongo client, test connectivity, and ensure indexes.

    Does not crash app startup if MONGO_URI is unconfigured or temporarily unreachable
    so `/api/health` can truthfully report the database status.
    """
    global _mongo_client, _database, _database_name, _configured, _indexes_initialized, _last_error

    mongo_uri = (app.config.get("MONGO_URI") or "").strip()
    _database_name = (app.config.get("DATABASE_NAME") or "podvision_ai").strip()
    timeout_ms = int(app.config.get("MONGO_SERVER_SELECTION_TIMEOUT_MS", 5000))

    if _is_placeholder_uri(mongo_uri):
        _configured = False
        _indexes_initialized = False
        _mongo_client = None
        _database = None
        _last_error = "MONGO_URI is not configured in environment variables."
        logger.warning(
            "MongoDB Atlas URI is not configured. Set MONGO_URI and DATABASE_NAME in backend/.env."
        )
        return False

    _configured = True
    _indexes_initialized = False

    try:
        # Close any prior client before re-initializing (e.g., app factory called again).
        if _mongo_client is not None:
            _mongo_client.close()

        _mongo_client = MongoClient(
            mongo_uri,
            serverSelectionTimeoutMS=timeout_ms,
            connectTimeoutMS=timeout_ms,
        )
        _database = _mongo_client[_database_name]

        # Verify connectivity with a lightweight ping.
        _mongo_client.admin.command("ping")
        ensure_collections_and_indexes(_database)
        _indexes_initialized = True
        _last_error = None
        logger.info("Connected to MongoDB Atlas database '%s'.", _database_name)
        return True
    except (ServerSelectionTimeoutError, ConnectionFailure, ConfigurationError) as exc:
        # Store sanitized message for public health responses; log full error server-side.
        _last_error = "Unable to connect to MongoDB Atlas. Verify MONGO_URI and network access."
        logger.error("Failed to connect to MongoDB Atlas: %s", type(exc).__name__)
        return False
    except PyMongoError as exc:
        _last_error = "MongoDB initialization failed. Check server logs."
        logger.error("MongoDB initialization error: %s", type(exc).__name__)
        return False


def ensure_collections_and_indexes(db: Database) -> dict[str, Any]:
    """Create all required collections (if missing) and apply idempotent indexes."""
    existing_collections = set(db.list_collection_names())
    all_collections = list(REQUIRED_COLLECTIONS) + [REVOKED_TOKENS_COLLECTION]

    created: list[str] = []
    for name in all_collections:
        if name not in existing_collections:
            try:
                db.create_collection(name)
                created.append(name)
            except CollectionInvalid:
                # Collection already created concurrently.
                pass

    # 1. users: unique email index + created_at
    db[USERS_COLLECTION].create_index(
        [("email", ASCENDING)], unique=True, name="idx_users_email_unique"
    )
    db[USERS_COLLECTION].create_index(
        [("created_at", DESCENDING)], name="idx_users_created_at"
    )

    # 2. podcasts: user_id, newest-first compound index, created_at, status
    db[PODCASTS_COLLECTION].create_index(
        [("user_id", ASCENDING)], name="idx_podcasts_user_id"
    )
    db[PODCASTS_COLLECTION].create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_podcasts_user_created_at",
    )
    db[PODCASTS_COLLECTION].create_index(
        [("created_at", DESCENDING)], name="idx_podcasts_created_at"
    )
    db[PODCASTS_COLLECTION].create_index(
        [("status", ASCENDING)], name="idx_podcasts_status"
    )

    # 3-11. Podcast-related collections: podcast_id + created_at indexes
    podcast_related = (
        TRANSCRIPTS_COLLECTION,
        SPEAKERS_COLLECTION,
        SUMMARIES_COLLECTION,
        TOPICS_COLLECTION,
        CHAPTERS_COLLECTION,
        QUOTATIONS_COLLECTION,
        SENTIMENTS_COLLECTION,
        GENERATED_ASSETS_COLLECTION,
        QUIZZES_COLLECTION,
    )
    for col_name in podcast_related:
        db[col_name].create_index(
            [("podcast_id", ASCENDING)], name=f"idx_{col_name}_podcast_id"
        )
        db[col_name].create_index(
            [("created_at", DESCENDING)], name=f"idx_{col_name}_created_at"
        )

    # generated_assets are also commonly queried per user.
    db[GENERATED_ASSETS_COLLECTION].create_index(
        [("user_id", ASCENDING)], name="idx_generated_assets_user_id"
    )

    # Revoked JWT blocklist: unique jti + TTL auto-cleanup when token expires.
    db[REVOKED_TOKENS_COLLECTION].create_index(
        [("jti", ASCENDING)], unique=True, name="idx_revoked_tokens_jti_unique"
    )
    db[REVOKED_TOKENS_COLLECTION].create_index(
        [("expires_at", ASCENDING)],
        expireAfterSeconds=0,
        name="idx_revoked_tokens_expires_ttl",
    )

    return {"created_collections": created, "total_collections": len(all_collections)}


def test_connection() -> dict[str, Any]:
    """Ping MongoDB and return a structured health status without exposing secrets."""
    global _last_error, _indexes_initialized

    if not _configured or _mongo_client is None or _database is None:
        return {
            "connected": False,
            "status": "not_configured" if not _configured else "disconnected",
            "database_name": _database_name,
            "message": _last_error or "MongoDB client is not initialized.",
        }

    try:
        _mongo_client.admin.command("ping")
        # Retry index initialization if startup hit a transient outage.
        if not _indexes_initialized:
            ensure_collections_and_indexes(_database)
            _indexes_initialized = True
        _last_error = None
        return {
            "connected": True,
            "status": "connected",
            "database_name": _database_name,
            "message": "MongoDB Atlas connection is healthy.",
        }
    except PyMongoError as exc:
        _last_error = "Unable to reach MongoDB Atlas."
        logger.error("MongoDB health ping failed: %s", type(exc).__name__)
        return {
            "connected": False,
            "status": "disconnected",
            "database_name": _database_name,
            "message": _last_error,
        }


def get_client() -> MongoClient:
    """Return the reusable PyMongo client or raise ConnectionFailure."""
    if _mongo_client is None:
        raise ConnectionFailure(
            _last_error or "MongoDB is not configured. Set MONGO_URI in backend/.env."
        )
    return _mongo_client


def get_db() -> Database:
    """Return the active PyMongo Database instance or raise ConnectionFailure."""
    if _database is None:
        raise ConnectionFailure(
            _last_error or "MongoDB is not configured. Set MONGO_URI in backend/.env."
        )
    return _database


def get_collection(name: str) -> Collection:
    """Convenience helper returning a collection handle from the active database."""
    return get_db()[name]


def close_mongodb() -> None:
    """Cleanly close the shared MongoDB client and reset module state."""
    global _mongo_client, _database, _configured, _indexes_initialized, _last_error
    if _mongo_client is not None:
        _mongo_client.close()
    _mongo_client = None
    _database = None
    _configured = False
    _indexes_initialized = False
    _last_error = None
