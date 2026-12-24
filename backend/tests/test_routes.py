"""Flask route integration tests for all Member 3 API endpoints.

Skipped automatically if Flask is not installed in the current Python environment.
"""

from __future__ import annotations

import io
import tempfile
from typing import Any

import pytest
from bson import ObjectId

flask = pytest.importorskip("flask")

from app.services.registry import register_member3_blueprints
from app.services.repository import PodcastContentRepository
from app.services.storage_service import LocalDevStorageService
from tests.conftest import make_wav_bytes


@pytest.fixture
def client_and_state(fake_db: Any) -> Any:
    tmp_dir = tempfile.TemporaryDirectory()
    user_id = ObjectId()
    app = flask.Flask(__name__)
    app.config.update(
        TESTING=True,
        FLASK_ENV="testing",
        STORAGE_PROVIDER="local",
        LOCAL_STORAGE_DIR=tmp_dir.name,
        AUTH_USER_RESOLVER=lambda: str(user_id),
        JOB_EXECUTOR_SUBMIT=lambda job_id, fn, kwargs: None,  # capture without spawning thread
    )
    app.extensions["mongo_db"] = fake_db
    register_member3_blueprints(app)
    yield app.test_client(), app, fake_db, user_id, tmp_dir.name
    tmp_dir.cleanup()


def test_upload_validation_and_history_flow(client_and_state: Any) -> None:
    client, _app, _db, _uid, _tmp = client_and_state

    # Missing file
    resp = client.post("/api/audio/upload")
    assert resp.status_code == 400
    assert resp.get_json()["error_code"] == "MISSING_FILE"

    # Valid upload
    wav_data = make_wav_bytes(0.25, 16000)
    resp = client.post(
        "/api/audio/upload",
        data={"title": "Demo Episode", "file": (io.BytesIO(wav_data), "demo.wav")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["success"] is True
    data = body["data"]
    podcast_id = data["podcast_id"]
    assert data["status"] == "uploaded"
    assert data["transcription_status"] == "pending"
    assert data["original_filename"] == "demo.wav"
    assert data["stored_filename"].endswith("_demo.wav")
    assert data["file_extension"] == "wav"
    assert data["mime_type"] == "audio/wav"
    assert data["file_size_bytes"] == len(wav_data)
    assert data["storage_object_key"]
    assert data["uploaded_at"]

    # Confirm actual audio bytes exist in storage (not inside MongoDB)
    storage = LocalDevStorageService(_tmp)
    assert storage.object_exists(data["storage_object_key"]) is True
    assert storage.download_bytes(data["storage_object_key"]) == wav_data

    # Confirm MongoDB metadata document contains no binary data
    stored_doc = _db.podcasts.find_one({"_id": ObjectId(podcast_id)})
    assert stored_doc is not None
    assert stored_doc["status"] == "uploaded"
    assert stored_doc["transcription_status"] == "pending"
    assert stored_doc["storage_object_key"] == data["storage_object_key"]
    assert stored_doc["file_size_bytes"] == len(wav_data)

    # History lists uploaded episode
    hist = client.get("/api/audio/history")
    assert hist.status_code == 200
    assert hist.get_json()["data"]["count"] == 1

    # Status reports uploaded
    status = client.get(f"/api/audio/status/{podcast_id}")
    assert status.status_code == 200
    assert status.get_json()["data"]["status"] == "uploaded"

    # Processing without STT configured returns clear 503 (never fake output)
    proc = client.post("/api/audio/process", json={"podcast_id": podcast_id})
    assert proc.status_code == 503
    assert proc.get_json()["error_code"] == "PROVIDER_NOT_CONFIGURED"


def test_content_endpoints_and_download(client_and_state: Any) -> None:
    client, _app, fake_db, user_id, tmp_dir = client_and_state
    storage = LocalDevStorageService(tmp_dir)
    repo = PodcastContentRepository(fake_db)
    pid = ObjectId()
    repo.create_podcast(
        podcast_id=pid,
        user_id=user_id,
        title="Ready Episode",
        original_filename="ep.wav",
        audio_storage={"object_key": "audio/x/ep.wav", "url": "local://audio/x/ep.wav"},
        audio_metadata={"extension": "wav"},
    )
    repo.save_transcript(
        podcast_id=pid,
        user_id=user_id,
        full_text="Hello listeners.",
        segments=[{"start": 0.0, "end": 2.0, "text": "Hello listeners.", "speaker": "SPEAKER_00"}],
        language="en",
        duration_seconds=2.0,
        provider="stub",
        model="stub-1",
    )
    repo.save_summary(
        podcast_id=pid,
        user_id=user_id,
        payload={"short": "S", "medium": "M", "detailed": "D", "key_takeaways": ["K"]},
    )
    repo.save_chapters(
        podcast_id=pid,
        user_id=user_id,
        chapters=[{"title": "Intro", "summary": "Start", "start": 0.0, "end": 2.0}],
        provider="stub",
        model="stub-1",
    )
    repo.save_quotations(
        podcast_id=pid,
        user_id=user_id,
        quotes=[{"text": "Hello listeners.", "speaker": "SPEAKER_00", "timestamp": 0.0}],
        provider="stub",
        model="stub-1",
    )
    repo.save_sentiment(
        podcast_id=pid,
        user_id=user_id,
        payload={
            "overall_label": "positive",
            "overall_score": 0.8,
            "distribution": {"positive": 0.8, "neutral": 0.2, "negative": 0.0},
        },
    )

    assert client.get(f"/api/transcript/{pid}").status_code == 200
    assert client.get(f"/api/transcript/{pid}?format=srt").status_code == 200
    assert client.get(f"/api/summary/{pid}").status_code == 200
    assert client.get(f"/api/chapters/{pid}").status_code == 200
    assert client.get(f"/api/quotes/{pid}").status_code == 200
    sent_resp = client.get(f"/api/sentiment/{pid}")
    assert sent_resp.status_code == 200
    assert sent_resp.get_json()["data"]["is_model_prediction"] is True
    assert client.get(f"/api/insights/{pid}").status_code == 200

    # Highlight card generation + download
    hl_resp = client.post("/api/generate/highlights", json={"podcast_id": str(pid)})
    assert hl_resp.status_code == 201
    asset_id = hl_resp.get_json()["data"]["assets"][0]["asset_id"]

    dl_resp = client.get(f"/api/download/{asset_id}")
    assert dl_resp.status_code == 200
    assert dl_resp.data.startswith(b"\x89PNG")
    assert dl_resp.headers["X-Content-Type-Options"] == "nosniff"

    # Cross-user isolation: another user gets 404
    _app.config["AUTH_USER_RESOLVER"] = lambda: str(ObjectId())
    assert client.get(f"/api/transcript/{pid}").status_code == 404
    assert client.get(f"/api/download/{asset_id}").status_code == 404
    assert storage is not None
