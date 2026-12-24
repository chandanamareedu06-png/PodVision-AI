# PodVision AI — Member 3 Setup & Integration Guide

**Owner:** Member 3 — Audio Processing, AI Content Generation & Exports  
**Branch:** `feature/ai-processing`

## 1. Owned Files

- `backend/app/routes/audio.py`
- `backend/app/routes/content.py`
- `backend/app/routes/generation.py`
- `backend/app/routes/downloads.py`
- `backend/app/ai_models/` (`base.py`, `transcription.py`, `diarization.py`, `llm.py`, `factory.py`)
- `backend/app/services/` (`config.py`, `db_adapter.py`, `auth_adapter.py`, `responses.py`, `storage_service.py`, `repository.py`, `job_service.py`, `pipeline_service.py`, `generation_service.py`, `registry.py`)
- `backend/app/utils/audio.py`
- `backend/app/utils/file_generation.py`
- `backend/tests/` (Member 3 test suite)
- `backend/requirements-member3.txt`
- `backend/.env.member3.example`

No files owned by Members 1, 2, or 4 are modified.

## 2. Integrating Into Member 2's Flask App Factory

Inside `backend/app/__init__.py` (`create_app()`), register Member 3's blueprints with one call:

```python
from app.services.registry import register_member3_blueprints

def create_app():
    app = Flask(__name__)
    # ... Member 2 CORS, config, MongoDB, auth setup ...
    register_member3_blueprints(app)
    return app
```

