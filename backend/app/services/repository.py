"""MongoDB Atlas repository helpers for Member 3 collections.

Collections used (matching spec Section 7):
- ``podcasts``
- ``transcripts``
- ``speakers``
- ``summaries``
- ``topics``
- ``chapters``
- ``quotations``
- ``sentiments``
- ``generated_assets``
- ``quizzes``

All IDs are stored as ``ObjectId`` and all timestamps as UTC datetimes.
Large binary audio/image files are NEVER stored inside MongoDB documents.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from app.ai_models.base import SENTIMENT_DISCLAIMER


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


_initialized_db_keys: set[tuple[Any, ...]] = set()


def _db_cache_key(db: Any) -> tuple[Any, ...] | None:
    """Build a collision-free cache key for real PyMongo Database handles."""
    client = getattr(db, "client", None)
    name = getattr(db, "name", None)
    if client is not None and name is not None:
        return (id(client), str(name), getattr(client, "address", None))
    return None


def ensure_member3_indexes(db: Any, *, force: bool = False) -> None:
    """Idempotently create Member 3 indexes once per DB handle without conflicting with Member 2."""
    cache_key = _db_cache_key(db)
    if not force and cache_key is not None and cache_key in _initialized_db_keys:
        return

    specs = (
        ("podcasts", [("user_id", 1), ("created_at", -1)], {"name": "idx_podcasts_user_created_at"}),
        ("podcasts", [("status", 1)], {"name": "idx_podcasts_status"}),
        ("transcripts", [("podcast_id", 1)], {"name": "idx_transcripts_podcast_id"}),
        ("speakers", [("podcast_id", 1)], {"name": "idx_speakers_podcast_id"}),
        ("summaries", [("podcast_id", 1)], {"name": "idx_summaries_podcast_id"}),
        ("topics", [("podcast_id", 1)], {"name": "idx_topics_podcast_id"}),
        ("chapters", [("podcast_id", 1)], {"name": "idx_chapters_podcast_id"}),
        ("quotations", [("podcast_id", 1)], {"name": "idx_quotations_podcast_id"}),
        ("sentiments", [("podcast_id", 1)], {"name": "idx_sentiments_podcast_id"}),
        ("generated_assets", [("podcast_id", 1), ("created_at", -1)], {"name": "idx_generated_assets_podcast_created_at"}),
        ("generated_assets", [("user_id", 1), ("created_at", -1)], {"name": "idx_generated_assets_user_created_at"}),
        ("quizzes", [("podcast_id", 1), ("created_at", -1)], {"name": "idx_quizzes_podcast_created_at"}),
    )
    for col_name, keys, kwargs in specs:
        try:
            getattr(db, col_name).create_index(keys, **kwargs)
        except Exception:
            # Never fail request handling if an index already exists or permissions are restricted.
            pass
    if cache_key is not None:
        _initialized_db_keys.add(cache_key)


def _assert_no_binary_payload(value: Any, path: str = "document") -> None:
    """Ensure large binary audio/image bytes are never stored inside MongoDB documents."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        raise ValueError(
            f"Refusing to store binary data at '{path}' in MongoDB. "
            "Upload binary files to cloud object storage and save only their URL/key."
        )
    if isinstance(value, dict):
        for k, v in value.items():
            _assert_no_binary_payload(v, f"{path}.{k}")
    elif isinstance(value, (list, tuple)):
        for idx, item in enumerate(value):
            _assert_no_binary_payload(item, f"{path}[{idx}]")


