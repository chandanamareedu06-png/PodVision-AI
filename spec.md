# PodVision AI — Project Specification

## 1. Project Overview

**Project name:** PodVision AI – Audio to Visual Podcast Creator

PodVision AI is a full-stack web application that converts podcast audio into useful text and visual content. A user uploads an audio file and can generate a transcript, summaries, topics, quotes, chapters, sentiment insights, social-media captions, visual highlight cards, a podcast poster, a PowerPoint presentation, and a quiz.

The application must be modular, responsive, and deployable. It must not present sample or mock AI output as genuine processing results.

## 2. Technology Stack

### Frontend
- React.js with Vite
- JavaScript, HTML5, CSS3
- Bootstrap or custom responsive CSS
- React Router for navigation
- Lucide React icons
- Chart.js for analytics charts

### Backend
- Python and Flask
- Flask-CORS
- REST APIs
- PyMongo for MongoDB operations
- JWT-based authentication (or another clearly documented token-based approach)
- Background processing for long-running audio jobs

### Database and storage
- MongoDB Atlas is the **only database**.
- PyMongo is used for all database access.
- Use MongoDB ObjectIds and appropriate indexes.
- Store audio and generated files in cloud object storage; store their URLs and metadata in MongoDB.
- Do not store large binary audio/image files inside MongoDB documents.
- Do not use SQLite, MySQL, PostgreSQL, or SQLAlchemy.

### AI and file generation integrations
- Whisper-compatible speech-to-text integration
- Optional Pyannote speaker diarization when configured and supported
- Hugging Face Transformers and/or a configurable LLM provider for summaries, topics, quotes, captions, and quiz generation
- Librosa and FFmpeg for audio analysis/conversion
- Pillow for image assets
- python-pptx for PPTX generation
- ReportLab for PDF generation

AI providers must be isolated behind service modules so they can be changed without rewriting routes. If credentials or a model are unavailable, show a clear configuration/error state; do not substitute fake results.

## 3. Team Structure and Work Division

The project has four members. Each member should work in their assigned area using **Antigravity**. Keep frontend and backend in separate folders so each part can be developed, reviewed, committed, and deployed independently.

### Member 1 — Frontend: Core application and authentication

**Main ownership:** `frontend/`

Tasks:
1. Set up the React + Vite project.
2. Create the shared design system: colors, typography, spacing, buttons, cards, form fields, loading states, alerts, and toast notifications.
3. Build the landing page.
4. Build Register and Login pages.
5. Build the authenticated application layout with sidebar and top navigation.
6. Build the dashboard, recent podcast list, and empty states.
7. Add protected routes and authentication state handling.
8. Make the pages responsive for desktop, tablet, and mobile.
9. Connect register, login, logout, current-user, and podcast-history screens to the backend API through the frontend service layer.

**Expected deliverables:**
- Working React application
- Landing, Register, Login, and Dashboard pages
- Reusable components and layouts
- API client/auth service
- `.env.example` containing `VITE_API_BASE_URL`
- Frontend README/run instructions

**Suggested ownership paths:**
- `frontend/src/components/`
- `frontend/src/layouts/`
- `frontend/src/pages/Landing.jsx`
- `frontend/src/pages/Register.jsx`
- `frontend/src/pages/Login.jsx`
- `frontend/src/pages/Dashboard.jsx`
- `frontend/src/services/`
- `frontend/src/hooks/`
- `frontend/src/styles/`

### Member 2 — Backend: Flask foundation, MongoDB, authentication, and core APIs

**Main ownership:** `backend/app/database/`, `backend/app/models/`, `backend/app/routes/auth.py`, and core API configuration.

Tasks:
1. Set up the Flask application factory and configuration.
2. Configure CORS for local development and the deployed Vercel frontend.
3. Create the reusable MongoDB Atlas connection using PyMongo.
4. Create the required collections and indexes.
5. Implement user registration, login, logout/token invalidation if used, and current-user endpoints.
6. Hash passwords securely; never store plain-text passwords.
7. Add authentication middleware/decorators for protected endpoints.
8. Implement podcast metadata/history CRUD endpoints.
9. Add request validation, consistent JSON responses, and centralized error handling.
10. Provide API documentation and a health endpoint.

