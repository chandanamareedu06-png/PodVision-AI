# PodVision AI – Audio to Visual Podcast Creator

PodVision AI is a full-stack web app that turns podcast audio into text and visual content. Upload an episode to get a transcript, summaries and insights, then generate posters, highlight cards, slides, quizzes and reports.

## Problem and Solution

Podcasts are long, audio-only and hard to skim, search or promote. PodVision AI turns one recording into a searchable transcript, concise summaries and ready-to-share visuals. It is useful for podcasters, students, educators and content teams.

## How It Works

1. The user registers or logs in.
2. The user uploads an audio file, which is validated and saved to storage.
3. A background job converts the audio, transcribes it and optionally identifies speakers.
4. The LLM creates summaries, topics, chapters, quotes and sentiment estimates.
5. The user views the results, generates assets and downloads them.

## Features

- User registration and login with JWT authentication
- Audio upload (MP3, WAV, M4A, AAC, OGG, FLAC, WEBM) with background processing and status tracking
- Speech-to-text transcripts with timestamps, downloadable as SRT, VTT or TXT
- Optional speaker diarization with Pyannote
- Short, medium and detailed summaries with key takeaways
- Topics, chapters, notable quotes and estimated sentiment
- Generated highlight cards, posters, social media captions, PowerPoint slides, quizzes and PDF reports

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, Vite, React Router, Chart.js, Lucide icons, custom CSS |
| Backend | Python, Flask, Flask-CORS, PyJWT, Gunicorn |
| Database | MongoDB Atlas (PyMongo) |
| Storage | S3, Cloudflare R2, Backblaze B2, MinIO, Google Cloud Storage or Cloudinary |
| AI | Whisper-compatible speech-to-text, configurable LLM provider |
| File generation | Pillow, python-pptx, ReportLab |

## System Design

### System Architecture

The frontend talks only to the Flask API. Long audio jobs run in background threads.

```mermaid
flowchart LR
    U([User]) --> FE["React + Vite frontend"]
    FE -->|"REST + JWT"| API["Flask REST API"]
    API --> DB[("MongoDB Atlas")]
    API --> OS[("Object storage")]
    API --> W["Background worker threads"]
    W --> OS
    W --> DB
    W --> STT["Speech-to-text provider"]
    W --> DIA["Pyannote, optional"]
    W --> LLM["LLM provider"]
    API --> LLM
```

### Use Case Diagram

What a user can do in the system.

```mermaid
flowchart LR
    U([User])
    subgraph PodVision AI
        A(["Register and log in"])
        B(["Upload audio"])
        C(["Process podcast"])
        D(["View transcript and insights"])
        E(["Generate visuals and captions"])
        F(["Generate slides, quiz and report"])
        G(["Download files"])
    end
    U --- A
    U --- B
    U --- C
    U --- D
    U --- E
    U --- F
    U --- G
```

### Class Diagram

AI and storage providers share common interfaces, so they can be swapped through configuration.

```mermaid
classDiagram
    class TranscriptionProvider {
        <<abstract>>
        +is_configured()
        +transcribe()
    }
    class DiarizationProvider {
        <<abstract>>
        +diarize()
    }
    class LLMProvider {
        <<abstract>>
        +generate_summaries()
        +extract_topics()
        +extract_chapters()
        +extract_quotes()
        +estimate_sentiment()
        +generate_quiz()
    }
    class StorageService {
        <<abstract>>
        +upload_bytes()
        +download_bytes()
    }
    TranscriptionProvider <|-- OpenAICompatibleWhisperProvider
    TranscriptionProvider <|-- FasterWhisperLocalProvider
    TranscriptionProvider <|-- LocalOpenAIWhisperProvider
    DiarizationProvider <|-- PyannoteDiarizationProvider
    LLMProvider <|-- OpenAICompatibleLLMProvider
    LLMProvider <|-- HuggingFaceLLMProvider
    LLMProvider <|-- UnconfiguredLLMProvider
    StorageService <|-- S3CompatibleStorageService
    StorageService <|-- GCSStorageService
    StorageService <|-- CloudinaryStorageService
    StorageService <|-- LocalDevStorageService
```

### Sequence Diagram

Upload and processing flow.

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend
    participant API as Flask API
    participant S as Storage
    participant W as Worker
    participant AI as AI providers
    participant DB as MongoDB

    User->>FE: Select audio file
    FE->>API: POST /api/audio/upload
    API->>S: Save audio
    API->>DB: Create podcast record
    API-->>FE: 201 Created
    FE->>API: POST /api/audio/process
    API->>W: Queue job
    API-->>FE: 202 with job_id
    W->>S: Download audio
    W->>AI: Transcribe and analyze
    W->>DB: Save transcript and insights
    loop Until completed or failed
        FE->>API: GET /api/audio/status
        API->>DB: Read status
        API-->>FE: Stage and progress
    end
