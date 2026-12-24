# PodVision-AI

🎙️ PodVision AI — Audio-to-Visual Podcast Creator

Turn raw podcast audio into transcripts, summaries, insights, visual highlight cards, posters, social captions, presentation decks, quizzes, and PDF reports — all in one workspace.

📌 Overview

Podcast creators spend hours juggling multiple tools to convert long audio recordings into shareable digital content. PodVision AI streamlines this entire workflow into a single full-stack platform with JWT-secured workspaces, background audio processing, configurable AI providers, cloud asset storage, and one-click downloads.

Repository: chandanamareedu06-png/PodVision-AI

🏗️ System Architecture
🔄 Audio-to-Visual Processing Pipeline
🔐 Authentication & Workflow Sequence
✨ Key Features
🔐 Secure Authentication: Registration, login, profile (/me), HS256 JWT tokens, Werkzeug password hashing, and MongoDB TTL-based logout revocation (revoked_tokens).
📤 Audio Upload & Validation: Supports MP3, WAV, M4A, AAC, OGG, FLAC, and WEBM (up to 100 MB configurable) with magic-byte checks and cloud storage upload.
🗣️ Speech-to-Text Transcription: Configurable Whisper-compatible STT with timestamps and downloadable .txt, .srt, and .vtt transcripts.
👥 Optional Speaker Diarization: Integrates pyannote/speaker-diarization-3.1 when HF_TOKEN is configured; gracefully marks diarization unavailable if disabled (no fabricated speaker labels).
📝 Multi-Tier Summaries: Generates short, medium, and detailed episode summaries plus key takeaways.
🧠 Topics, Chapters & Quotations: Extracts structured topics, timestamped chapters, and notable quotes with speaker context.
📊 Sentiment Estimates: Automated tone analysis clearly flagged with is_model_prediction: true and disclaimer.
🎨 Visual Studio (Pillow): Creates downloadable PNG quote highlight cards and episode cover posters.
📱 Social Media Kit: Generates platform-specific captions and promotional copy via the configured LLM.
📽️ Presentation Slides (.pptx): Builds 16:9 PowerPoint slide decks via LLM outline + python-pptx.
❓ Interactive Quiz: Generates comprehension MCQs stored in MongoDB and downloadable as JSON.
📄 Episode PDF Report: Generates structured episode reports using ReportLab.
📦 Export Center: Streams assets directly or returns signed cloud URLs via GET /api/download/<asset_id>.
🧰 Tech Stack
Layer	Technologies
Frontend	React 18, Vite 6, React Router v6, Chart.js (react-chartjs-2), Lucide Icons, Custom CSS Design Tokens
Backend	Python, Flask 3, Flask-CORS, Gunicorn, PyJWT, Werkzeug, python-dotenv
Database	MongoDB Atlas (pymongo, dnspython)
AI Providers	Whisper-compatible STT (openai, groq, openai_compatible, faster_whisper, local_whisper), Pyannote Diarization, Configurable LLM (openai, groq, openrouter, huggingface, openai_compatible)
Asset Generation	Pillow (PNG cards/posters), python-pptx (.pptx decks), ReportLab (.pdf reports)
Cloud Storage	S3-compatible (boto3: Cloudflare R2, AWS S3, Backblaze B2, MinIO), Google Cloud Storage, Cloudinary (local storage allowed in dev only)
Testing	pytest (backend unit & integration suites)
Hosting	Frontend on Vercel · Backend on Render · DB on MongoDB Atlas
📁 Repository Structure
text
PodVision-AI/
├── backend/
│   ├── app/
│   │   ├── ai_models/         # STT, diarization, LLM base & factory providers
│   │   ├── config/            # Environment settings (dev / prod / testing)
│   │   ├── database/          # MongoDB Atlas client & index initialization
│   │   ├── models/            # User & podcast models
│   │   ├── routes/            # Blueprints: auth, health, podcasts, audio, content, generation, downloads
│   │   ├── services/          # Pipeline, job worker, cloud storage, registry, adapters
│   │   └── utils/             # Audio validation, JWT auth, Pillow/PPTX/PDF generators
│   ├── tests/                 # 9 pytest test modules
│   ├── .env.example           # Core backend env template
│   ├── .env.member3.example   # AI & cloud storage env template
│   ├── requirements.txt       # Backend dependencies
│   ├── pytest.ini
│   └── run.py                 # Entry point (`gunicorn run:app`)
├── frontend/
│   ├── public/                # Static assets & favicon
│   ├── src/
│   │   ├── components/        # Reusable UI components & route guards
│   │   ├── hooks/             # AuthContext, ToastContext, usePodcasts
│   │   ├── layouts/           # PublicLayout, AuthLayout, AppLayout
│   │   ├── pages/             # Landing, Login, Register, Dashboard, Upload, Processing,
│   │   │                      # Transcript, Summary, Insights, VisualStudio, SocialMedia,
│   │   │                      # Presentation, Quiz, ExportCenter, Settings
│   │   ├── services/          # Axios/fetch API client & domain services
│   │   └── styles/            # Design tokens, layouts, components, pages, workspace CSS
│   ├── .env.example           # Frontend env template (`VITE_API_BASE_URL`)
│   ├── package.json
│   └── vite.config.js
├── docs/
│   ├── API_CONTRACT.md        # Request/response envelopes & error codes
│   ├── DEPLOYMENT.md          # Render + Vercel + Atlas + Storage guide
│   ├── FRONTEND_QA_CHECKLIST.md
│   └── MEMBER3_SETUP.md       # AI providers & background worker guide
├── spec.md                    # Project specification
└── README.md
🌐 API Endpoints Overview

