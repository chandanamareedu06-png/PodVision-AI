# PodVision AI — Backend API Contract

**API Version:** `1.0.0`  
**Base URL (Local):** `http://localhost:5000`  
**Base URL (Production):** `https://<your-render-service>.onrender.com`  
**Database:** MongoDB Atlas (via PyMongo)  
**Authentication:** Bearer JWT (`Authorization: Bearer <access_token>`)

> This document covers all **Member 2 (Core Backend)** endpoints and lists the agreed **Member 3 (Audio & AI)** endpoint paths from `spec.md` so the team stays aligned.

---

## Response Format Conventions

### Success Envelope

```json
{
  "success": true,
  "message": "Operation successful",
  "data": {}
}
```

### Error Envelope

```json
{
  "success": false,
  "message": "Description of error",
  "error_code": "ERROR_CODE"
}
```

### Common Error Codes

| HTTP Status | `error_code` | Meaning |
| --- | --- | --- |
| 400 | `MISSING_FIELDS` | Required request fields are missing or empty |
| 400 | `VALIDATION_ERROR` | Field failed validation rules |
| 400 | `INVALID_EMAIL` | Email format is invalid |
| 400 | `WEAK_PASSWORD` | Password does not meet strength requirements |
| 400 | `INVALID_OBJECT_ID` | Path/ID parameter is not a valid MongoDB ObjectId |
| 400 | `INVALID_JSON_BODY` | Malformed or non-object JSON payload |
| 401 | `MISSING_TOKEN` | Missing `Authorization` header |
| 401 | `INVALID_AUTH_HEADER` | Header is not in `Bearer <token>` format |
| 401 | `INVALID_TOKEN` | JWT signature/claims are invalid |
| 401 | `TOKEN_EXPIRED` | JWT has expired |
| 401 | `TOKEN_REVOKED` | JWT was invalidated via logout |
| 401 | `INVALID_CREDENTIALS` | Email or password is incorrect |
| 403 | `ACCOUNT_DISABLED` | User account has `is_active: false` |
| 404 | `PODCAST_NOT_FOUND` | Podcast does not exist or belongs to another user |
| 404 | `NOT_FOUND` | Route does not exist |
| 405 | `METHOD_NOT_ALLOWED` | HTTP method not supported for this route |
| 409 | `EMAIL_ALREADY_EXISTS` | Email is already registered |
| 415 | `INVALID_CONTENT_TYPE` | `Content-Type` header is not `application/json` |
| 500 | `DATABASE_ERROR` | MongoDB query/write failure |
| 500 | `INTERNAL_SERVER_ERROR` | Unhandled server error |
| 503 | `DATABASE_UNAVAILABLE` | MongoDB Atlas is unreachable or not configured |

---

## Authentication & Logout Strategy

- Tokens are signed with **HS256** using `JWT_SECRET_KEY`.
- Each access token includes:
  - `sub` — MongoDB user ID (string)
  - `jti` — unique UUID4 token identifier
  - `type` — `"access"`
  - `iat` — issued-at UTC timestamp
  - `exp` — expiration UTC timestamp (default: 24 hours, configurable via `JWT_ACCESS_TOKEN_EXPIRES_HOURS`)
- **Token invalidation (`POST /api/auth/logout`):** Because JWTs are stateless, logging out inserts the token's `jti`, `user_id`, `revoked_at`, and `expires_at` into the MongoDB `revoked_tokens` collection. Every protected request checks whether `jti` is in `revoked_tokens`. A MongoDB **TTL index** on `expires_at` (`expireAfterSeconds: 0`) automatically removes expired records.

---

## 1. System Endpoints

### `GET /api/health`

Reports server health, real-time MongoDB Atlas ping status, and API version.

