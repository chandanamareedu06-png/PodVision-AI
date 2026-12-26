"""Tests for My Podcasts history metadata and persistent-storage reprocessing."""

from __future__ import annotations

import io
import tempfile
from typing import Any

import pytest
from bson import ObjectId
from flask import Flask

from app.services.registry import register_member3_blueprints
from app.services.repository import PodcastContentRepository
from app.services.storage_service import LocalDevStorageService
from tests.conftest import make_wav_bytes


@pytest.fixture
def client_and_state(fake_db: Any) -> Any:
    tmp_dir = tempfile.TemporaryDirectory()
    user_id = ObjectId()
    app = Flask(__name__)
    app.config.update(
        TESTING=True,
        FLASK_ENV="testing",
        STORAGE_PROVIDER="local",
        LOCAL_STORAGE_DIR=tmp_dir.name,
        AUTH_USER_RESOLVER=lambda: str(user_id),
        JOB_EXECUTOR_SUBMIT=lambda job_id, fn, kwargs: None,
    )
    app.extensions["mongo_db"] = fake_db
    register_member3_blueprints(app)
    yield app.test_client(), app, fake_db, user_id, tmp_dir.name
    tmp_dir.cleanup()


def test_history_includes_metadata_and_available_content(client_and_state: Any) -> None:
    client, _app, db, uid, _tmp = client_and_state

    wav_data = make_wav_bytes(0.25, 16000)
    upload_resp = client.post(
        "/api/audio/upload",
        data={"title": "Saved Episode", "file": (io.BytesIO(wav_data), "saved.wav")},
        content_type="multipart/form-data",
    )
    assert upload_resp.status_code == 201
    podcast_id = upload_resp.get_json()["data"]["podcast_id"]

    repo = PodcastContentRepository(db)
    repo.save_transcript(
        podcast_id=ObjectId(podcast_id),
        user_id=uid,
        full_text="Hello world from saved podcast.",
        segments=[{"start": 0.0, "end": 2.0, "text": "Hello world from saved podcast."}],
        language="en",
        duration_seconds=2.0,
        provider="whisper",
        model="whisper-large-v3",
    )
    repo.save_summary(
        podcast_id=ObjectId(podcast_id),
        user_id=uid,
        payload={
            "short": "Short summary.",
            "medium": "Medium summary.",
            "detailed": "Detailed summary.",
            "key_takeaways": ["Greeting"],
        },
    )

    hist = client.get("/api/audio/history")
    assert hist.status_code == 200
    items = hist.get_json()["data"]["items"]
    assert len(items) == 1
    item = items[0]
    assert item["original_filename"] == "saved.wav"
    assert item["storage_provider"] == "local"
    assert item["has_stored_audio"] is True
    assert item["file_size"] == len(wav_data)
    assert item["available_content"]["transcript"] is True
    assert item["available_content"]["summary"] is True
    assert item["available_content"]["topics"] is False


def test_reprocess_preserves_original_audio_and_checks_existence(
    client_and_state: Any, monkeypatch: Any
) -> None:
    client, _app, db, uid, tmp_dir = client_and_state

    # Ensure STT appears configured so reprocess queues cleanly.
    monkeypatch.setenv("STT_PROVIDER", "groq")
    monkeypatch.setenv("STT_API_KEY", "test-key")
    monkeypatch.setenv("STT_MODEL", "whisper-large-v3")

    queued_calls: list[dict[str, Any]] = []
    _app.config["JOB_EXECUTOR_SUBMIT"] = lambda job_id, fn, kwargs: queued_calls.append(
        {"job_id": job_id, "kwargs": kwargs}
    )

    wav_data = make_wav_bytes(0.25, 16000)
    upload_resp = client.post(
        "/api/audio/upload",
        data={"title": "Reprocess Me", "file": (io.BytesIO(wav_data), "orig.wav")},
        content_type="multipart/form-data",
    )
    assert upload_resp.status_code == 201
    podcast_id = upload_resp.get_json()["data"]["podcast_id"]

    repo = PodcastContentRepository(db)
    before = repo.get_podcast(ObjectId(podcast_id), uid)
    assert before is not None
    orig_storage = dict(before["audio_storage"])

    # Trigger reprocess without re-uploading any file.
    reproc = client.post(
        f"/api/audio/reprocess/{podcast_id}",
        json={"language": "te"},
    )
    assert reproc.status_code == 202
    body = reproc.get_json()
    assert body["data"]["status"] == "queued"
    assert body["data"]["reprocess_count"] == 1
    assert len(queued_calls) == 1
    assert queued_calls[0]["kwargs"]["language"] == "te"

    after = repo.get_podcast(ObjectId(podcast_id), uid)
    assert after is not None
    assert after["audio_storage"] == orig_storage

    # If the underlying object is deleted from storage, reprocess fails cleanly with 409.
    LocalDevStorageService(tmp_dir).delete_object(orig_storage["object_key"])
    repo.update_podcast_status(ObjectId(podcast_id), status="completed", stage="completed", progress=100)
    missing = client.post(f"/api/audio/reprocess/{podcast_id}", json={})
    assert missing.status_code == 409
    assert missing.get_json()["error_code"] == "AUDIO_FILE_MISSING"