All protected routes require Authorization: Bearer <access_token>.

Group	Method	Endpoint	Description
Health	GET	/api/health	Server & MongoDB Atlas ping status
Auth	POST	/api/auth/register	Create user account
Auth	POST	/api/auth/login	Authenticate & return HS256 JWT
Auth	POST	/api/auth/logout	Revoke active JWT in MongoDB
Auth	GET	/api/auth/me	Fetch current authenticated user
Podcasts	GET / POST	/api/podcasts	List or create podcast records
Podcasts	GET / PUT / DELETE	/api/podcasts/<podcast_id>	Read, update, or delete a podcast
Audio	POST	/api/audio/upload	Validate & upload audio to storage
Audio	POST	/api/audio/process	Queue async AI processing job (202)
Audio	GET	/api/audio/status/<podcast_id>	Poll stage, progress, errors & warnings
Audio	GET	/api/audio/history	Paginated podcast processing history
Audio	GET	/api/audio/providers	Configured STT/LLM/storage status (no secrets)
Content	GET	/api/transcript/<podcast_id>	Transcript JSON or ?format=srt|vtt|txt
Content	GET	/api/summary/<podcast_id>	Short, medium, detailed summaries
Content	GET	/api/insights/<podcast_id>	Combined topics, chapters, quotes, sentiment
Content	GET	/api/chapters/<podcast_id>	Timestamped chapters
Content	GET	/api/quotes/<podcast_id>	Notable extracted quotes
Content	GET	/api/sentiment/<podcast_id>	Sentiment prediction with disclaimer
Generate	POST	/api/generate/highlights	Generate PNG highlight cards
Generate	POST	/api/generate/poster	Generate PNG episode cover poster
Generate	POST	/api/generate/captions	Generate social media captions
Generate	POST	/api/generate/slides	Generate 16:9 .pptx slide deck
Generate	POST	/api/generate/quiz	Generate comprehension quiz
Generate	POST	/api/generate/report	Generate downloadable PDF report
Download	GET	/api/download/<asset_id>	Stream file or return signed URL (?mode=url)

Full envelopes and error codes are documented in docs/API_CONTRACT.md.