- **Authentication:** None
- **Status Codes:** `200 OK` (DB connected), `503 Service Unavailable` (DB not configured or unreachable)

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "PodVision AI API and database are healthy.",
  "data": {
    "server": "ok",
    "database": "connected",
    "database_connected": true,
    "database_name": "podvision_ai",
    "database_message": "MongoDB Atlas connection is healthy.",
    "api_version": "1.0.0",
    "environment": "development",
    "timestamp": "2026-12-25T09:00:00+00:00"
  }
}
```

**Example Error Response (`503`):**

```json
{
  "success": false,
  "message": "Server is running, but database connection is unavailable.",
  "error_code": "DATABASE_UNAVAILABLE",
  "data": {
    "server": "ok",
    "database": "not_configured",
    "database_connected": false,
    "database_name": "podvision_ai",
    "database_message": "MONGO_URI is not configured in environment variables.",
    "api_version": "1.0.0",
    "environment": "development",
    "timestamp": "2026-12-25T09:00:00+00:00"
  }
}
```

---

## 2. Authentication Endpoints

### `POST /api/auth/register`

Creates a new user account in MongoDB with a Werkzeug-hashed password.

- **Authentication:** None
- **Required Fields:** `name` (2–100 chars), `email` (valid email, stored lowercase & unique), `password` (8–128 chars, at least 1 letter and 1 number)
- **Status Codes:** `201 Created`, `400 Bad Request`, `409 Conflict`, `415 Unsupported Media Type`, `503 Service Unavailable`

**Example Request Body:**

```json
{
  "name": "Aarav Sharma",
  "email": "aarav@example.com",
  "password": "Password123"
}
```

**Example Success Response (`201`):**

```json
{
  "success": true,
  "message": "User registered successfully.",
  "data": {
    "user": {
      "id": "676b2c1a9f1b2c3d4e5f6789",
      "name": "Aarav Sharma",
      "email": "aarav@example.com",
      "role": "user",
      "is_active": true,
      "created_at": "2026-12-25T09:05:00+00:00",
      "updated_at": "2026-12-25T09:05:00+00:00"
    }
  }
}
```

**Example Error Response (`409`):**

```json
{
  "success": false,
  "message": "An account with this email address already exists.",
  "error_code": "EMAIL_ALREADY_EXISTS"
}
```

---

### `POST /api/auth/login`

Verifies user credentials and returns a JWT access token with safe user details.

- **Authentication:** None
- **Required Fields:** `email`, `password`
- **Status Codes:** `200 OK`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `503 Service Unavailable`

**Example Request Body:**

```json
{
  "email": "aarav@example.com",
  "password": "Password123"
}
```

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Login successful.",
  "data": {
    "access_token": "<jwt_token>",
    "token_type": "Bearer",
    "expires_in": 86400,
    "user": {
      "id": "676b2c1a9f1b2c3d4e5f6789",
      "name": "Aarav Sharma",
      "email": "aarav@example.com",
      "role": "user",
      "is_active": true,
      "created_at": "2026-12-25T09:05:00+00:00",
      "updated_at": "2026-12-25T09:05:00+00:00"
    }
  }
}
```

**Example Error Response (`401`):**

```json
{
  "success": false,
  "message": "Invalid email or password.",
  "error_code": "INVALID_CREDENTIALS"
}
```

---

### `POST /api/auth/logout`

Revokes the active JWT access token so future requests using it are rejected with `401 TOKEN_REVOKED`.

- **Authentication:** Required (`Authorization: Bearer <access_token>`)
- **Request Body:** None required
- **Status Codes:** `200 OK`, `401 Unauthorized`, `503 Service Unavailable`

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Logged out successfully.",
  "data": {}
}
```

---

### `GET /api/auth/me`

Returns the profile of the currently authenticated user. Never includes `password_hash`.

- **Authentication:** Required (`Authorization: Bearer <access_token>`)
- **Status Codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `503 Service Unavailable`

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Authenticated user retrieved successfully.",
  "data": {
    "user": {
      "id": "676b2c1a9f1b2c3d4e5f6789",
      "name": "Aarav Sharma",
      "email": "aarav@example.com",
      "role": "user",
      "is_active": true,
      "created_at": "2026-12-25T09:05:00+00:00",
      "updated_at": "2026-12-25T09:05:00+00:00"
    }
  }
}
```

**Example Error Response (`401`):**

```json
{
  "success": false,
  "message": "Authentication token is required.",
  "error_code": "MISSING_TOKEN"
}
```

---

## 3. Podcast Metadata & History CRUD Endpoints