class PodcastContentRepository:
    """Data-access layer wrapping PyMongo collections for audio & AI content."""

    def __init__(self, db: Any) -> None:
        self.db = db

    # ── Podcasts & job status ─────────────────────────────────────────────

    def create_podcast(
        self,
        *,
        user_id: ObjectId,
        title: str,
        original_filename: str,
        audio_storage: dict[str, Any],
        audio_metadata: dict[str, Any],
        podcast_id: ObjectId | None = None,
        stored_filename: str | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        object_key = str(audio_storage.get("object_key") or "").strip()
        resolved_stored_name = (
            (stored_filename or "").strip()
            or (object_key.rsplit("/", 1)[-1].split("?", 1)[0] if object_key else "")
            or original_filename
        )
        file_extension = str(
            audio_metadata.get("extension")
            or (original_filename.rsplit(".", 1)[-1] if "." in original_filename else "")
        ).lower().lstrip(".")
        mime_type = str(
            audio_storage.get("content_type")
            or audio_metadata.get("mime_type")
            or "application/octet-stream"
        )
        raw_size = audio_storage.get("size_bytes")
        if raw_size is None:
            raw_size = audio_metadata.get("size_bytes", 0)
        file_size_bytes = int(raw_size or 0)

        doc: dict[str, Any] = {
            "_id": podcast_id or ObjectId(),
            "user_id": user_id,
            "title": title.strip() or original_filename,
            "original_filename": original_filename,
            "stored_filename": resolved_stored_name,
            "audio_filename": resolved_stored_name,  # compatible with Member 2 serialize_podcast
            "file_extension": file_extension,
            "mime_type": mime_type,
            "file_size_bytes": file_size_bytes,
            "storage_provider": str(audio_storage.get("provider") or ""),
            "storage_bucket": str(audio_storage.get("bucket") or ""),
            "storage_object_key": object_key,
            "audio_url": str(audio_storage.get("url") or ""),
            "audio_storage": audio_storage,
            "audio_metadata": audio_metadata,
            "duration_seconds": audio_metadata.get("duration_seconds"),
            "status": "uploaded",
            "transcription_status": "pending",
            "stage": "uploaded",
            "progress": 0,
            "job_id": None,
            "diarization_status": "not_run",
            "diarization_reason": None,
            "error_message": None,
            "error_code": None,
            "ai_warnings": [],
            "uploaded_at": now,
            "started_at": None,
            "completed_at": None,
            "created_at": now,
            "updated_at": now,
        }
        _assert_no_binary_payload(doc, "podcast")
        self.db.podcasts.insert_one(doc)
        return doc

    def get_podcast(
        self, podcast_id: ObjectId, user_id: ObjectId | None = None
    ) -> dict[str, Any] | None:
        query: dict[str, Any] = {"_id": podcast_id}
        if user_id is not None:
            query["user_id"] = user_id
        return self.db.podcasts.find_one(query)

    def list_podcasts_for_user(
        self, user_id: ObjectId, *, limit: int = 50, skip: int = 0
    ) -> list[dict[str, Any]]:
        cursor = (
            self.db.podcasts.find({"user_id": user_id})
            .sort("created_at", -1)
            .skip(max(0, skip))
            .limit(max(1, min(limit, 100)))
        )
        return list(cursor)

    def update_podcast_status(
        self,
        podcast_id: ObjectId,
        *,
        status: str,
        transcription_status: str | None = None,
        stage: str | None = None,
        progress: int | None = None,
        job_id: str | None = None,
        error_message: str | None = None,
        error_code: str | None = None,
        extra_fields: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now()
        updates: dict[str, Any] = {"status": status, "updated_at": now}
        if transcription_status is not None:
            updates["transcription_status"] = transcription_status
        if stage is not None:
            updates["stage"] = stage
        if progress is not None:
            updates["progress"] = max(0, min(100, int(progress)))
        if job_id is not None:
            updates["job_id"] = job_id
        if status == "processing":
            existing = self.db.podcasts.find_one({"_id": podcast_id}, {"started_at": 1})
            if not existing or not existing.get("started_at"):
                updates["started_at"] = now
        if status in {"completed", "failed"}:
            updates["completed_at"] = now
        if status != "failed":
            updates["error_message"] = None
            updates["error_code"] = None
        if error_message is not None:
            updates["error_message"] = error_message
        if error_code is not None:
            updates["error_code"] = error_code
        if extra_fields:
            updates.update(extra_fields)

        self.db.podcasts.update_one({"_id": podcast_id}, {"$set": updates})

    # ── Transcript & speakers ─────────────────────────────────────────────

    def save_transcript(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        full_text: str,
        segments: list[dict[str, Any]],
        language: str | None,
        duration_seconds: float | None,
        provider: str,
        model: str,
        diarization_status: str = "unavailable",
        diarization_reason: str | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "podcast_id": podcast_id,
            "user_id": user_id,
            "full_text": full_text,
            "segments": segments,
            "word_count": len(full_text.split()) if full_text else 0,
            "language": language,
            "duration_seconds": duration_seconds,
            "provider": provider,
            "model": model,
            "diarization_status": diarization_status,
            "diarization_reason": diarization_reason,
            "updated_at": now,
        }
        self.db.transcripts.update_one(
            {"podcast_id": podcast_id},
            {"$set": doc, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        return self.db.transcripts.find_one({"podcast_id": podcast_id}) or doc

    def get_transcript(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        return self.db.transcripts.find_one({"podcast_id": podcast_id})

    def save_speakers(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        speakers: list[str],
        turns: list[dict[str, Any]],
        status: str,
        provider: str,
        model: str,
        reason: str | None = None,
    ) -> None:
        now = utc_now()
        self.db.speakers.delete_many({"podcast_id": podcast_id})
        if not speakers and status != "completed":
            self.db.speakers.insert_one(
                {
                    "podcast_id": podcast_id,
                    "user_id": user_id,
                    "label": None,
                    "status": status,
                    "reason": reason,
                    "provider": provider,
                    "model": model,
                    "turns": [],
                    "created_at": now,
                    "updated_at": now,
                }
            )
            return

        for label in speakers:
            speaker_turns = [t for t in turns if t.get("speaker") == label]
            total_seconds = round(
                sum(max(0.0, float(t["end"]) - float(t["start"])) for t in speaker_turns), 2
            )
            self.db.speakers.insert_one(
                {
                    "podcast_id": podcast_id,
                    "user_id": user_id,
                    "label": label,
                    "status": status,
                    "turn_count": len(speaker_turns),
                    "speaking_time_seconds": total_seconds,
                    "turns": speaker_turns,
                    "provider": provider,
                    "model": model,
                    "created_at": now,
                    "updated_at": now,
                }
            )

    def get_speakers(self, podcast_id: ObjectId) -> list[dict[str, Any]]:
        return list(self.db.speakers.find({"podcast_id": podcast_id}))

    # ── Summaries, topics, chapters, quotes, sentiment ────────────────────

    def save_summary(
        self, *, podcast_id: ObjectId, user_id: ObjectId, payload: dict[str, Any]
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "podcast_id": podcast_id,
            "user_id": user_id,
            "short": payload.get("short", ""),
            "medium": payload.get("medium", ""),
            "detailed": payload.get("detailed", ""),
            "key_takeaways": payload.get("key_takeaways", []),
            "provider": payload.get("provider", ""),
            "model": payload.get("model", ""),
            "updated_at": now,
        }
        self.db.summaries.update_one(
            {"podcast_id": podcast_id},
            {"$set": doc, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        return doc

    def get_summary(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        return self.db.summaries.find_one({"podcast_id": podcast_id})

    def save_topics(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        topics: list[dict[str, Any]],
        provider: str,
        model: str,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "podcast_id": podcast_id,
            "user_id": user_id,
            "topics": topics,
            "provider": provider,
            "model": model,
            "updated_at": now,
        }
        self.db.topics.update_one(
            {"podcast_id": podcast_id},
            {"$set": doc, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        return doc

    def get_topics(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        return self.db.topics.find_one({"podcast_id": podcast_id})

    def save_chapters(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        chapters: list[dict[str, Any]],
        provider: str,
        model: str,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "podcast_id": podcast_id,
            "user_id": user_id,
            "chapters": chapters,
            "provider": provider,
            "model": model,
            "updated_at": now,
        }
        self.db.chapters.update_one(
            {"podcast_id": podcast_id},
            {"$set": doc, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        return doc

    def get_chapters(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        return self.db.chapters.find_one({"podcast_id": podcast_id})

    def save_quotations(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        quotes: list[dict[str, Any]],
        provider: str,
        model: str,
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "podcast_id": podcast_id,
            "user_id": user_id,
            "quotes": quotes,
            "provider": provider,
            "model": model,
            "updated_at": now,
        }
        self.db.quotations.update_one(
            {"podcast_id": podcast_id},
            {"$set": doc, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        return doc

    def get_quotations(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        return self.db.quotations.find_one({"podcast_id": podcast_id})

    def save_sentiment(
        self, *, podcast_id: ObjectId, user_id: ObjectId, payload: dict[str, Any]
    ) -> dict[str, Any]:
        now = utc_now()
        doc = {
            "podcast_id": podcast_id,
            "user_id": user_id,
            "overall_label": payload.get("overall_label", "neutral"),
            "overall_score": payload.get("overall_score", 0.0),
            "distribution": payload.get("distribution", {}),
            "dominant_emotions": payload.get("dominant_emotions", []),
            "segments": payload.get("segments", []),
            "is_model_prediction": True,
            "disclaimer": payload.get("disclaimer") or SENTIMENT_DISCLAIMER,
            "provider": payload.get("provider", ""),
            "model": payload.get("model", ""),
            "updated_at": now,
        }
        self.db.sentiments.update_one(
            {"podcast_id": podcast_id},
            {"$set": doc, "$setOnInsert": {"created_at": now}},
            upsert=True,
        )
        return doc

    def get_sentiment(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        return self.db.sentiments.find_one({"podcast_id": podcast_id})

    # ── Generated assets & quizzes ────────────────────────────────────────

    def save_generated_asset(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        asset_type: str,
        filename: str,
        storage_info: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        doc: dict[str, Any] = {
            "_id": ObjectId(),
            "podcast_id": podcast_id,
            "user_id": user_id,
            "asset_type": asset_type,
            "filename": filename,
            "content_type": storage_info.get("content_type", "application/octet-stream"),
            "size_bytes": storage_info.get("size_bytes", 0),
            "url": storage_info.get("url", ""),
            "storage": storage_info,
            "metadata": metadata or {},
            "created_at": now,
            "updated_at": now,
        }
        self.db.generated_assets.insert_one(doc)
        return doc

    def get_generated_asset(
        self, asset_id: ObjectId, user_id: ObjectId | None = None
    ) -> dict[str, Any] | None:
        query: dict[str, Any] = {"_id": asset_id}
        if user_id is not None:
            query["user_id"] = user_id
        return self.db.generated_assets.find_one(query)

    def list_generated_assets(self, podcast_id: ObjectId) -> list[dict[str, Any]]:
        return list(
            self.db.generated_assets.find({"podcast_id": podcast_id}).sort("created_at", -1)
        )

    def save_quiz(
        self,
        *,
        podcast_id: ObjectId,
        user_id: ObjectId,
        questions: list[dict[str, Any]],
        difficulty: str,
        provider: str,
        model: str,
        asset_id: ObjectId | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        doc: dict[str, Any] = {
            "_id": ObjectId(),
            "podcast_id": podcast_id,
            "user_id": user_id,
            "difficulty": difficulty,
            "question_count": len(questions),
            "questions": questions,
            "asset_id": asset_id,
            "provider": provider,
            "model": model,
            "created_at": now,
            "updated_at": now,
        }
        self.db.quizzes.insert_one(doc)
        return doc

    def get_latest_quiz(self, podcast_id: ObjectId) -> dict[str, Any] | None:
        docs = list(
            self.db.quizzes.find({"podcast_id": podcast_id})
            .sort("created_at", -1)
            .limit(1)
        )
        return docs[0] if docs else None