**Expected deliverables:**
- Working Flask server
- MongoDB Atlas connection and collection/index setup
- Authentication APIs
- Protected podcast history/metadata APIs
- `.env.example`
- `requirements.txt`
- Backend run instructions and API contract

**Suggested ownership paths:**
- `backend/run.py`
- `backend/app/__init__.py`
- `backend/app/config/`
- `backend/app/database/mongodb.py`
- `backend/app/models/`
- `backend/app/routes/auth.py`
- `backend/app/routes/podcasts.py`
- `backend/app/utils/`

### Member 3 — Backend: Audio processing and AI/content generation

**Main ownership:** `backend/app/services/`, `backend/app/ai_models/`, audio/content routes, and file-generation utilities.

Tasks:
1. Implement audio upload validation for supported formats such as MP3, WAV, and M4A.
2. Integrate cloud object storage for uploaded audio and generated assets. Do not depend on Render's local filesystem for persistent production files.
3. Implement a background-job workflow so long audio processing does not block an HTTP request.
4. Integrate Whisper-compatible transcription and timestamps.
5. Add optional speaker diarization when credentials/model support are available.
6. Save transcript and processing status in MongoDB.
7. Generate short, medium, and detailed summaries.
8. Extract topics, subtopics, quotes, chapters, and timestamps.
9. Generate sentiment estimates and clearly label them as model predictions.
10. Implement generation services for highlight cards, posters, social captions, PPTX presentations, and quizzes.
11. Implement export/download endpoints and handle failed jobs gracefully.

**Expected deliverables:**
- Audio upload and processing APIs
- Background job/status flow
- Modular AI provider/service layer
- Transcript, summary, insights, and generation APIs
- File export/download services
- Configuration documentation for required AI/storage credentials

**Suggested ownership paths:**
- `backend/app/routes/audio.py`
- `backend/app/routes/content.py`
- `backend/app/routes/generation.py`
- `backend/app/routes/downloads.py`
- `backend/app/services/`
- `backend/app/ai_models/`
- `backend/app/utils/audio.py`
- `backend/app/utils/file_generation.py`

### Member 4 — Frontend: Podcast workspace, results, integration, QA, and deployment coordination

**Main ownership:** Remaining feature pages in `frontend/`, end-to-end integration, testing coordination, and deployment documentation/configuration.

Tasks:
1. Build the audio upload and processing-status pages.
2. Build Transcript, Summary, Insights, Visual Studio, Social Media, Presentation, Quiz, Export Center, and Settings pages.
3. Connect these pages to the APIs provided by Members 2 and 3.
4. Display real processing states: queued, processing, completed, and failed.
5. Implement transcript/asset previews, copy actions, and download actions.
6. Add charts for sentiment and other available analytics.
7. Test frontend-backend integration and responsive behavior.
8. Coordinate API contract changes with backend members and report integration bugs.
9. Prepare deployment documentation and coordinate the Vercel and Render deployments with the relevant owners.
10. Verify production environment variables, CORS, health checks, and end-to-end flows.

**Expected deliverables:**
- All remaining frontend feature pages
- Connected API workflows
- Error/loading/empty states
- Frontend integration test checklist
- Deployment guide and final project README contributions

**Suggested ownership paths:**
- `frontend/src/pages/Upload.jsx`
- `frontend/src/pages/Processing.jsx`
- `frontend/src/pages/Transcript.jsx`
- `frontend/src/pages/Summary.jsx`
- `frontend/src/pages/Insights.jsx`
- `frontend/src/pages/VisualStudio.jsx`
- `frontend/src/pages/SocialMedia.jsx`
- `frontend/src/pages/Presentation.jsx`
- `frontend/src/pages/Quiz.jsx`
- `frontend/src/pages/ExportCenter.jsx`
- `frontend/src/pages/Settings.jsx`
- `frontend/src/services/`

> Member 4 is not expected to rewrite backend code. Backend fixes remain with Members 2 and 3. Member 4 owns integration testing and coordinates fixes with them.

## 4. Shared Team Responsibilities

All four members must:
- Use Antigravity for their assigned frontend or backend implementation.
- Read this specification and agree on API request/response contracts before building dependent features.
- Commit only their assigned files where practical.
- Pull the latest shared branch before starting work.
- Avoid committing `.env` files, credentials, audio uploads, generated output folders, `node_modules`, or Python virtual environments.
- Review another member's work before merging major changes.
- Test their feature locally and document setup steps.
- Inform the team before changing shared components, route names, schemas, or API response formats.

