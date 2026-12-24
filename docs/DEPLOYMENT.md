# PodVision AI — Deployment Guide

**Maintained by:** Member 4 (Frontend Workspace, Integration & Deployment Coordination)  
**Target Stack:** React + Vite (**Vercel**) · Flask + Gunicorn (**Render**) · **MongoDB Atlas** · Cloud Object Storage

> Do not commit real `.env` files, API keys, MongoDB URIs, storage secrets, audio uploads, generated outputs, `node_modules`, or Python virtual environments.

---

## 1. Pre-Deployment Integration Checklist (Backend + Frontend)

All code integrations are merged into `main` (`79a5f92`):

- [x] Merge Member 1 (`feature/frontend-core`), Member 2 (`feature/backend-core`), Member 3 (`feature/ai-processing`), and Member 4 (`feature/frontend-workspace`) into `main` while preserving `spec.md`.
- [x] Register Member 3 blueprints in `backend/app/__init__.py` (`register_member3_blueprints(app)`).
- [x] Expose `"Content-Disposition"` in CORS `expose_headers` in `backend/app/__init__.py` for authenticated browser downloads.
- [x] Merge core Member 3 runtime packages (`requests`, `boto3`, `Pillow`, `python-pptx`, `reportlab`) into `backend/requirements.txt`.
- [ ] Copy required AI and storage keys from `backend/.env.member3.example` into your Render environment variables (never commit real `.env` files).
- [ ] Run backend `pytest tests/` and verify MongoDB Atlas + cloud storage + AI provider credentials before final demo.

---

## 2. Database Setup — MongoDB Atlas

1. Create a MongoDB Atlas cluster and database named `podvision_ai`.
2. Create a database user with **read/write** access only to `podvision_ai`.
3. Configure **Network Access** in Atlas to allow Render's outbound IPs (or temporary `0.0.0.0/0` only if required by your Render tier, with strong credentials).
4. Copy the connection string into Render as `MONGO_URI` (**never** into GitHub or Vercel):
   ```env
   MONGO_URI=mongodb+srv://<username>:<password>@<cluster>/<database>
   DATABASE_NAME=podvision_ai
   ```
5. Collections and indexes (including `revoked_tokens` TTL index) are initialized automatically on backend startup by `backend/app/database/mongodb.py` and `ensure_member3_indexes()`.

---

## 3. Cloud Object Storage Setup (Required for Production)

Render's local disk is ephemeral. `STORAGE_PROVIDER=local` is **only** permitted when `FLASK_ENV=development` (or `testing`). In production, choose **one** provider and set its variables on Render:

### Option A: S3-compatible (Cloudflare R2, AWS S3, Backblaze B2, MinIO)
```env
STORAGE_PROVIDER=r2   # or s3 | b2 | minio
STORAGE_BUCKET=<your-bucket>
STORAGE_REGION=auto
STORAGE_ENDPOINT_URL=<endpoint-url-if-not-aws>
STORAGE_ACCESS_KEY=<access-key>
STORAGE_SECRET_KEY=<secret-key>
STORAGE_PUBLIC_BASE_URL=<optional-public-cdn-url>
STORAGE_PRESIGN_TTL_SECONDS=3600
```

### Option B: Cloudinary
```env
STORAGE_PROVIDER=cloudinary
CLOUDINARY_CLOUD_NAME=<cloud-name>
CLOUDINARY_API_KEY=<api-key>
CLOUDINARY_API_SECRET=<api-secret>
```

### Option C: Google Cloud Storage
```env
STORAGE_PROVIDER=gcs
STORAGE_BUCKET=<your-bucket>
GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
```

Record the exact provider and SDK chosen by the team here before final submission:
- **Selected provider:** _TBD by team_
- **Bucket / region:** _TBD by team_

---

## 4. Backend Deployment — Render

1. Create a new **Web Service** on Render connected to the `PodVision-AI` GitHub repository (or import [render.yaml](../render.yaml) as a **Render Blueprint** for automatic service configuration).
2. Set **Root Directory** to `backend`.
3. Set **Build Command**:
   ```bash
   pip install -r requirements.txt
   ```
