# Resuvo (P04) — REST API Contract (`/api/v1`)

> **Base URL**: `/api/v1`  
> **Authentication**: `Authorization: Bearer <jwt_token>`  
> **Content Type**: `application/json` (except resume uploads: `multipart/form-data`)

---

## 1. Standardized Error Envelope & Codes

All non-2xx responses from FastAPI global exception handlers ([errors.py](file:///home/dmin/Resuvo/backend/app/core/errors.py)) return:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description of the error.",
    "details": null
  }
}
```

| HTTP Status | Error Code | Trigger |
|---|---|---|
| `400` | `FILE_PARSING_ERROR` | Unsupported MIME type, oversize (> 5 MB), corrupt PDF/DOCX, or empty extracted text |
| `401` | `AUTHENTICATION_ERROR` | Missing, expired, or invalid JWT token; invalid login credentials |
| `403` | `AUTHORIZATION_ERROR` | Insufficient `UserRole` (`ADMIN` required) or accessing another user's resource |
| `404` | `NOT_FOUND` | Requested resume, version, job description, analysis session, or profile does not exist |
| `409` | `CONFLICT` | Duplicate email registration or conflicting resource state |
| `409` | `INVALID_STATE_TRANSITION` | Illegal `AnalysisStatus` transition in `AnalysisStateMachine` |
| `422` | `VALIDATION_ERROR` / `REQUEST_VALIDATION_ERROR` | Pydantic schema validation failure or domain validation failure (e.g., weights != 1.0) |
| `500` | `INTERNAL_SERVER_ERROR` | Unhandled server exception (no stack traces or secrets returned) |

---

## 2. Shared Enumerations

Defined in [enums.py](file:///home/dmin/Resuvo/backend/app/core/enums.py):
- `UserRole`: `CANDIDATE`, `ADMIN`
- `CareerLevel`: `INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, `SENIOR`
- `ScanType`: `QUICK_SCAN`, `DEEP_SCAN`
- `AnalysisStatus`: `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`
- `RecommendationPriority`: `HIGH`, `MEDIUM`, `LOW`

---

## 3. Health Endpoints

### `GET /api/v1/health`
Public liveness and readiness check.

**Response `200 OK`**:
```json
{
  "status": "ok",
  "app": "Resuvo",
  "version": "1.0.0",
  "environment": "development",
  "providers": {
    "database": "connected",
    "ai_provider": "gemini",
    "open_data_provider": "esco",
    "storage_provider": "local"
  }
}
```

---

## 4. Auth Endpoints

### `POST /api/v1/auth/register`
Register a new `CANDIDATE` account.

**Request Body**:
```json
{
  "email": "candidate@example.com",
  "password": "StrongPassword123!",
  "full_name": "Alex Nguyen",
  "target_career_level": "JUNIOR"
}
```
**Response `201 Created`**:
```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user": {
    "id": "uuid",
    "email": "candidate@example.com",
    "full_name": "Alex Nguyen",
    "role": "CANDIDATE",
    "target_career_level": "JUNIOR",
    "is_active": true,
    "created_at": "2026-12-18T00:00:00Z"
  }
}
```
**Errors**: `409 CONFLICT` (email already registered), `422 REQUEST_VALIDATION_ERROR`.

### `POST /api/v1/auth/login`
Authenticate with email and password.

**Request Body**:
```json
{
  "email": "candidate@example.com",
  "password": "StrongPassword123!"
}
```
**Response `200 OK`**: Same shape as register (`access_token`, `token_type`, `user`).  
**Errors**: `401 AUTHENTICATION_ERROR`.

### `GET /api/v1/auth/me`
Return the currently authenticated user from the Bearer JWT.

**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`**: User object.

---

## 5. Users Endpoints

### `GET /api/v1/users/me`
Fetch current user profile.  
**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`**: User object (`id`, `email`, `full_name`, `role`, `target_career_level`, `is_active`, `created_at`, `updated_at`).

### `PATCH /api/v1/users/me`
Update current user's `full_name` or `target_career_level`.  
**Auth**: `CANDIDATE` or `ADMIN`  
**Request Body**:
```json
{
  "full_name": "Alex Nguyen",
  "target_career_level": "MIDDLE"
}
```
**Response `200 OK`**: Updated User object.

---

## 6. Resumes Endpoints