## 5. Repository and Folder Structure

Use one GitHub repository with separate frontend and backend directories:

```text
PodVision-AI/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── assets/
│   │   └── styles/
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── ai_models/
│   │   ├── models/
│   │   ├── database/
│   │   │   └── mongodb.py
│   │   ├── utils/
│   │   └── config/
│   ├── tests/
│   ├── .env.example
│   ├── requirements.txt
│   └── run.py
├── docs/
│   ├── API_CONTRACT.md
│   └── DEPLOYMENT.md
├── .gitignore
├── README.md
└── spec.md
```

## 6. API Contract

Frontend and backend members must agree on these endpoint paths and response shapes before integration. All responses should use JSON except file downloads.

### Authentication
- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/auth/logout`
- `GET /api/auth/me`

### Audio and podcast history
- `POST /api/audio/upload`
- `POST /api/audio/process`
- `GET /api/audio/status/<podcast_id>`
- `GET /api/audio/history`

### Podcast content
- `GET /api/transcript/<podcast_id>`
- `GET /api/summary/<podcast_id>`
- `GET /api/insights/<podcast_id>`
- `GET /api/chapters/<podcast_id>`
- `GET /api/quotes/<podcast_id>`
- `GET /api/sentiment/<podcast_id>`

### Generated content
- `POST /api/generate/highlights`
- `POST /api/generate/poster`
- `POST /api/generate/captions`
- `POST /api/generate/slides`
- `POST /api/generate/quiz`

### Downloads and system
- `GET /api/download/<asset_id>`
- `GET /api/health`

### Response conventions
Successful JSON response:

```json
{
  "success": true,
  "message": "Human-readable message",
  "data": {}
}
```

Error response:

```json
{
  "success": false,
  "message": "What went wrong",
  "error_code": "VALIDATION_ERROR"
}
```

Long-running processing should return a podcast/job identifier and an initial status. The frontend should poll the status endpoint or use another documented update mechanism. Do not keep the upload/process request open until all AI work is complete.

## 7. MongoDB Collections

Create and document these collections:
- `users`
- `podcasts`
- `transcripts`
- `speakers`
- `summaries`
- `topics`
- `chapters`
- `quotations`
- `sentiments`
- `generated_assets`
- `quizzes`

Use ObjectIds for identifiers and references. Add indexes for frequently queried fields such as user ID, podcast ID, email, and creation time. Store timestamps in a consistent UTC format.

## 8. Environment Variables

### Backend `.env.example`

```env
FLASK_ENV=development
SECRET_KEY=replace_me
JWT_SECRET_KEY=replace_me
MONGO_URI=mongodb+srv://<username>:<password>@<cluster>/<database>
DATABASE_NAME=podvision_ai
AI_PROVIDER_API_KEY=
STORAGE_PROVIDER=
STORAGE_ACCESS_KEY=
STORAGE_SECRET_KEY=
STORAGE_BUCKET=
FRONTEND_ORIGIN=http://localhost:5173
```

Add provider-specific variables only when the chosen integration requires them. Never commit real values.

### Frontend `.env.example`

```env
VITE_API_BASE_URL=http://localhost:5000
```

Only public configuration belongs in frontend environment variables. Never put MongoDB credentials, JWT signing secrets, storage secrets, or private AI keys in Vite variables.

## 9. GitHub Collaboration Workflow

1. Create one GitHub repository named `PodVision-AI`.
2. Keep `main` as the stable branch.
3. Create one working branch per member, for example:
   - `feature/frontend-core`
   - `feature/backend-core`
   - `feature/ai-processing`
   - `feature/frontend-workspace`
4. Each member commits and pushes their assigned work to their own branch.
5. Open a Pull Request into `main`.
6. Another member reviews the changes and checks that the app still runs.
7. Resolve merge conflicts together; do not overwrite another member's work.
8. Merge only tested work into `main`.
9. Tag or record a stable commit before final deployment.

Suggested commit format:

```text
feat(frontend): add login and dashboard
feat(backend): add MongoDB connection
feat(ai): add transcription service
fix(integration): handle processing status errors
docs: add deployment instructions
```

## 10. Antigravity Working Instructions

Each member should open the **same cloned GitHub repository** in Antigravity, switch to their assigned branch, and ask Antigravity to work only inside their owned folders.

Before asking Antigravity to implement a feature:
1. Give it this `spec.md`.
2. State the member's role and owned folders.
3. Ask it to inspect the existing project before creating or overwriting files.
4. Ask it to preserve the agreed folder structure and API contract.
5. Ask it to implement the feature, run available checks, and report changed files and commands.
6. Review the generated code and test it before committing.

Do not ask all four Antigravity sessions to independently generate the entire project in the same branch. That can create duplicate files, conflicting route contracts, and overwritten work.

## 11. Local Development

Run the frontend and backend separately.

### Backend

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate
pip install -r requirements.txt
python run.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend should read the backend URL from `VITE_API_BASE_URL`. The backend should allow the local Vite origin through CORS.

## 12. Deployment Plan

### GitHub
- Store the complete source code in one repository.
- Keep `frontend/` and `backend/` independent.
- Protect secrets using environment variables, not committed files.

### Frontend — Vercel
- Import the GitHub repository into Vercel.
- Set the project root directory to `frontend`.
- Use the Vite build command: `npm run build`.
- Use the output directory: `dist`.
- Configure `VITE_API_BASE_URL` to the deployed Render backend URL, including the API base as agreed by the team.
- Redeploy after changing environment variables.

### Backend — Render
- Create a Web Service connected to the same GitHub repository.
- Set the root directory to `backend`.
- Install dependencies from `requirements.txt`.
- Configure a production start command using a production WSGI server such as Gunicorn (add it to `requirements.txt`), for example: `gunicorn run:app` if `run.py` exposes an `app` object.
- Set MongoDB, JWT, AI provider, storage, and allowed frontend-origin environment variables in Render.
- Bind the server to Render's provided port and `0.0.0.0`.
- Add a health-check path such as `/api/health`.
- Do not rely on Render's local filesystem for persistent uploaded audio or generated assets.

### MongoDB Atlas
- Create a cluster and database named `podvision_ai` (or the agreed database name).
- Create a database user with only the permissions required by the application.
- Configure Atlas network access appropriately for the deployed backend.
- Add the connection string as `MONGO_URI` in Render, not in GitHub or frontend settings.

### Cloud object storage
Choose and configure one object-storage provider for audio and generated assets before production deployment. Put its credentials only in Render environment variables. The exact provider and SDK must be recorded in `docs/DEPLOYMENT.md`.

## 13. Testing and Acceptance Criteria

The project is considered ready for final demonstration when:

- A user can register, log in, and access a protected dashboard.
- User-specific podcast history is returned from MongoDB.
- A supported audio file can be uploaded and validated.
- The processing job returns a status and can complete or fail with a clear message.
- Real transcription is produced when the required model/API is configured.
- Summary and insight features use actual transcript content.
- Generated assets can be stored and downloaded.
- Missing AI/storage credentials produce clear setup messages, not fabricated results.
- Frontend and backend communicate using the agreed API contract.
- Important pages work on desktop and mobile.
- Secrets and generated/private files are excluded from Git.
- The Vercel frontend can communicate with the Render backend.
- The deployed backend can connect to MongoDB Atlas and cloud storage.
- README and deployment instructions are sufficient for another developer to run the project.

## 14. Important Scope and Reliability Notes

- Some AI features require paid API access, model downloads, GPU resources, or separate provider accounts. Confirm the selected provider and cost limits before enabling them.
- Speaker diarization is optional and must be clearly marked unavailable if it is not configured.
- Sentiment and emotion labels are estimates, not objective facts.
- Background processing must be suitable for the chosen Render service and its runtime limits. If a separate worker/queue is needed, document and deploy it rather than pretending a normal request can process long audio reliably.
- Choose cloud object storage before production; Render's ephemeral local disk is not a permanent file store.
- Build and verify a small end-to-end vertical slice first: register/login → upload → processing status → transcript → summary → download. Then expand to the remaining generators.

---

**Final deliverable:** A GitHub-hosted, modular PodVision AI application with a React/Vite frontend deployed on Vercel, a Flask backend deployed on Render, MongoDB Atlas as its only database, and configurable AI/audio-processing and cloud-storage integrations.