All endpoints below require authentication and strictly scope queries to the authenticated user's `user_id`. Accessing or modifying another user's podcast returns `404 PODCAST_NOT_FOUND`.

Allowed `status` values: `created`, `uploaded`, `queued`, `processing`, `completed`, `failed`.

### `POST /api/podcasts`

Creates a podcast metadata document associated with the authenticated user.

- **Authentication:** Required
- **Required Fields:** `title` (2–200 chars)
- **Optional Fields:** `description` (0–5000 chars), `status` (default `"created"`), `tags` (list of up to 20 strings), `metadata` (JSON object)
- **Status Codes:** `201 Created`, `400 Bad Request`, `401 Unauthorized`, `415 Unsupported Media Type`, `503 Service Unavailable`

**Example Request Body:**

```json
{
  "title": "Episode 1: Building AI Products",
  "description": "Discussion on practical AI architecture.",
  "status": "created",
  "tags": ["ai", "product", "engineering"],
  "metadata": {
    "language": "en",
    "episode_number": 1
  }
}
```

**Example Success Response (`201`):**

```json
{
  "success": true,
  "message": "Podcast created successfully.",
  "data": {
    "podcast": {
      "id": "676b2d459f1b2c3d4e5f6790",
      "user_id": "676b2c1a9f1b2c3d4e5f6789",
      "title": "Episode 1: Building AI Products",
      "description": "Discussion on practical AI architecture.",
      "status": "created",
      "tags": ["ai", "product", "engineering"],
      "metadata": {
        "language": "en",
        "episode_number": 1
      },
      "audio_url": null,
      "audio_filename": null,
      "duration_seconds": null,
      "error_message": null,
      "created_at": "2026-12-25T09:10:00+00:00",
      "updated_at": "2026-12-25T09:10:00+00:00"
    }
  }
}
```

---

### `GET /api/podcasts`

Lists only the authenticated user's podcasts, sorted newest first (`created_at DESC`).

- **Authentication:** Required
- **Query Parameters:**
  - `page` (optional integer, default `1`, min `1`)
  - `limit` (optional integer, default `10`, range `1–100`)
  - `status` (optional filter matching allowed status values)
- **Status Codes:** `200 OK`, `400 Bad Request`, `401 Unauthorized`, `503 Service Unavailable`

**Example Request:** `GET /api/podcasts?page=1&limit=10`

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Podcasts retrieved successfully.",
  "data": {
    "podcasts": [
      {
        "id": "676b2d459f1b2c3d4e5f6790",
        "user_id": "676b2c1a9f1b2c3d4e5f6789",
        "title": "Episode 1: Building AI Products",
        "description": "Discussion on practical AI architecture.",
        "status": "created",
        "tags": ["ai", "product", "engineering"],
        "metadata": { "language": "en", "episode_number": 1 },
        "audio_url": null,
        "audio_filename": null,
        "duration_seconds": null,
        "error_message": null,
        "created_at": "2026-12-25T09:10:00+00:00",
        "updated_at": "2026-12-25T09:10:00+00:00"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 10,
      "total": 1,
      "total_pages": 1,
      "has_next": false,
      "has_prev": false
    }
  }
}
```

---

### `GET /api/podcasts/<podcast_id>`

Returns a single podcast owned by the authenticated user.

- **Authentication:** Required
- **Status Codes:** `200 OK`, `400 Bad Request` (`INVALID_OBJECT_ID`), `401 Unauthorized`, `404 Not Found`

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Podcast retrieved successfully.",
  "data": {
    "podcast": {
      "id": "676b2d459f1b2c3d4e5f6790",
      "user_id": "676b2c1a9f1b2c3d4e5f6789",
      "title": "Episode 1: Building AI Products",
      "description": "Discussion on practical AI architecture.",
      "status": "created",
      "tags": ["ai", "product", "engineering"],
      "metadata": { "language": "en", "episode_number": 1 },
      "audio_url": null,
      "audio_filename": null,
      "duration_seconds": null,
      "error_message": null,
      "created_at": "2026-12-25T09:10:00+00:00",
      "updated_at": "2026-12-25T09:10:00+00:00"
    }
  }
}
```

**Example Error Response (`400`):**