### `POST /api/v1/resumes`
Upload a new resume (PDF or DOCX, max 5 MB) creating `resumes` + `resume_versions` (`version_number = 1`).

**Auth**: `CANDIDATE` or `ADMIN`  
**Request**: `multipart/form-data`
- `title`: string (optional; defaults to filename)
- `file`: binary (`.pdf` or `.docx`)

**Response `201 Created`**:
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "title": "Backend Engineer CV",
  "current_version_id": "uuid",
  "created_at": "2026-12-18T00:00:00Z",
  "updated_at": "2026-12-18T00:00:00Z",
  "latest_version": {
    "id": "uuid",
    "version_number": 1,
    "original_filename": "alex_cv.pdf",
    "mime_type": "application/pdf",
    "file_size_bytes": 102400,
    "file_hash": "sha256...",
    "parse_warnings": [],
    "created_at": "2026-12-18T00:00:00Z"
  }
}
```
**Errors**: `400 FILE_PARSING_ERROR`, `401 AUTHENTICATION_ERROR`.

### `GET /api/v1/resumes`
List resumes owned by the authenticated user.  
**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`**: Array of resume summaries.

### `GET /api/v1/resumes/{resume_id}`
Get resume details and all `resume_versions` (ownership enforced).  
**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: Resume object with `versions: [...]`.  
**Errors**: `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

### `POST /api/v1/resumes/{resume_id}/versions`
Upload a new version (`version_number = N + 1`) for an existing resume (`multipart/form-data` with `file`).  
**Auth**: Owner or `ADMIN`  
**Response `201 Created`**: New `ResumeVersion` object.

### `GET /api/v1/resumes/{resume_id}/versions/{version_id}`
Retrieve a specific resume version including extracted `raw_text` and `parsed_json`.  
**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: Detailed `ResumeVersion` object.

### `DELETE /api/v1/resumes/{resume_id}`
Delete a resume and its versions/stored files.  
**Auth**: Owner or `ADMIN`  
**Response `204 No Content`**.

---

## 7. Job Descriptions Endpoints

### `POST /api/v1/jobs`
Create a target job description and parse skill requirements via `OpenDataProvider` (ESCO / offline).

**Auth**: `CANDIDATE` or `ADMIN`  
**Request Body**:
```json
{
  "title": "Junior Backend Engineer",
  "company": "Acme Tech",
  "career_level": "JUNIOR",
  "raw_text": "Looking for Python, FastAPI, PostgreSQL, Docker, and REST API experience..."
}
```
**Response `201 Created`**:
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "title": "Junior Backend Engineer",
  "company": "Acme Tech",
  "career_level": "JUNIOR",
  "raw_text": "...",
  "parsed_json": {
    "extracted_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "REST API"],
    "normalized_esco_skills": []
  },
  "created_at": "2026-12-18T00:00:00Z"
}
```

### `GET /api/v1/jobs`
List job descriptions created by the current user.  
**Response `200 OK`**: Array of `JobDescription` objects.

### `GET /api/v1/jobs/{job_id}`
Retrieve a single job description (ownership enforced).  
**Response `200 OK`**: `JobDescription` object.

### `DELETE /api/v1/jobs/{job_id}`
Delete a job description (ownership enforced).  
**Response `204 No Content`**.

---

## 8. Analysis Endpoints (`QUICK_SCAN` & `DEEP_SCAN`)

### `POST /api/v1/analyses`
Create and execute an ATS evaluation session (`PENDING -> PROCESSING -> COMPLETED` or `FAILED`).

**Auth**: `CANDIDATE` or `ADMIN` (must own `resume_version_id` and `job_description_id`)  
**Request Body**:
```json
{
  "resume_id": "uuid",
  "resume_version_id": "uuid",
  "job_description_id": "uuid",
  "scan_type": "DEEP_SCAN",
  "career_level": "JUNIOR"
}
```
*(Note: `resume_version_id` may be optional if `resume_id` defaults to `current_version_id`; `career_level` defaults to JD or user `target_career_level`.)*

