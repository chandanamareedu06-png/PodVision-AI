# PodVision AI — Audio to Visual Podcast Creator

PodVision AI is a full-stack web application that converts uploaded podcast audio (`.mp3`, `.wav`, `.m4a`) into transcripts, summaries, topics, chapters, quotes, sentiment predictions, social-media captions, visual highlight cards, podcast posters, PowerPoint presentations (`.pptx`), PDF reports, and interactive quizzes.

> **No mock AI data:** When backend AI providers or cloud storage credentials are not configured, the application displays clear error/configuration messages instead of fabricating output. Sentiment labels are always marked as model predictions.

---

## Technology Stack

- **Frontend (Vercel):** React 18, Vite 6, JavaScript, CSS3, React Router 6, Lucide React, Chart.js (`react-chartjs-2`)
- **Backend (Render):** Python, Flask 3, Flask-CORS, PyMongo, JWT auth (with MongoDB revocation TTL index), Gunicorn
- **Database:** MongoDB Atlas (**only** database)
- **Storage:** Cloud object storage (S3/R2/B2/MinIO, Cloudinary, or GCS — no large binaries stored in MongoDB)
- **AI & Generation:** Whisper-compatible STT, optional Pyannote speaker diarization, configurable LLM provider, Librosa/FFmpeg, Pillow, `python-pptx`, ReportLab

---

## Team Structure

All 4 member branches are merged into `main`:

| Member | Branch | Ownership | Status |
| --- | --- | --- | --- |
| **Member 1** | `feature/frontend-core` | React + Vite setup, design tokens, reusable UI components, layouts, auth context, Landing, Register, Login, Dashboard | Merged |
| **Member 2** | `feature/backend-core` | Flask factory, CORS, MongoDB Atlas + indexes, JWT auth & revocation, podcast CRUD APIs, `/api/health`, `docs/API_CONTRACT.md` | Merged |
| **Member 3** | `feature/ai-processing` | Audio validation, cloud storage, background jobs, Whisper STT, optional diarization, content/generation/download routes, `docs/MEMBER3_SETUP.md` | Merged |
| **Member 4** | `feature/frontend-workspace` | Upload, Processing, Transcript, Summary, Insights (Chart.js), Visual Studio, Social Media, Presentation, Quiz, Export Center, Settings, API services, QA checklist & deployment configs | Merged |

---

## Repository Structure

```text
PodVision-AI/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   │   └── workspace/
│   │   ├── services/
│   │   └── styles/
│   ├── .env.example
│   ├── package.json
│   ├── vercel.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── ai_models/
│   │   ├── config/
│   │   ├── database/
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   └── utils/
│   ├── tests/
│   ├── .env.example
│   ├── .env.member3.example
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── requirements-member3.txt
│   └── run.py
├── docs/
│   ├── API_CONTRACT.md
│   ├── DEPLOYMENT.md
│   ├── FRONTEND_QA_CHECKLIST.md
│   └── MEMBER3_SETUP.md
├── render.yaml
├── spec.md
└── README.md
```

---

## Local Development

### 1. Backend (`http://localhost:5000`)

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Windows PowerShell: Copy-Item .env.example .env
# Add MONGO_URI, SECRET_KEY, JWT_SECRET_KEY (and AI/storage keys from .env.member3.example)
python run.py
```

Verify backend health at `http://localhost:5000/api/health`. Run backend tests with `pytest tests/`.

### 2. Frontend (`http://localhost:5173`)

```bash
cd frontend
cp .env.example .env   # Windows PowerShell: Copy-Item .env.example .env
npm install
npm run dev
```

Frontend reads `VITE_API_BASE_URL` (defaults to `http://localhost:5000`). Never place backend secrets in `VITE_*` variables.

### 3. Production Frontend Build

```bash
cd frontend
npm run build
```

---

## Deployment

Deployment configurations are included in the repository:
- **Vercel (Frontend):** [frontend/vercel.json](frontend/vercel.json) (SPA route rewrites for React Router deep links; root directory `frontend`, build command `npm run build`, output directory `dist`, env `VITE_API_BASE_URL`).
- **Render (Backend):** [render.yaml](render.yaml) (Blueprint config with `rootDir: backend`, `gunicorn run:app`, health check `/api/health`, and placeholders for Atlas/storage/AI environment variables).

See full step-by-step instructions in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Documentation

- [spec.md](spec.md) — Complete project specification and acceptance criteria
- [docs/API_CONTRACT.md](docs/API_CONTRACT.md) — Core backend REST API contract and error codes
- [docs/MEMBER3_SETUP.md](docs/MEMBER3_SETUP.md) — Audio processing, AI provider, and cloud storage setup
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Vercel, Render, MongoDB Atlas, and cloud storage deployment guide
- [docs/FRONTEND_QA_CHECKLIST.md](docs/FRONTEND_QA_CHECKLIST.md) — Member 4 integration matrix and QA checklist
- [frontend/README.md](frontend/README.md) — Frontend core architecture notes
