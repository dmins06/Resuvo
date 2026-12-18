# Resuvo (P04) — REST API Contract (`/api/v1`)

> **Base URL**: `/api/v1`  
> **Authentication**: `Authorization: Bearer <jwt_token>`  
> **Content Type**: `application/json` (except resume uploads: `multipart/form-data`)  
> **OpenAPI Source**: [openapi.json](./openapi.json)  
> **Router Registry**: [backend/app/api/v1/router.py](../../backend/app/api/v1/router.py)

---

## 1. Standardized Error Envelope & Codes

All non-2xx responses from FastAPI global exception handlers ([backend/app/core/errors.py](../../backend/app/core/errors.py)) return:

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
| `400` | `FILE_PARSING_ERROR` | Unsupported MIME type/extension, empty or oversize file, invalid PDF/DOCX signature, password-protected PDF, or corrupt file |
| `401` | `AUTHENTICATION_ERROR` | Missing/invalid Bearer JWT, inactive account, unprovisioned user, or invalid login credentials |
| `403` | `AUTHORIZATION_ERROR` | Insufficient `UserRole` (`ADMIN` required) or accessing/modifying another user's resource |
| `404` | `NOT_FOUND` | Requested user, resume, version, job description, analysis session, scoring profile, or data source does not exist |
| `409` | `CONFLICT` | Duplicate email registration or conflicting resource state |
| `409` | `INVALID_STATE_TRANSITION` | Illegal `AnalysisStatus` transition in `AnalysisStateMachine` |
| `422` | `VALIDATION_ERROR` / `REQUEST_VALIDATION_ERROR` | Pydantic request validation failure (`REQUEST_VALIDATION_ERROR`) or domain validation failure such as scoring weights not summing to `1.0` (`VALIDATION_ERROR`) |
| `500` | `INTERNAL_SERVER_ERROR` | Unhandled server exception (no stack traces, secrets, or private resume content returned) |

---

## 2. Shared Enumerations

Defined in [backend/app/core/enums.py](../../backend/app/core/enums.py):
- `UserRole`: `CANDIDATE`, `ADMIN`
- `CareerLevel`: `INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, `SENIOR`
- `ScanType`: `QUICK_SCAN`, `DEEP_SCAN`
- `AnalysisStatus`: `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`
- `RecommendationPriority`: `HIGH`, `MEDIUM`, `LOW`

---

## 3. Health Endpoints

Source: [backend/app/api/v1/health.py](../../backend/app/api/v1/health.py)

### `GET /api/v1/health`
Public liveness and readiness check.

**Auth**: None  
**Response `200 OK`** (`object`):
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
*(Returns `"status": "degraded"` and `"database": "error"` if the database connectivity check fails.)*

---

## 4. Auth Endpoints

Source: [backend/app/api/v1/auth.py](../../backend/app/api/v1/auth.py), schemas in [backend/app/modules/auth/schemas.py](../../backend/app/modules/auth/schemas.py)

### `POST /api/v1/auth/register`
Register a new `CANDIDATE` account and issue a Bearer JWT.

**Auth**: None  
**Request Body** (`RegisterRequest`):
```json
{
  "email": "candidate@example.com",
  "password": "StrongPassword123!",
  "full_name": "Alex Nguyen",
  "target_career_level": "JUNIOR"
}
```
- `email`: valid email (`EmailStr`, required)
- `password`: string (`min_length=8`, `max_length=128`, non-blank, required)
- `full_name`: string (`min_length=1`, `max_length=255`, non-blank, required)
- `target_career_level`: `CareerLevel` (optional, defaults to `"JUNIOR"`)

**Response `201 Created`** (`AuthResponse`):
```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": {
    "id": "uuid",
    "email": "candidate@example.com",
    "full_name": "Alex Nguyen",
    "role": "CANDIDATE",
    "target_career_level": "JUNIOR",
    "is_active": true,
    "created_at": "2026-12-18T00:00:00Z",
    "updated_at": "2026-12-18T00:00:00Z"
  }
}
```
**Errors**: `409 CONFLICT`, `422 REQUEST_VALIDATION_ERROR`.

### `POST /api/v1/auth/login`
Authenticate an existing user with email and password.

**Auth**: None  
**Request Body** (`LoginRequest`):
```json
{
  "email": "candidate@example.com",
  "password": "StrongPassword123!"
}
```
**Response `200 OK`** (`AuthResponse`): Same schema as `POST /api/v1/auth/register`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `422 REQUEST_VALIDATION_ERROR`.

### `POST /api/v1/auth/logout`
Stateless JWT logout confirmation endpoint.

**Auth**: None  
**Response `200 OK`** (`MessageResponse`):
```json
{
  "message": "Logged out successfully."
}
```

### `GET /api/v1/auth/me`
Return the currently authenticated user profile from the Bearer JWT.

**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`** (`UserResponse`):
```json
{
  "id": "uuid",
  "email": "candidate@example.com",
  "full_name": "Alex Nguyen",
  "role": "CANDIDATE",
  "target_career_level": "JUNIOR",
  "is_active": true,
  "created_at": "2026-12-18T00:00:00Z",
  "updated_at": "2026-12-18T00:00:00Z"
}
```
**Errors**: `401 AUTHENTICATION_ERROR`.

