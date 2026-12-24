# PodVision AI — Member 4 Frontend Integration & QA Checklist

**Owner:** Member 4 (Frontend Workspace, Integration & QA)  
**Branch:** `feature/frontend-workspace`

Use this checklist to verify frontend-backend integration against `spec.md` Section 6 (API Contract) and Section 13 (Acceptance Criteria).

---

## 1. Automated Build Check

- [x] `npm --prefix frontend run build` succeeds with zero errors (`vite build`).
- [ ] Zero runtime console errors across all routes in `npm --prefix frontend run dev`.
- [ ] `.env`, `node_modules`, and generated binaries are excluded from Git.

---

## 2. Cross-Team Integration Findings (Resolved in `main` `79a5f92`)

1. [x] **All 4 branches merged to `main`:** `feature/frontend-core` (PR #1), `feature/backend-core` (PR #3), `feature/frontend-workspace` (PR #4), and `feature/ai-processing` (PR #2) are all merged.
2. [x] **Member 3 blueprints registered:** `backend/app/__init__.py` now calls `register_member3_blueprints(app)`.
3. [x] **CORS `expose_headers` fixed:** `backend/app/__init__.py` now includes `"Content-Disposition"` so `downloadService.js` reads real filenames.
4. [x] **Core dependencies merged:** `backend/requirements.txt` includes `requests`, `boto3`, `Pillow`, `python-pptx`, and `reportlab` (install optional packages from `backend/requirements-member3.txt` only if using GCS, Cloudinary, or local Whisper/Pyannote).
5. [x] **`spec.md` preserved:** Confirmed present on `origin/main` after PR #2 merge.
6. [ ] **Verify history endpoint live:** Confirm `GET /api/audio/history` (used by `podcastService.js`) and `GET /api/podcasts` return consistent records from the same `podcasts` collection.

---

## 3. Route & API Endpoint Matrix

| Screen | Route | Endpoint(s) | Status |
| --- | --- | --- | --- |
| Upload | `/upload` | `POST /api/audio/upload`, `POST /api/audio/process` | [ ] Tested live |
| Processing | `/podcasts/:podcastId/processing` | `GET /api/audio/status/:podcastId`, `POST /api/audio/process` | [ ] Tested live |
| Transcript | `/transcript`, `/podcasts/:podcastId/transcript` | `GET /api/transcript/:podcastId` (+ `?format=srt\|vtt\|txt`) | [ ] Tested live |
| Summary | `/summary` | `GET /api/summary/:podcastId` | [ ] Tested live |
| Insights | `/insights` | `GET /api/insights/:podcastId`, `GET /api/chapters/:podcastId`, `GET /api/quotes/:podcastId`, `GET /api/sentiment/:podcastId` | [ ] Tested live |
| Visual Studio | `/visual-studio` | `POST /api/generate/highlights`, `POST /api/generate/poster`, `GET /api/download/:assetId` | [ ] Tested live |
| Social Media | `/social-media` | `POST /api/generate/captions` | [ ] Tested live |
| Presentation | `/presentation` | `POST /api/generate/slides`, `GET /api/download/:assetId` | [ ] Tested live |
| Quiz | `/quiz` | `POST /api/generate/quiz` | [ ] Tested live |
| Export Center | `/exports` | `GET /api/insights/:podcastId`, `POST /api/generate/report`, `GET /api/download/:assetId` | [ ] Tested live |
| Settings | `/settings` | `GET /api/auth/me`, `GET /api/health`, `GET /api/audio/providers`, `POST /api/auth/logout` | [ ] Tested live |

---

## 4. Functional Acceptance Checks (`spec.md` Section 13)

### Auth & History
- [ ] Unauthenticated visit to `/upload`, `/transcript`, `/settings`, etc. redirects to `/login`.
- [ ] Registering and logging in stores Bearer JWT and navigates to `/dashboard`.
- [ ] Podcast history reflects only the authenticated user's episodes from MongoDB.
- [ ] Logging out revokes the token (`POST /api/auth/logout`) and clears local storage.

### Upload & Processing
- [ ] Non-audio files (e.g., `.txt`, `.png`, empty file) are rejected client-side before upload.
- [ ] Valid `.mp3`, `.wav`, or `.m4a` uploads with title/description (`POST /api/audio/upload` → `201`).
- [ ] When storage/STT credentials are missing, `503` returns a clear warning/setup banner (no fake results).
- [ ] Processing page auto-polls `GET /api/audio/status/:podcastId` every 4s while `queued`/`processing` and stops on `completed` or `failed`.
- [ ] Failed jobs display `error_message` / `error_code` and allow Retry Processing.
- [ ] `ai_warnings`, `diarization_reason`, and `available_content` chips render accurately.

### Transcript, Summary & Insights
- [ ] Transcript renders segments with timestamps, speaker labels (if available), search filter, copy button, and `.SRT` / `.VTT` / `.TXT` downloads.
- [ ] If `diarization_status === "unavailable"`, the UI clearly shows the backend's `diarization_reason`.
- [ ] Summary toggles cleanly between Short, Medium, and Detailed views plus `key_takeaways` and copy action.
- [ ] Insights renders Chart.js Doughnut (distribution) and Bar (segment scores) charts with the `is_model_prediction` disclaimer prominently shown.
- [ ] Topics, subtopics, speakers, chapters, and quotes (with copy button) render from real API data only.

### Generators & Downloads
- [ ] Visual Studio passes `theme`, `aspect`, `max_cards`, `host_label`, and `subtitle`; displays previews and authenticated downloads.
- [ ] Social Media supports platform checkboxes + tone selector and copies caption + hashtags cleanly.
- [ ] Presentation passes `slide_count`, renders slide outline preview, and downloads `.pptx`.
- [ ] Quiz passes `question_count` + `difficulty`, supports interactive answering, scoring, explanations, and reset.
- [ ] Export Center loads `generated_assets` from `GET /api/insights/:podcastId`, generates PDF reports via `POST /api/generate/report`, and downloads assets by ID.

### Responsive & Error Handling
- [ ] Every page checked at desktop (`1440px`), tablet (`768px`), and mobile (`390px`) with no horizontal overflow.
- [ ] Backend offline / CORS error shows a readable network alert rather than a blank screen.
- [ ] `404` / `CONTENT_NOT_FOUND` shows clean empty states before content is generated.
- [ ] `503` / `PROVIDER_NOT_CONFIGURED` / `STORAGE_NOT_CONFIGURED` shows warning setup banners (never fake AI data).