4. Set **Start Command** (binds to Render's `$PORT` and `0.0.0.0`):
   ```bash
   gunicorn run:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120
   ```
5. Set **Health Check Path** to `/api/health`.
6. Configure **Environment Variables** on Render (never commit real values):

   | Variable | Notes |
   | --- | --- |
   | `FLASK_ENV` | `production` |
   | `SECRET_KEY` | Strong random secret |
   | `JWT_SECRET_KEY` | Strong random secret (used to sign/verify Bearer tokens) |
   | `JWT_ACCESS_TOKEN_EXPIRES_HOURS` | `24` (default) |
   | `MONGO_URI` | MongoDB Atlas SRV URI |
   | `DATABASE_NAME` | `podvision_ai` |
   | `FRONTEND_ORIGIN` | Deployed Vercel URL (comma-separated if multiple, e.g. `https://podvision-ai.vercel.app`) |
   | `CORS_ORIGIN_REGEX` | Optional regex for Vercel preview URLs (`^https://[a-zA-Z0-9-]+\.vercel\.app$`) |
   | `API_VERSION` | `1.0.0` |
   | `MAX_AUDIO_SIZE_MB` | `100` (adjust to match Render/proxy limits) |
   | `WORKER_MAX_THREADS` | `2` (see note below on background workers) |
   | `STORAGE_PROVIDER` + provider keys | Required for audio upload & asset downloads |
   | `STT_PROVIDER`, `STT_API_KEY`, `STT_MODEL` | Whisper-compatible speech-to-text (`openai`, `groq`, `openai_compatible`) |
   | `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` | Summaries, topics, chapters, quotes, sentiment, captions, slides, quiz |
   | `DIARIZATION_PROVIDER`, `HF_TOKEN` | Optional Pyannote speaker diarization (leave empty to disable cleanly) |

   > **Background job reliability:** Member 3's default executor runs inside a bounded `ThreadPoolExecutor`. If long episodes time out or free-tier instances sleep mid-job, connect Celery/RQ via `app.config["JOB_EXECUTOR_SUBMIT"]` as documented in `docs/MEMBER3_SETUP.md`.

7. After deploy, verify `https://<your-render-service>.onrender.com/api/health` returns HTTP `200` with `"database_connected": true`.

---

## 5. Frontend Deployment — Vercel

1. Import the `PodVision-AI` GitHub repository into Vercel.
2. Configure project settings:
   - **Framework Preset:** Vite
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add **Environment Variable** in Vercel:
   ```env
   VITE_API_BASE_URL=https://<your-render-service>.onrender.com
   ```
   > Never store `MONGO_URI`, `JWT_SECRET_KEY`, storage keys, or private AI API keys in `VITE_*` variables.
4. SPA routing (`BrowserRouter`) is pre-configured via [frontend/vercel.json](../frontend/vercel.json) so direct refreshes on deep routes (e.g., `/dashboard`, `/upload`, `/podcasts/<id>/transcript`) rewrite to `/index.html` instead of returning 404.
5. **Redeploy** Vercel after any change to `VITE_API_BASE_URL`.
6. Update `FRONTEND_ORIGIN` on Render with the exact production Vercel origin (no trailing slash) and redeploy Render if changed.

---

## 6. Post-Deployment Verification Smoke Test

1. Open the deployed Vercel URL in desktop and mobile viewports.
2. Verify `GET https://<render-url>/api/health` returns `200` (`server: "ok"`, `database_connected: true`).
3. Register a new account and log in — verify JWT is stored and `/dashboard` loads real user data.
4. Open **Settings** (`/settings`):
   - Confirm **Backend Connectivity** shows `Reachable` and `MongoDB Atlas: connected`.
   - Confirm **AI & Storage Provider Status** (`/api/audio/providers`) accurately reflects configured providers (no secrets exposed).
5. Upload a short supported audio file (`.mp3`, `.wav`, or `.m4a`) via `/upload`.
6. Confirm `/podcasts/<id>/processing` polls live states (`queued` → `processing` → `completed`, or `failed` with a clear message if credentials/models are missing).
7. Verify real outputs on **Transcript**, **Summary**, **Insights** (with sentiment prediction disclaimer), **Visual Studio**, **Social Media**, **Presentation**, **Quiz**, and **Export Center** (including PDF report and authenticated download via `/api/download/<asset_id>`).
8. Check browser DevTools **Network** tab for zero CORS errors and proper `Content-Disposition` headers on downloads.