```

### Activity Diagram

The processing pipeline. A fatal error marks the job as failed. A failed insight step only adds a warning.

```mermaid
flowchart TD
    A([Start]) --> B["Download audio"]
    B --> C["Analyze and convert audio"]
    C --> D["Transcribe"]
    D --> E{"Diarization requested?"}
    E -->|Yes| F["Identify speakers if available"]
    E -->|No| G["Save transcript"]
    F --> G
    G --> H{"Insights enabled and LLM configured?"}
    H -->|Yes| I["Generate summaries, topics, chapters, quotes, sentiment"]
    H -->|No| J([Completed])
    I --> J
```

### State Diagram

Lifecycle of a podcast.

```mermaid
stateDiagram-v2
    [*] --> Uploaded
    Uploaded --> Queued: process requested
    Queued --> Processing: worker starts
    Processing --> Completed: success
    Processing --> Failed: error
    Failed --> Queued: retry
    Completed --> [*]
```

### Database ER Diagram

Logical relationships between MongoDB collections. A `revoked_tokens` collection also supports logout.

```mermaid
erDiagram
    USERS ||--o{ PODCASTS : owns
    PODCASTS ||--o| TRANSCRIPTS : has
    PODCASTS ||--o{ SPEAKERS : has
    PODCASTS ||--o| SUMMARIES : has
    PODCASTS ||--o| TOPICS : has
    PODCASTS ||--o| CHAPTERS : has
    PODCASTS ||--o| QUOTATIONS : has
    PODCASTS ||--o| SENTIMENTS : has
    PODCASTS ||--o{ GENERATED_ASSETS : produces
    PODCASTS ||--o{ QUIZZES : has
```

### Deployment Diagram

The intended production setup.

```mermaid
flowchart TB
    B["User browser"] -->|HTTPS| V["Vercel: React frontend"]
    B -->|"HTTPS API calls"| R["Render: Flask + Gunicorn"]
    R --> M[("MongoDB Atlas")]
    R --> O[("Cloud object storage")]
    R --> AI["External AI APIs"]
```

## Project Structure

```text
PodVision-AI/
├── backend/
│   ├── app/
│   │   ├── ai_models/   # Transcription, diarization, LLM
│   │   ├── config/      # Settings
│   │   ├── database/    # MongoDB connection
│   │   ├── models/      # User and podcast models
│   │   ├── routes/      # REST API blueprints
│   │   ├── services/    # Pipeline, jobs, storage, generation
│   │   └── utils/
│   ├── tests/
│   └── run.py
├── frontend/
│   └── src/             # components, hooks, layouts, pages, services, styles
├── docs/                # API contract, deployment, QA checklist
└── spec.md              # Project specification
```

## Getting Started

### Prerequisites

- Python 3 and pip
- Node.js (18, 20 or 22+) and npm
- A MongoDB Atlas cluster
- API keys for a speech-to-text provider and an LLM provider
- FFmpeg (optional, used for audio analysis)

### 1. Clone the repository

```bash
git clone https://github.com/chandanamareedu06-png/PodVision-AI.git
cd PodVision-AI
```

### 2. Run the backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
python run.py
```

The API runs at `http://localhost:5000`.

### 3. Run the frontend

In a second terminal:

```bash
cd frontend
cp .env.example .env            # Windows: copy .env.example .env
npm install
npm run dev
```

The app runs at `http://localhost:5173`.

## Environment Variables

Add these to `backend/.env`. The AI and storage keys are listed in `backend/.env.member3.example`.

```env
# Core
FLASK_ENV=development
SECRET_KEY=your_secret
JWT_SECRET_KEY=your_jwt_secret
MONGO_URI=your_mongodb_connection_string
DATABASE_NAME=podvision_ai
FRONTEND_ORIGIN=http://localhost:5173

# Storage (local is for development only)
STORAGE_PROVIDER=local

# Speech-to-text (example: Groq)
STT_PROVIDER=groq
STT_API_KEY=your_key
STT_MODEL=whisper-large-v3

# LLM
LLM_PROVIDER=groq
LLM_API_KEY=your_key
LLM_MODEL=your_model_name
```

`frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:5000
```

Never commit `.env` files or put secrets in the frontend.

## API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` | Authentication |
| GET | `/api/auth/me` | Current user |
| POST | `/api/audio/upload`, `/api/audio/process` | Upload and process audio |
| GET | `/api/audio/status/<podcast_id>` | Processing status |
| GET | `/api/audio/history` | Podcast history |
| GET | `/api/transcript/<podcast_id>`, `/api/summary/<podcast_id>`, `/api/insights/<podcast_id>` | Results |
| POST | `/api/generate/{highlights,poster,captions,slides,quiz,report}` | Generate assets |
| GET | `/api/download/<asset_id>` | Download an asset |
| GET | `/api/health` | Health check |

See [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md) for details.

## Testing

```bash
cd backend
pytest
```

## Deployment

The intended setup is Vercel (frontend), Render (backend) and MongoDB Atlas, with cloud object storage for files. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Limitations and Future Scope

- Background jobs run inside the web process, so a server restart can interrupt them. A queue such as Celery or RQ would fix this.
- AI output depends on the chosen provider and audio quality, so review it before publishing.
- Possible additions: multilingual translation, video clip generation and team workspaces.

## Team

Built by a four-member team:

1. Frontend core and authentication
2. Backend core and database
3. Audio processing, AI content and exports
4. Frontend workspace, integration and deployment