🚀 Local Setup
Prerequisites
Python 3.10+
Node.js 18+ & npm
MongoDB Atlas URI (or local MongoDB instance)
API keys for your chosen STT & LLM providers (e.g., Groq or OpenAI)
1. Clone the Repository
bash
git clone https://github.com/chandanamareedu06-png/PodVision-AI.git
cd PodVision-AI
2. Backend Setup (Flask)
bash
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

Add the required values to backend/.env (see backend/.env.example and backend/.env.member3.example):

env
FLASK_ENV=development
SECRET_KEY=your_strong_secret_key
JWT_SECRET_KEY=your_strong_jwt_secret
MONGO_URI=mongodb+srv://<username>:<password>@<cluster>/<database>
DATABASE_NAME=podvision_ai
FRONTEND_ORIGIN=http://localhost:5173
PORT=5000
# Development storage (use r2 / s3 / b2 / minio / gcs / cloudinary in production)
STORAGE_PROVIDER=local
# Example: Groq Whisper STT + LLM
STT_PROVIDER=groq
STT_API_KEY=your_groq_api_key
STT_MODEL=whisper-large-v3
LLM_PROVIDER=groq
LLM_API_KEY=your_groq_api_key
LLM_MODEL=openai/gpt-oss-20b

Run the backend server:

bash
python run.py

Backend runs at http://localhost:5000 (GET /api/health to verify DB connectivity).

3. Frontend Setup (React + Vite)

Open a second terminal:

bash
cd frontend
npm install
cp .env.example .env
npm run dev

Confirm frontend/.env contains:

env
VITE_API_BASE_URL=http://localhost:5000

Frontend runs at http://localhost:5173.

🧪 Running Tests
bash
cd backend
pytest tests/

Test coverage includes auth, health, MongoDB unit tests, podcast CRUD, audio utils, AI provider factories, storage & pipeline services, file generation (PNG/PPTX/PDF), and route tests.

☁️ Deployment Summary
Database: Create a MongoDB Atlas cluster and database named podvision_ai (indexes initialize automatically).
Cloud Storage: Configure Cloudflare R2, AWS S3, Backblaze B2, MinIO, GCS, or Cloudinary (STORAGE_PROVIDER=local is blocked in production).
Backend (Render):
Root directory: backend
Build command: pip install -r requirements.txt
Start command: gunicorn run:app
Set FLASK_ENV=production, secrets, MONGO_URI, FRONTEND_ORIGIN, STT_*, LLM_*, and STORAGE_* variables.
Frontend (Vercel):
Root directory: frontend
Framework preset: Vite
Set VITE_API_BASE_URL to your Render backend URL.

See docs/DEPLOYMENT.md for the complete pre-deployment checklist.

🗄️ MongoDB Collections

users · revoked_tokens (TTL index) · podcasts · transcripts · speakers · summaries · topics · chapters · quotations · sentiments · generated_assets · quizzes

👥 Team Structure
Role	Responsibility
Member 1	Public Landing, Auth UI (/login, /register), Dashboard
Member 2	Core Flask Backend, JWT Auth, MongoDB Atlas, Podcast CRUD
Member 3	Audio Validation, Whisper STT, Diarization, LLM Pipeline, Cloud Storage & File Generation
Member 4	Frontend Workspace Pages, API Integration, Export Center & Deployment Coordination
📚 Documentation
docs/API_CONTRACT.md — API endpoints, payloads, and error codes
docs/MEMBER3_SETUP.md — AI provider configuration & background worker notes
docs/DEPLOYMENT.md — Production deployment checklist (Render + Vercel + Atlas)
docs/FRONTEND_QA_CHECKLIST.md — Frontend QA verification checklist
spec.md — Full project specification
🛡️ Security Notes
Never commit .env files, API keys, MongoDB URIs, cloud storage keys, or generated user uploads.
Production enforces strong SECRET_KEY and JWT_SECRET_KEY values and rejects STORAGE_PROVIDER=local.
Expose Content-Disposition in CORS headers so browser downloads preserve real filenames.

