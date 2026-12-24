"""Adapter for accessing Member 2's MongoDB Atlas PyMongo database handle.

Resolution order:
1. ``current_app.extensions['mongo_db']``
2. ``current_app.config['MONGO_DB']``
3. ``app.database.mongodb.get_db()`` (Member 2's module)

This keeps Member 3 decoupled from Member 2's internal implementation and makes
testing with in-memory collections straightforward.
"""

from __future__ import annotations

from typing import Any

from flask import current_app


def get_mongo_db(app: Any | None = None) -> Any:
    """Return the active PyMongo ``Database`` instance for the current app."""
    target_app = app or current_app

    ext_db = target_app.extensions.get("mongo_db")
    if ext_db is not None:
        return ext_db

    cfg_db = target_app.config.get("MONGO_DB")
    if cfg_db is not None:
        return cfg_db

    try:
        from app.database.mongodb import get_db as member2_get_db  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "MongoDB database is not configured. Provide app.database.mongodb.get_db() "
            "(Member 2) or register the PyMongo Database on app.extensions['mongo_db']."
        ) from exc

    db = member2_get_db()
    if db is None:
        raise RuntimeError("app.database.mongodb.get_db() returned None.")
    return db