---

## 5. Users Endpoints

Source: [backend/app/api/v1/users.py](../../backend/app/api/v1/users.py), schemas in [backend/app/modules/users/schemas.py](../../backend/app/modules/users/schemas.py) and [backend/app/modules/auth/schemas.py](../../backend/app/modules/auth/schemas.py)

### `GET /api/v1/users/me`
Fetch the authenticated user's profile.

**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`** (`UserResponse`).  
**Errors**: `401 AUTHENTICATION_ERROR`.

### `PATCH /api/v1/users/me`
Update the authenticated user's `full_name` or `target_career_level`.

**Auth**: `CANDIDATE` or `ADMIN`  
**Request Body** (`UserUpdateRequest`):
```json
{
  "full_name": "Alex Nguyen",
  "target_career_level": "MIDDLE"
}
```
- `full_name`: `string | null` (`min_length=1`, `max_length=255`, non-blank if provided)
- `target_career_level`: `CareerLevel | null`

**Response `200 OK`** (`UserResponse`).  
**Errors**: `401 AUTHENTICATION_ERROR`, `422 REQUEST_VALIDATION_ERROR`.

### `DELETE /api/v1/users/me`
Permanently delete the authenticated user's account and all stored resumes/files.

**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`** (`MessageResponse`):
```json
{
  "message": "Account and associated data permanently deleted."
}
```
**Errors**: `401 AUTHENTICATION_ERROR`.

---

## 6. Resumes Endpoints

Source: [backend/app/api/v1/resumes.py](../../backend/app/api/v1/resumes.py), schemas in [backend/app/modules/resumes/schemas.py](../../backend/app/modules/resumes/schemas.py)

### `POST /api/v1/resumes`
Upload a PDF or DOCX resume and create version 1.

**Auth**: `CANDIDATE` or `ADMIN`  
**Request**: `multipart/form-data`
- `file`: binary (`.pdf` or `.docx`, required)
- `title`: `string | null` (optional; defaults to filename stem)

**Response `201 Created`** (`ResumeResponse`):
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "title": "Backend Engineer CV",
  "current_version_id": "uuid",
  "latest_version_number": 1,
  "original_filename": "alex_cv.pdf",
  "created_at": "2026-12-18T00:00:00Z",
  "updated_at": "2026-12-18T00:00:00Z",
  "versions": [
    {
      "id": "uuid",
      "resume_id": "uuid",
      "version_number": 1,
      "original_filename": "alex_cv.pdf",
      "mime_type": "application/pdf",
      "file_size_bytes": 102400,
      "file_hash": "sha256...",
      "parse_warnings": [],
      "parsed_json": {},
      "created_at": "2026-12-18T00:00:00Z"
    }
  ]
}
```
**Errors**: `400 FILE_PARSING_ERROR`, `401 AUTHENTICATION_ERROR`, `422 REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/resumes`
List resumes owned by the authenticated user (returns `ResumeResponse[]` with `versions: null`).

**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`**: `ResumeResponse[]`.  
**Errors**: `401 AUTHENTICATION_ERROR`.

