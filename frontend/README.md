# PodVision AI — Frontend

React + Vite frontend for **PodVision AI – Audio to Visual Podcast Creator**.

This initial implementation covers **Member 1 — Core Application and Authentication**:
- Design system (`tokens.css`, `global.css`, `components.css`, `layouts.css`, `pages.css`)
- Reusable UI components (Button, Card, FormField, Alert, Badge, StatusBadge, Loader, Skeleton, EmptyState, Toast notifications, BrandLogo)
- Public **Landing** page (`/`)
- **Register** (`/register`) and **Login** (`/login`) pages with validation and real API integration
- Protected **AppLayout** shell with responsive sidebar and top navigation
- **Dashboard** (`/dashboard`) with real podcast history, summary counts, loading skeletons, error state, and empty state
- Protected and public-only route guards + Auth & Toast contexts
- Centralized API client ready for Member 4 to add workspace services

## Quick Start

```bash
cd frontend
cp .env.example .env
# On Windows PowerShell:
# Copy-Item .env.example .env

npm install
npm run dev
```

The app runs locally at `http://localhost:5173`.

## Environment Variables

Configure `frontend/.env` using `frontend/.env.example`:

```env
VITE_API_BASE_URL=http://localhost:5000
```

Only public configuration belongs in `VITE_*` variables. Do **not** store MongoDB credentials, JWT secrets, storage keys, or private AI keys in the frontend.

> Note: `apiClient.js` expects `VITE_API_BASE_URL` to be the backend origin (e.g. `http://localhost:5000`) and appends `/api/...` automatically (it also avoids duplicating `/api` if the env value already ends in `/api`).

## Scripts

| Command | Description |
|---|---|
| `npm run dev` | Start Vite development server |
| `npm run build` | Build production bundle into `dist/` |
| `npm run preview` | Preview the production build locally |

## Folder Structure

```text
frontend/
├── public/
│   └── favicon.svg
├── src/
│   ├── components/    # Shared UI components, RouteGuards, ToastContainer, WorkspacePlaceholder
│   ├── hooks/         # AuthContext, ToastContext, useAuth, useToast, usePodcasts
│   ├── layouts/       # PublicLayout, AuthLayout, AppLayout
│   ├── pages/         # Landing, Register, Login, Dashboard (Member 1)
│   ├── services/      # apiClient, authService, podcastService
│   ├── styles/        # tokens, global, components, layouts, pages
│   ├── App.jsx        # Router with reserved Member 4 workspace routes
│   └── main.jsx       # Entry point
├── .env.example
├── package.json
└── vite.config.js
```

## API Endpoints Integrated (Member 1)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Create user account |
| `POST` | `/api/auth/login` | Authenticate user and receive token |
| `POST` | `/api/auth/logout` | Log out / invalidate session |
| `GET` | `/api/auth/me` | Fetch current authenticated user |
| `GET` | `/api/audio/history` | Fetch user-specific podcast history |
| `GET` | `/api/health` | Optional health check helper |

Expected response envelopes:

```json
{ "success": true, "message": "...", "data": {} }
{ "success": false, "message": "...", "error_code": "VALIDATION_ERROR" }
```

### Integration Notes for Member 2 & Member 4
- **Auth payload flexibility:** `authService.js` sends `{ name, email, password }` on register and `{ email, password }` on login, and accepts `data.token` or `data.access_token` plus `data.user` (falling back to `GET /api/auth/me` if login returns only a token). Confirm exact field names in `docs/API_CONTRACT.md`.
- **History payload flexibility:** `podcastService.js` reads arrays from `data`, `data.podcasts`, `data.items`, or `data.history`, and normalizes `id`/`_id`/`podcast_id`.
- **Adding workspace services (Member 4):** Import `apiRequest` from `src/services/apiClient.js` in new files (`audioService.js`, `contentService.js`, `generationService.js`, `downloadService.js`) to automatically inherit the base URL, Bearer auth header, FormData support, and error parsing.
- **Adding workspace pages (Member 4):** Replace the `<WorkspacePlaceholder />` routes in `src/App.jsx` with the real page components as they are built.
- **No mock data:** If the backend is unavailable or returns an error, the Dashboard displays a clear connection/error alert with a Retry action rather than fabricated records.