### Database Adapter
`backend/app/services/db_adapter.py` resolves the PyMongo `Database` in this order:
1. `app.extensions["mongo_db"]`
2. `app.config["MONGO_DB"]`
3. `app.database.mongodb.get_db()` (Member 2's standard module)

### Auth Adapter
`backend/app/services/auth_adapter.py` protects every Member 3 route and resolves the current user ID in this order:
1. `app.config["AUTH_USER_RESOLVER"]` (optional test/custom hook)
2. `flask.g.user_id` or `flask.g.current_user` (if populated by Member 2 middleware)
3. `app.utils.auth.require_auth` / `jwt_required` / `token_required` (if Member 2 exports one)
4. Standard `Authorization: Bearer <jwt>` verified with `PyJWT` using `JWT_SECRET_KEY` (or `SECRET_KEY`)

All queries are scoped to the authenticated user's MongoDB `ObjectId`.

### Dependencies
Merge `backend/requirements-member3.txt` into Member 2's `backend/requirements.txt`.

## 3. Required Credentials & Environment Variables

See `backend/.env.member3.example` for the full list.

### Cloud Object Storage (Required in Production)
Render uses an **ephemeral local filesystem**. Uploaded audio and generated assets MUST go to cloud object storage:
- **Cloudflare R2 / AWS S3 / Backblaze B2 / MinIO** (`STORAGE_PROVIDER=r2` or `s3`): requires `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`, and optionally `STORAGE_ENDPOINT_URL` / `STORAGE_REGION`.
- **Google Cloud Storage** (`STORAGE_PROVIDER=gcs`): requires `STORAGE_BUCKET`, `google-cloud-storage`, and `GOOGLE_APPLICATION_CREDENTIALS`.
- **Cloudinary** (`STORAGE_PROVIDER=cloudinary`): requires `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`.
- **Local development only**: `STORAGE_PROVIDER=local` is only allowed when `FLASK_ENV=development` (or `testing`). In production it raises `STORAGE_NOT_CONFIGURED` (`503`).

### Speech-to-Text (Whisper-compatible)
- **OpenAI Whisper API**: `STT_PROVIDER=openai`, `STT_API_KEY=...`, `STT_MODEL=whisper-1`
- **Groq Whisper API**: `STT_PROVIDER=groq`, `STT_API_KEY=...`, `STT_MODEL=whisper-large-v3`
- **Custom OpenAI-compatible server**: `STT_PROVIDER=openai_compatible`, `STT_API_BASE_URL=...`, `STT_API_KEY=...`, `STT_MODEL=...`
- **Optional local models**: `faster_whisper` or `local_whisper` (install optional packages in `requirements-member3.txt`).

### Optional Speaker Diarization (Pyannote)
Set `DIARIZATION_PROVIDER=pyannote` and `HF_TOKEN=<huggingface_token>` with access to `pyannote/speaker-diarization-3.1`, and install `pyannote.audio`. When disabled or unavailable, transcription still completes cleanly and `diarization_status` is reported as `"unavailable"` with a clear reason — speaker labels are never fabricated.

### LLM Provider (Summaries, Topics, Chapters, Quotes, Sentiment, Captions, Slides Outline, Quiz)
- **OpenAI-compatible** (`openai`, `openai_compatible`, `groq`, `openrouter`): set `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` (and `LLM_API_BASE_URL` if custom).
- **Hugging Face Inference Router** (`huggingface`): set `LLM_PROVIDER=huggingface`, `LLM_API_KEY` (or `HF_TOKEN`), and `LLM_MODEL`.

**No Fake Output Guarantee:** If STT, LLM, or storage credentials are missing, endpoints return `503` with a clear `error_code` (`PROVIDER_NOT_CONFIGURED` or `STORAGE_NOT_CONFIGURED`) and actionable message. Sentiment outputs are always returned with `"is_model_prediction": true` and a disclaimer noting they are automated model estimates, not objective facts.

## 4. API Endpoints (Member 3)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/audio/upload` | Validate audio (extension, MIME, size, magic bytes), upload to cloud storage, create MongoDB record (`201`). |
| `POST` | `/api/audio/process` | Validate config upfront, queue non-blocking background job (`202` with `job_id`). |
| `GET` | `/api/audio/status/<podcast_id>` | Poll processing status (`uploaded`/`queued`/`processing`/`completed`/`failed`), stage, progress, errors, warnings, available content. |
| `GET` | `/api/audio/history` | Paginated podcast history for the authenticated user. |
| `GET` | `/api/audio/providers` | Non-secret status of configured STT, diarization, LLM, and storage providers. |
| `GET` | `/api/transcript/<podcast_id>` | Transcript JSON with timestamps & speaker info (supports `?format=srt\|vtt\|txt` download). |
| `GET` | `/api/summary/<podcast_id>` | Short, medium, detailed summaries + key takeaways. |
| `GET` | `/api/insights/<podcast_id>` | Combined topics, chapters, quotes, speakers, sentiment estimate, generated assets, and latest quiz. |
| `GET` | `/api/chapters/<podcast_id>` | Chapters with timestamps. |
| `GET` | `/api/quotes/<podcast_id>` | Notable quotes with speaker/timestamp/context. |
| `GET` | `/api/sentiment/<podcast_id>` | Sentiment estimate with `is_model_prediction: true` and disclaimer. |
| `POST` | `/api/generate/highlights` | Generate PNG highlight card(s) via Pillow, upload to cloud storage. |
| `POST` | `/api/generate/poster` | Generate PNG podcast cover poster via Pillow, upload to cloud storage. |
| `POST` | `/api/generate/captions` | Generate platform-specific social captions via LLM + downloadable JSON asset. |
| `POST` | `/api/generate/slides` | Generate 16:9 PowerPoint presentation (`.pptx`) via LLM outline + `python-pptx`. |
| `POST` | `/api/generate/quiz` | Generate comprehension quiz via LLM, save to `quizzes` + downloadable JSON asset. |
| `POST` | `/api/generate/report` | Generate downloadable PDF episode report via ReportLab. |
| `GET` | `/api/download/<asset_id>` | Stream generated asset (`?mode=url` returns signed URL JSON; `?redirect=true` redirects 302). |

## 5. Background Job Notes for Render

By default, `backend/app/services/job_service.py` runs jobs in a bounded `ThreadPoolExecutor` (`WORKER_MAX_THREADS=2`). Temporary downloaded audio files live inside `tempfile.TemporaryDirectory()` and are always deleted when the job finishes.

For long episodes or high traffic on Render free/starter tiers (where processes may sleep or restart mid-job), plug a dedicated worker queue (Celery or RQ) into `app.config["JOB_EXECUTOR_SUBMIT"]`:

```python
app.config["JOB_EXECUTOR_SUBMIT"] = lambda job_id, fn, kwargs: my_queue.enqueue(fn, **kwargs)
```

## 6. MongoDB Collections Used

`podcasts`, `transcripts`, `speakers`, `summaries`, `topics`, `chapters`, `quotations`, `sentiments`, `generated_assets`, `quizzes` (all using `ObjectId` IDs and UTC timestamps; no large binaries stored inside MongoDB).

## 7. Running Member 3 Tests

```bash
cd backend
pytest tests/
```