### `GET /api/v1/resumes/{resume_id}`
Retrieve a single resume and all of its ordered versions (`versions` populated).

**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: `ResumeResponse`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

### `DELETE /api/v1/resumes/{resume_id}`
Delete a resume, its versions, and stored files.

**Auth**: Owner or `ADMIN`  
**Response `204 No Content`** (empty body).  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

### `POST /api/v1/resumes/{resume_id}/versions`
Upload a new version (`version_number = N + 1`) for an existing resume.

**Auth**: Owner or `ADMIN`  
**Request**: `multipart/form-data`
- `file`: binary (`.pdf` or `.docx`, required)

**Response `201 Created`** (`ResumeVersionResponse`):
```json
{
  "id": "uuid",
  "resume_id": "uuid",
  "version_number": 2,
  "original_filename": "alex_cv_v2.pdf",
  "mime_type": "application/pdf",
  "file_size_bytes": 108544,
  "file_hash": "sha256...",
  "parse_warnings": [],
  "parsed_json": {},
  "created_at": "2026-12-18T00:00:00Z"
}
```
**Errors**: `400 FILE_PARSING_ERROR`, `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`, `422 REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/resumes/{resume_id}/versions`
List ordered versions of a resume (`version_number` ascending).

**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: `ResumeVersionResponse[]`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

### `GET /api/v1/resumes/{resume_id}/versions/{version_id}`
Retrieve a specific resume version.

**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: `ResumeVersionResponse`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

---

## 7. Job Descriptions Endpoints

Source: [backend/app/api/v1/jobs.py](../../backend/app/api/v1/jobs.py), schemas in [backend/app/modules/jobs/schemas.py](../../backend/app/modules/jobs/schemas.py)

> **Compatibility Alias**: Mounted at `/api/v1/job-descriptions` (canonical OpenAPI path) and `/api/v1/jobs` (compatibility alias hidden from OpenAPI schema via `include_in_schema=False` in [backend/app/api/v1/router.py](../../backend/app/api/v1/router.py)).

### `POST /api/v1/job-descriptions` *(alias: `POST /api/v1/jobs`)*
Create and parse a target job description.

**Auth**: `CANDIDATE` or `ADMIN`  
**Request Body** (`JobCreateRequest`):
```json
{
  "title": "Junior Backend Engineer",
  "company": "Acme Tech",
  "raw_text": "Looking for Python, FastAPI, PostgreSQL, Docker, and REST API experience...",
  "career_level": "JUNIOR"
}
```
- `title`: string (`min_length=1`, `max_length=255`, non-blank, required)
- `company`: `string | null` (`max_length=255`, optional)
- `raw_text`: string (`min_length=1`, non-blank, required)
- `career_level`: `CareerLevel` (optional, defaults to `"JUNIOR"`)

**Response `201 Created`** (`JobDescriptionResponse`):
```json
{
  "id": "uuid",
  "user_id": "uuid",
  "title": "Junior Backend Engineer",
  "company": "Acme Tech",
  "raw_text": "Looking for Python, FastAPI, PostgreSQL, Docker, and REST API experience...",
  "career_level": "JUNIOR",
  "parsed_json": {},
  "created_at": "2026-12-18T00:00:00Z"
}
```
**Errors**: `401 AUTHENTICATION_ERROR`, `422 REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/job-descriptions` *(alias: `GET /api/v1/jobs`)*
List job descriptions created by the authenticated user.

**Auth**: `CANDIDATE` or `ADMIN`  
**Response `200 OK`**: `JobDescriptionResponse[]`.  
**Errors**: `401 AUTHENTICATION_ERROR`.

### `GET /api/v1/job-descriptions/{job_id}` *(alias: `GET /api/v1/jobs/{job_id}`)*
Retrieve a single job description owned by the user.

**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: `JobDescriptionResponse`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

### `DELETE /api/v1/job-descriptions/{job_id}` *(alias: `DELETE /api/v1/jobs/{job_id}`)*
Delete a job description owned by the user.

**Auth**: Owner or `ADMIN`  
**Response `204 No Content`** (empty body).  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

---