```json
{
  "success": false,
  "message": "Invalid podcast_id: 'not-an-id' is not a valid ObjectId.",
  "error_code": "INVALID_OBJECT_ID"
}
```

---

### `PUT /api/podcasts/<podcast_id>`

Updates permitted metadata fields on a podcast owned by the authenticated user. Immutable fields (`_id`, `user_id`, `created_at`) cannot be modified.

- **Authentication:** Required
- **Updatable Fields (at least one required):** `title`, `description`, `status`, `tags`, `metadata`
- **Status Codes:** `200 OK`, `400 Bad Request`, `401 Unauthorized`, `404 Not Found`, `415 Unsupported Media Type`

**Example Request Body:**

```json
{
  "title": "Episode 1: Building Production AI Products",
  "description": "Updated show notes.",
  "tags": ["ai", "production"]
}
```

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Podcast updated successfully.",
  "data": {
    "podcast": {
      "id": "676b2d459f1b2c3d4e5f6790",
      "user_id": "676b2c1a9f1b2c3d4e5f6789",
      "title": "Episode 1: Building Production AI Products",
      "description": "Updated show notes.",
      "status": "created",
      "tags": ["ai", "production"],
      "metadata": { "language": "en", "episode_number": 1 },
      "audio_url": null,
      "audio_filename": null,
      "duration_seconds": null,
      "error_message": null,
      "created_at": "2026-12-25T09:10:00+00:00",
      "updated_at": "2026-12-25T09:15:00+00:00"
    }
  }
}
```

---

### `DELETE /api/podcasts/<podcast_id>`

Deletes a podcast metadata record owned by the authenticated user.

- **Authentication:** Required
- **Status Codes:** `200 OK`, `400 Bad Request`, `401 Unauthorized`, `404 Not Found`

**Example Success Response (`200`):**

```json
{
  "success": true,
  "message": "Podcast deleted successfully.",
  "data": {
    "deleted_id": "676b2d459f1b2c3d4e5f6790"
  }
}
```

**Example Error Response (`404`):**

```json
{
  "success": false,
  "message": "Podcast not found.",
  "error_code": "PODCAST_NOT_FOUND"
}
```

---

## 4. MongoDB Collections & Indexes

Initialized automatically by `backend/app/database/mongodb.py`:

| Collection | Indexes |
| --- | --- |
| `users` | `email` (unique), `created_at` (desc) |
| `podcasts` | `user_id`, `(user_id, created_at desc)`, `created_at` (desc), `status` |
| `transcripts` | `podcast_id`, `created_at` (desc) |
| `speakers` | `podcast_id`, `created_at` (desc) |
| `summaries` | `podcast_id`, `created_at` (desc) |
| `topics` | `podcast_id`, `created_at` (desc) |
| `chapters` | `podcast_id`, `created_at` (desc) |
| `quotations` | `podcast_id`, `created_at` (desc) |
| `sentiments` | `podcast_id`, `created_at` (desc) |
| `generated_assets` | `podcast_id`, `user_id`, `created_at` (desc) |
| `quizzes` | `podcast_id`, `created_at` (desc) |
| `revoked_tokens` | `jti` (unique), `expires_at` (TTL, `expireAfterSeconds=0`) |

---

## 5. Planned Member 3 Endpoints (Not Yet Implemented by Member 2)

For team coordination with `spec.md`:
- `POST /api/audio/upload`
- `POST /api/audio/process`
- `GET /api/audio/status/<podcast_id>`
- `GET /api/audio/history` *(note: Member 2 provides full CRUD history at `/api/podcasts`; Member 3 and frontend teams should confirm whether `/api/audio/history` aliases `/api/podcasts` or exposes upload-job-specific details)*
- `GET /api/transcript/<podcast_id>`
- `GET /api/summary/<podcast_id>`
- `GET /api/insights/<podcast_id>`
- `GET /api/chapters/<podcast_id>`
- `GET /api/quotes/<podcast_id>`
- `GET /api/sentiment/<podcast_id>`
- `POST /api/generate/highlights`
- `POST /api/generate/poster`
- `POST /api/generate/captions`
- `POST /api/generate/slides`
- `POST /api/generate/quiz`
- `GET /api/download/<asset_id>`