**Response `201 Created`**:
```json
{
  "session": {
    "id": "uuid",
    "user_id": "uuid",
    "resume_id": "uuid",
    "resume_version_id": "uuid",
    "job_description_id": "uuid",
    "scoring_profile_id": "uuid",
    "scan_type": "DEEP_SCAN",
    "career_level": "JUNIOR",
    "status": "COMPLETED",
    "retry_count": 0,
    "error_message": null,
    "started_at": "2026-12-18T00:00:01Z",
    "completed_at": "2026-12-18T00:00:02Z",
    "created_at": "2026-12-18T00:00:00Z"
  },
  "result": {
    "id": "uuid",
    "overall_score": 82.5,
    "keyword_match_score": 85.0,
    "semantic_similarity_score": 79.0,
    "experience_match_score": 80.0,
    "criterion_scores_json": {
      "keywords": 85.0,
      "skills": 84.0,
      "experience": 80.0,
      "structure": 81.0
    },
    "matched_skills_json": ["Python", "FastAPI", "PostgreSQL"],
    "missing_skills_json": ["Docker"],
    "strengths_json": ["Clear backend API project metrics"],
    "issues_json": ["Missing containerization keywords"],
    "explanation": "Strong alignment on core backend stack...",
    "open_data_source": "ESCO",
    "open_data_version": "v1.2.0",
    "ai_provider_used": "gemini"
  },
  "recommendations": [
    {
      "id": "uuid",
      "issue": "Missing Docker & containerization evidence",
      "criterion": "skills",
      "evidence": "JD requires Docker; CV mentions local Python deployment only.",
      "explanation": "ATS keyword filters prioritize explicit container tooling.",
      "suggested_improvement": "Add Docker / Compose experience in your backend project bullet points.",
      "priority": "HIGH",
      "source": "gemini"
    }
  ]
}
```
**Errors**: `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`, `409 INVALID_STATE_TRANSITION`, `422 VALIDATION_ERROR`.

### `GET /api/v1/analyses`
List analysis sessions owned by the current user (supports optional `status`, `scan_type`, `resume_id` filters).  
**Response `200 OK`**: Array of `AnalysisSession` summaries with `overall_score`.

### `GET /api/v1/analyses/{session_id}`
Fetch full analysis session, `result`, and prioritized `recommendations` (ownership enforced).  
**Response `200 OK`**: Same shape as `POST /api/v1/analyses`.

---

## 9. Admin Endpoints (`role = ADMIN` required)

All `/api/v1/admin/*` endpoints reject non-admin users with `403 AUTHORIZATION_ERROR`.

### `GET /api/v1/admin/scoring-profiles`
List all `scoring_profiles` with nested `scoring_weights`.  
**Response `200 OK`**: Array of `ScoringProfile` objects.

### `POST /api/v1/admin/scoring-profiles`
Create a new versioned scoring profile. Weights must sum to `1.0`.  
**Request Body**:
```json
{
  "name": "Junior Deep Scan v2",
  "scan_type": "DEEP_SCAN",
  "career_level": "JUNIOR",
  "description": "Increased emphasis on ESCO skills and project structure",
  "is_provisional": true,
  "activate": true,
  "weights": [
    {"criterion_key": "keywords", "criterion_label": "Keyword Match", "weight": 0.30},
    {"criterion_key": "skills", "criterion_label": "ESCO Skills", "weight": 0.35},
    {"criterion_key": "experience", "criterion_label": "Experience Relevance", "weight": 0.20},
    {"criterion_key": "structure", "criterion_label": "ATS Structure", "weight": 0.15}
  ]
}
```
**Response `201 Created`**: Created `ScoringProfile` with weights.

### `POST /api/v1/admin/scoring-profiles/{profile_id}/activate`
Activate the specified profile version and deactivate other profiles sharing its `(scan_type, career_level)`.  
**Response `200 OK`**: Activated `ScoringProfile`.

### `GET /api/v1/admin/data-sources`
List configured Open Data sources (`ESCO`, offline fallback) with `status`, `dataset_version`, `attribution_text`, and `last_checked_at`.  
**Response `200 OK`**: Array of `DataSource` objects.

### `POST /api/v1/admin/esco/sync`
Trigger taxonomy sync/health check against ESCO Open Data API (falling back safely if unreachable).  
**Response `200 OK`**: Sync summary (`synced_skills`, `synced_occupations`, `provider_status`, `last_checked_at`).

### `GET /api/v1/admin/metrics`
Return platform-wide aggregate statistics (user count, resume count, analysis counts by status & scan type, active providers).  
**Response `200 OK`**: Metrics summary JSON.