## 8. Analysis Endpoints (`QUICK_SCAN` & `DEEP_SCAN`)

Source: [backend/app/api/v1/analysis.py](../../backend/app/api/v1/analysis.py), schemas in [backend/app/modules/analysis/schemas.py](../../backend/app/modules/analysis/schemas.py)

### `POST /api/v1/analysis/quick-scan`
Run a 7-criterion Quick Scan ATS evaluation on a resume version.

**Auth**: `CANDIDATE` or `ADMIN` (must own `resume_id`)  
**Request Body** (`QuickScanRequest`):
```json
{
  "resume_id": "uuid",
  "resume_version_id": "uuid",
  "career_level": "JUNIOR"
}
```
- `resume_id`: string (required)
- `resume_version_id`: `string | null` (optional; defaults to resume's `current_version_id`)
- `career_level`: `CareerLevel | null` (optional; defaults to user's `target_career_level`)

**Response `201 Created`** (`AnalysisDetailResponse`):
```json
{
  "id": "uuid",
  "scan_type": "QUICK_SCAN",
  "career_level": "JUNIOR",
  "status": "COMPLETED",
  "resume_id": "uuid",
  "resume_title": "Backend Engineer CV",
  "resume_version_id": "uuid",
  "job_description_id": null,
  "scoring_profile_id": "uuid",
  "scoring_profile_version": 1,
  "overall_score": 78.5,
  "keyword_match_score": null,
  "semantic_similarity_score": null,
  "created_at": "2026-12-18T00:00:00Z",
  "completed_at": "2026-12-18T00:00:01Z",
  "experience_match_score": null,
  "criterion_scores": [
    {
      "key": "ats_compatibility",
      "label": "ATS Compatibility",
      "score": 85.0,
      "weight": 0.15,
      "weighted_contribution": 12.75,
      "evidence": "Standard headings and clean text extraction."
    }
  ],
  "matched_skills": ["Python", "FastAPI"],
  "missing_skills": [],
  "strengths": ["Clear section headers"],
  "issues": ["Limited quantified impact metrics"],
  "explanation": "Resume demonstrates strong technical foundation...",
  "open_data_source": "ESCO",
  "open_data_version": "v1.2.0",
  "ai_provider_used": "gemini",
  "error_message": null,
  "recommendations": [
    {
      "id": "uuid",
      "issue": "Limited quantified impact metrics",
      "criterion": "content_quality",
      "evidence": "Experience bullets lack measurable outcomes.",
      "explanation": "Quantified achievements improve recruiter and ATS relevance.",
      "suggested_improvement": "Add latency, throughput, or user-impact numbers to bullet points.",
      "priority": "HIGH",
      "source": "gemini"
    }
  ]
}
```
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`, `409 INVALID_STATE_TRANSITION`, `422 VALIDATION_ERROR` / `REQUEST_VALIDATION_ERROR`.

### `POST /api/v1/analysis/deep-scan`
Run a 5-criterion Deep Scan comparing a resume against a job description.

**Auth**: `CANDIDATE` or `ADMIN` (must own `resume_id` and `job_description_id` when supplied)  
**Request Body** (`DeepScanRequest`):
```json
{
  "resume_id": "uuid",
  "resume_version_id": "uuid",
  "job_description_id": "uuid",
  "jd_text": null,
  "jd_title": null,
  "jd_company": null,
  "career_level": "JUNIOR"
}
```
- `resume_id`: string (required)
- `resume_version_id`: `string | null` (optional)
- `job_description_id`: `string | null` (either `job_description_id` or non-empty `jd_text` is required)
- `jd_text`: `string | null` (inline JD text when `job_description_id` is omitted)
- `jd_title`: `string | null` (optional inline JD title)
- `jd_company`: `string | null` (optional inline JD company)
- `career_level`: `CareerLevel | null` (optional)

**Response `201 Created`** (`AnalysisDetailResponse`): Same schema as `POST /api/v1/analysis/quick-scan`, with `keyword_match_score`, `semantic_similarity_score`, `experience_match_score`, `job_description_id`, and `missing_skills` populated.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`, `409 INVALID_STATE_TRANSITION`, `422 VALIDATION_ERROR` / `REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/analysis`
List analysis sessions owned by the authenticated user.

**Auth**: `CANDIDATE` or `ADMIN`  
**Query Parameters** (all optional):
- `scan_type`: `ScanType` (`QUICK_SCAN` | `DEEP_SCAN`)
- `career_level`: `CareerLevel` (`INTERN` | `FRESHER` | `JUNIOR` | `MIDDLE` | `SENIOR`)
- `status`: `AnalysisStatus` (`PENDING` | `PROCESSING` | `COMPLETED` | `FAILED`)
- `resume_id`: `string`

**Response `200 OK`**: `AnalysisSummaryResponse[]` (same base fields as `AnalysisDetailResponse` without `experience_match_score`, `criterion_scores`, `matched_skills`, `missing_skills`, `strengths`, `issues`, `explanation`, `open_data_source`, `open_data_version`, `ai_provider_used`, `error_message`, `recommendations`).  
**Errors**: `401 AUTHENTICATION_ERROR`, `422 REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/analysis/{session_id}`
Retrieve a complete analysis report and its recommendations.

**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: `AnalysisDetailResponse`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

### `GET /api/v1/analysis/{session_id}/recommendations`
Retrieve prioritized recommendations for a specific analysis session.

**Auth**: Owner or `ADMIN`  
**Response `200 OK`**: `RecommendationResponse[]`.  
**Errors**: `401 AUTHENTICATION_ERROR`, `403 AUTHORIZATION_ERROR`, `404 NOT_FOUND`.

---

## 9. Admin Endpoints (`role = ADMIN` required)

Source: [backend/app/api/v1/admin.py](../../backend/app/api/v1/admin.py), schemas in [backend/app/modules/admin/schemas.py](../../backend/app/modules/admin/schemas.py) and [backend/app/modules/auth/schemas.py](../../backend/app/modules/auth/schemas.py)

All `/api/v1/admin/*` endpoints require `ADMIN` role (`401 AUTHENTICATION_ERROR` if unauthenticated, `403 AUTHORIZATION_ERROR` if not `ADMIN`).

### `GET /api/v1/admin/users`
List all registered users ordered by `created_at` descending.

**Response `200 OK`**: `UserResponse[]`.

### `PATCH /api/v1/admin/users/{user_id}`
Update a user's active status or role.

**Request Body** (`AdminUserUpdateRequest`):
```json
{
  "is_active": true,
  "role": "ADMIN"
}
```
- `is_active`: `boolean | null`
- `role`: `UserRole | null`

**Response `200 OK`**: `UserResponse`.  
**Errors**: `404 NOT_FOUND`, `422 REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/admin/scoring-profiles`
List all scoring profiles ordered by `scan_type` asc, `career_level` asc, `version` desc.

**Response `200 OK`**: `ScoringProfileResponse[]`.

### `POST /api/v1/admin/scoring-profiles`
Create a new active versioned scoring profile for `(scan_type, career_level)` and deactivate prior active versions for that pair.

**Request Body** (`ScoringProfileCreateRequest`):
```json
{
  "name": "Junior Deep Scan v2",
  "scan_type": "DEEP_SCAN",
  "career_level": "JUNIOR",
  "description": "Increased emphasis on keyword match and semantic similarity",
  "is_provisional": false,
  "weights": [
    {"criterion_key": "keyword_match", "criterion_label": "Keyword Match", "weight": 0.35, "description": null},
    {"criterion_key": "semantic_similarity", "criterion_label": "Semantic Similarity", "weight": 0.20, "description": null},
    {"criterion_key": "experience_match", "criterion_label": "Experience Match", "weight": 0.20, "description": null},
    {"criterion_key": "education_qualifications", "criterion_label": "Education & Qualifications", "weight": 0.10, "description": null},
    {"criterion_key": "ats_readiness", "criterion_label": "ATS Readiness", "weight": 0.15, "description": null}
  ]
}
```
- Weights must be non-negative (`0.0 <= weight <= 1.0`), contain no duplicate `criterion_key`, sum to `1.0` (within `1e-4` tolerance), and match the required criterion keys for the `scan_type` (`QUICK_SCAN`: `ats_compatibility`, `resume_structure`, `information_completeness`, `readability`, `skills`, `experience`, `content_quality`; `DEEP_SCAN`: `keyword_match`, `semantic_similarity`, `experience_match`, `education_qualifications`, `ats_readiness`).

**Response `201 Created`** (`ScoringProfileResponse`):
```json
{
  "id": "uuid",
  "name": "Junior Deep Scan v2",
  "scan_type": "DEEP_SCAN",
  "career_level": "JUNIOR",
  "version": 2,
  "is_active": true,
  "is_provisional": false,
  "description": "Increased emphasis on keyword match and semantic similarity",
  "created_at": "2026-12-18T00:00:00Z",
  "weights": [
    {
      "id": "uuid",
      "criterion_key": "keyword_match",
      "criterion_label": "Keyword Match",
      "weight": 0.35,
      "description": null
    }
  ]
}
```
**Errors**: `422 VALIDATION_ERROR` / `REQUEST_VALIDATION_ERROR`.

### `PATCH /api/v1/admin/scoring-profiles/{profile_id}`
Publish a new immutable scoring profile version based on an existing profile while preserving historical runs.

**Request Body** (`ScoringProfileUpdateRequest`):
```json
{
  "name": "Junior Deep Scan v3",
  "description": "Adjusted weights",
  "is_provisional": false,
  "weights": [
    {"criterion_key": "keyword_match", "criterion_label": "Keyword Match", "weight": 0.35},
    {"criterion_key": "semantic_similarity", "criterion_label": "Semantic Similarity", "weight": 0.20},
    {"criterion_key": "experience_match", "criterion_label": "Experience Match", "weight": 0.20},
    {"criterion_key": "education_qualifications", "criterion_label": "Education & Qualifications", "weight": 0.10},
    {"criterion_key": "ats_readiness", "criterion_label": "ATS Readiness", "weight": 0.15}
  ]
}
```
- `name`: `string | null` (optional; defaults to target profile's `name`)
- `description`: `string | null` (optional; defaults to target profile's `description`)
- `is_provisional`: `boolean | null` (optional; defaults to `false`)
- `weights`: `ScoringWeightInput[]` (`min_length=1`, required)

**Response `200 OK`**: `ScoringProfileResponse`.  
**Errors**: `404 NOT_FOUND`, `422 VALIDATION_ERROR` / `REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/admin/data-sources`
List configured external open-data providers ordered by `name` ascending.

**Response `200 OK`**: `DataSourceResponse[]`:
```json
[
  {
    "id": "uuid",
    "name": "ESCO",
    "provider_type": "esco",
    "base_url": "https://ec.europa.eu/esco/api",
    "is_enabled": true,
    "status": "ACTIVE",
    "dataset_version": "v1.2.0",
    "attribution_text": "European Skills, Competences, Qualifications and Occupations (ESCO)",
    "last_checked_at": "2026-12-18T00:00:00Z"
  }
]
```

### `PATCH /api/v1/admin/data-sources/{source_id}`
Update open-data source configuration or enabled status.

**Request Body** (`DataSourceUpdateRequest`):
```json
{
  "is_enabled": true,
  "status": "ACTIVE",
  "dataset_version": "v1.2.0",
  "base_url": "https://ec.europa.eu/esco/api"
}
```
**Response `200 OK`**: `DataSourceResponse`.  
**Errors**: `404 NOT_FOUND`, `422 REQUEST_VALIDATION_ERROR`.

### `GET /api/v1/admin/system-health` *(alias: `GET /api/v1/admin/health`)*
Return platform-wide system health and aggregate metrics.

> **Compatibility Alias**: `/api/v1/admin/health` is registered as a frontend-compatible alias with `include_in_schema=False` in [backend/app/api/v1/admin.py](../../backend/app/api/v1/admin.py).

**Response `200 OK`** (`SystemHealthResponse`):
```json
{
  "status": "ok",
  "app": "Resuvo",
  "version": "1.0.0",
  "database": "connected",
  "ai_provider": "gemini",
  "open_data_provider": "esco",
  "total_users": 10,
  "total_resumes": 24,
  "total_analyses": 42,
  "active_scoring_profiles": 10
}
```
