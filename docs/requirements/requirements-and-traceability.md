# Resuvo (P04) — Requirements & Traceability Matrix

> **System**: Resuvo — AI-Powered ATS Resume Evaluation & Optimization System  
> **Scope**: Functional Requirements, Non-Functional Requirements, Business Rules, Use Cases, and End-to-End Traceability Matrix  
> **Last Synchronized**: Verified against `backend/app/`, `database/migrations/`, `docs/api/openapi.json`, and `backend/tests/`

---

## 1. Functional Requirements (FR-01 .. FR-14)

| ID | Title | Priority | Description |
|---|---|---|---|
| **FR-01** | Candidate Registration & Password Security | P0 | Allow new users to register with email, password, full name, and default `target_career_level` (`INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, `SENIOR`). Passwords must be hashed using PBKDF2-HMAC-SHA256 (`120,000` iterations, 16-byte random salt). |
| **FR-02** | JWT Authentication & Session Identity | P0 | Authenticate registered users via `POST /api/v1/auth/login` and issue HS256 JWT access tokens (`sub`, `role`, `email`, `iss="resuvo"`), supporting both local JWT and optional Supabase JWT verification. |
| **FR-03** | Role-Based Access Control (RBAC) & Ownership Isolation | P0 | Enforce `UserRole` (`CANDIDATE`, `ADMIN`) and resource ownership checks across all resume, job description, and analysis endpoints, complemented by database-level Row-Level Security (RLS) policies in PostgreSQL. |
| **FR-04** | Candidate Profile & Career Level Management | P1 | Enable authenticated users to view, update (`full_name`, `target_career_level`), and delete their profile and personal data via `/api/v1/users/me`. |
| **FR-05** | Resume Upload & Multi-Format Parsing | P0 | Support uploading resumes in PDF and DOCX formats (up to `MAX_UPLOAD_SIZE = 5 MB`), validating magic bytes/MIME, extracting `raw_text`, generating structured `parsed_json`, recording `parse_warnings` (including scanned-PDF OCR notice), and computing SHA-256 `file_hash`. |
| **FR-06** | Resume Versioning & Storage Abstraction | P0 | Maintain immutable sequential `resume_versions` (`version_number` 1, 2, ...) linked to a parent `resumes` record (`current_version_id`), backed by swappable `FileStorageProvider` (`local` filesystem or `supabase` storage bucket). |
| **FR-07** | Job Description Creation & Skill Parsing | P0 | Allow candidates to create, list, inspect, and delete target `job_descriptions` with `title`, `company`, `career_level`, and `raw_text`, extracting required/preferred skills and requirements into `parsed_json`. |
| **FR-08** | ESCO Open Data Integration & Offline Fallback | P0 | Resolve skills and occupations against the European Commission ESCO REST API (`https://ec.europa.eu/esco/api`) with bounded retries, TTL DB caching, privacy-preserving skill-token queries, and transparent fallback to local `urn:resuvo:*` fixtures (`canonical_uri=None`, `is_fallback=True`) when offline or timed out. |
| **FR-09** | Adaptive Career-Level Scoring Profiles | P0 | Resolve the active `scoring_profiles` and `scoring_weights` tailored to `(scan_type, career_level)` so evaluation weights adapt appropriately across `INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, and `SENIOR` candidates. |
| **FR-10** | Quick Scan ATS Evaluation & Recommendations | P0 | Execute `QUICK_SCAN` analyses without requiring a Job Description (`POST /api/v1/analysis/quick-scan`), producing deterministic 7-criterion scores (`overall_score`), matched skills, issues, strengths, and recommendations via `RecommendationService` (`GeminiProvider` with PII redaction, or `RuleBasedRecommendationProvider` fallback). |
| **FR-11** | Deep Scan JD Matching & AI Recommendations | P0 | Execute `DEEP_SCAN` analyses (`POST /api/v1/analysis/deep-scan`) requiring a saved or inline JD, evaluating 5 criteria (including ESCO skill match and TF-IDF cosine semantic similarity), and generating prioritized recommendations via `GeminiProvider` with automatic `RuleBasedRecommendationProvider` fallback. |
| **FR-12** | Analysis Lifecycle State Machine | P0 | Govern every `analysis_sessions` record through deterministic state transitions (`PENDING -> PROCESSING -> COMPLETED`, `PENDING -> FAILED`, `PROCESSING -> FAILED`), bounded retry (`FAILED -> PENDING` via `reset_for_retry`), and raise `InvalidStateTransitionError` (`409`) on illegal transitions. |
| **FR-13** | Prioritized Actionable Recommendations | P1 | Persist structured `recommendations` per `analysis_results` row with `issue`, `criterion`, `evidence`, `explanation`, `suggested_improvement`, `priority` (`HIGH`, `MEDIUM`, `LOW`), and `source`, accessible via `GET /api/v1/analysis/{session_id}` and `/recommendations`. |
| **FR-14** | Admin Governance, Profile Versioning & Health | P1 | Allow `ADMIN` users to manage users, publish new immutable `scoring_profiles` versions (`PATCH /api/v1/admin/scoring-profiles/{profile_id}` preserves historical profiles), configure `data_sources`, and inspect `/api/v1/admin/system-health`. |

---

## 2. Non-Functional Requirements (NFR-01 .. NFR-06)

| ID | Category | Target / Constraint |
|---|---|---|
| **NFR-01** | **Performance & Latency** | `QUICK_SCAN` and `DEEP_SCAN` complete deterministically in < 200ms locally in offline/fallback mode; live external calls enforce `AI_TIMEOUT_SECONDS = 15.0` and `OPEN_DATA_TIMEOUT_SECONDS = 5.0` (`OPEN_DATA_MAX_RETRIES = 2`) with graceful fallback. |
| **NFR-02** | **Security & Privacy** | Untrusted CV/JD text is sanitized (`sanitize_untrusted_text`) and checked for prompt-injection patterns (`detect_prompt_injection`). Email addresses and phone numbers are redacted (`redact_pii`) before external AI API calls. Demo seeding is disabled when `APP_ENV="production"`. |
| **NFR-03** | **Ethical AI & Human-in-the-Loop** | Resuvo is strictly an advisory candidate optimization tool—it never performs automated hiring or employment screening decisions. Initial scoring profiles carry `is_provisional=True`. |
| **NFR-04** | **Portability & Swappability** | Clean separation via `AIProvider`, `OpenDataProvider` (+ `OpenDataProviderRegistry`), `SemanticMatcher`, and `FileStorageProvider` adapters allows running fully offline or with cloud services. |
| **NFR-05** | **Reliability & Graceful Degradation** | External service outages (Gemini API failure/quota or ESCO API downtime) degrade gracefully to deterministic rule-based insights and labeled local taxonomy (`is_fallback=True`) without failing user evaluations. |
| **NFR-06** | **Maintainability & Verification** | Automated model checks (`generate_diagrams.py`, `validate_diagrams.py`, `verify_schema_erd.py`, `export_openapi.py`, `check_model_drift.py`), architecture fitness tests, `ruff`, `tsc`, `vite build`, and `pytest` enforce consistency across code, schema, and docs. |

---

## 3. Business Rules (BR-01 .. BR-08)

| ID | Rule Statement | Enforcement Mechanism |
|---|---|---|
| **BR-01** | **Unique Account Email**: Every user account must have a unique lowercase-normalized email address; duplicate registration returns `409 Conflict`. | `users.email` UNIQUE constraint + `AuthService` check |
| **BR-02** | **Upload Size & Format Guard**: Uploaded resume files must not exceed `5 MB` (`5,242,880` bytes) and must be valid PDF (`%PDF`) or DOCX (`PK\x03\x04`) files. | `ResumeParserService` validation + `FileParsingError` (`400`) |
| **BR-03** | **Monotonic Resume Versions**: Each upload under a resume increments `version_number` sequentially (`1, 2, ...`), preserving historical `resume_versions` and updating `resumes.current_version_id`. | `(resume_id, version_number)` UNIQUE constraint + `ResumeService` |
| **BR-04** | **Strict Resource Ownership**: A `CANDIDATE` can only read, modify, or analyze their own `resumes`, `job_descriptions`, and `analysis_sessions`. | Service-layer ownership checks (`403`/`404`) + PostgreSQL RLS (`002_rls_policies.sql`) |
| **BR-05** | **Valid State Transitions Only**: `AnalysisStatus` may only transition `PENDING -> PROCESSING`, `PENDING -> FAILED`, `PROCESSING -> COMPLETED`, or `PROCESSING -> FAILED` (plus bounded `FAILED -> PENDING` retry). | `AnalysisStateMachine` raising `InvalidStateTransitionError` (`409`) |
| **BR-06** | **Single Active Scoring Profile per `(scan_type, career_level)`**: Updating a `ScoringProfile` publishes `version + 1` and deactivates prior versions while preserving old `ScoringProfile` rows for completed analyses; weights must sum to `1.0` (±`1e-4`). | `AdminService` + `AdaptiveScoringEngine.validate_weights` (`422`) |
| **BR-07** | **PII Minimization Before AI Egress**: Direct contact identifiers (email addresses and phone numbers >= 8 digits) must be masked (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`) before sending CV text to external AI APIs; ESCO queries receive short skill tokens only. | `security.redact_pii()` + `ESCOProvider` query sanitization |
| **BR-08** | **Standardized Error Envelope**: All non-2xx API responses must conform to `{"error": {"code", "message", "details"}}`. | Global FastAPI exception handlers in `backend/app/core/errors.py` |

---

## 4. Use Cases (UC-01 .. UC-12)

| UC ID | Use Case Name | Primary Actor | Preconditions | Main Flow Summary |
|---|---|---|---|---|
| **UC-01** | Register Candidate Account | Candidate | Unauthenticated | Submit email, password, full name, and target career level -> validate -> hash password -> persist `users` -> return `AuthResponse` (`access_token`, `user`). |
| **UC-02** | Login & Manage Profile | Candidate / Admin | Registered account | Authenticate with email/password -> receive JWT -> inspect/update `full_name` and `target_career_level` or delete personal data (`/api/v1/users/me`). |
| **UC-03** | Upload Resume (PDF/DOCX) | Candidate | Authenticated | Upload PDF/DOCX file -> validate size/MIME/magic bytes -> save via `FileStorageProvider` -> extract & sanitize text -> create `resumes` and `resume_versions` v1. |
| **UC-04** | Manage Resume Versions | Candidate | Authenticated, owns Resume | Upload new file to existing resume (creates v2, v3...) or inspect/delete resume and version history. |
| **UC-05** | Create & Parse Job Description | Candidate | Authenticated | Submit JD title, company, career level, and raw text -> extract required/preferred skills -> persist `job_descriptions`. |
| **UC-06** | Run Quick Scan Analysis | Candidate | Owns ResumeVersion | Select resume version, career level -> state machine `PENDING -> PROCESSING -> COMPLETED` -> normalize CV skills -> 7-criterion scoring + `RecommendationService`. |
| **UC-07** | Run Deep Scan Analysis | Candidate | Owns ResumeVersion (+ JD) | Provide saved `job_description_id` or inline `jd_text` + career level -> normalize CV/JD skills -> 5-criterion scoring (incl. TF-IDF) + `RecommendationService`. |
| **UC-08** | View Score Breakdown & Gaps | Candidate | Analysis `COMPLETED` | Inspect `overall_score`, criterion scores/weights, `matched_skills`, `missing_skills`, strengths, issues, and provenance (`open_data_source`, `ai_provider_used`). |
| **UC-09** | Review Prioritized Recommendations | Candidate | Analysis `COMPLETED` | Filter/read `HIGH`, `MEDIUM`, `LOW` recommendations with cited evidence and suggested CV improvements. |
| **UC-10** | Manage Scoring Profiles & Weights | Admin | Authenticated as `ADMIN` | Create or publish new versioned `scoring_profiles` (`version + 1`) with `scoring_weights` summing to `1.0` while preserving historical versions. |
| **UC-11** | Manage Open Data Sources | Admin | Authenticated as `ADMIN` | Inspect and toggle `data_sources` configuration (`GET/PATCH /api/v1/admin/data-sources`). |
| **UC-12** | View System Health & Users | Admin | Authenticated as `ADMIN` | Inspect `GET /api/v1/admin/system-health` metrics and manage user status/roles (`GET/PATCH /api/v1/admin/users`). |

---

## 5. End-to-End Traceability Matrix

> **Verification Legend**:  
> - **Automated**: Executed via `pytest`, `ruff`, `tsc`/`vite build`, or `scripts/*.py` in CI and local verification.  
> - **Manual / Optional Live**: Verified through UI walkthrough, SVG inspection, or `@pytest.mark.live_esco` live network smoke test.

| Req ID | Use Case | Diagram(s) | Source Module(s) | API Endpoint(s) | DB Entity / Table(s) | Verification Type & Test Reference |
|---|---|---|---|---|---|---|
| **FR-01** | UC-01 | `01-bfd`, `04-dfd-level-1`, `uml/use-case`, `generated/erd` | `backend/app/core/security.py`, `backend/app/modules/auth/` | `POST /api/v1/auth/register` | `users` | **Automated**: `test_integration_api.py::test_auth_flow_and_user_profile_crud`, `test_architecture_fitness.py::test_production_and_disabled_demo_seed_skips_demo_users` |
| **FR-02** | UC-02 | `02-context`, `04-dfd-level-1`, `uml/use-case`, `11-architecture` | `backend/app/core/security.py`, `backend/app/modules/auth/` | `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` | `users` | **Automated**: `test_integration_api.py::test_auth_flow_and_user_profile_crud`, `test_security.py::test_unauthenticated_requests_return_401` |
| **FR-03** | UC-01..UC-12 | `01-bfd`, `11-architecture`, `uml/component` | `backend/app/modules/auth/dependencies.py`, `database/migrations/002_rls_policies.sql` | All protected `/api/v1/*` routes | `users`, `resumes`, `job_descriptions`, `analysis_sessions` | **Automated**: `test_security.py::test_cross_user_isolation_returns_403`, `test_security.py::test_candidate_cannot_access_admin_endpoints` |
| **FR-04** | UC-02 | `01-bfd`, `uml/use-case`, `uml/class` | `backend/app/modules/users/` | `GET /api/v1/users/me`, `PATCH /api/v1/users/me`, `DELETE /api/v1/users/me` | `users` | **Automated**: `test_integration_api.py::test_auth_flow_and_user_profile_crud` |
| **FR-05** | UC-03 | `03-dfd-level-0`, `04-dfd-level-1`, `uml/activity` | `backend/app/modules/parsing/parser.py`, `backend/app/core/security.py` | `POST /api/v1/resumes` | `resumes`, `resume_versions` | **Automated**: `test_unit_parsing.py`, `test_security.py::test_malicious_and_invalid_files_are_rejected`, `test_security.py::test_oversized_upload_is_rejected` |
| **FR-06** | UC-03, UC-04 | `uml/class`, `generated/erd`, `uml/component` | `backend/app/modules/resumes/`, `backend/app/infrastructure/storage/file_storage.py` | `POST /api/v1/resumes/{resume_id}/versions`, `GET /api/v1/resumes`, `DELETE /api/v1/resumes/{resume_id}` | `resumes`, `resume_versions` | **Automated**: `test_integration_api.py::test_resume_upload_pdf_docx_versioning_and_delete` |
| **FR-07** | UC-05 | `04-dfd-level-1`, `uml/use-case`, `generated/erd` | `backend/app/modules/jobs/`, `backend/app/modules/parsing/parser.py` | `POST /api/v1/job-descriptions`, `GET /api/v1/job-descriptions`, `DELETE /api/v1/job-descriptions/{job_id}` | `job_descriptions` | **Automated**: `test_unit_parsing.py::test_job_description_parser_extracts_structured_fields`, `test_integration_api.py` |
| **FR-08** | UC-05, UC-11 | `02-context`, `uml/sequence`, `11-architecture`, `uml/component` | `backend/app/modules/open_data/` (`esco_provider.py`, `registry.py`, `cache_repo.py`, `services.py`) | `POST /api/v1/analysis/quick-scan`, `POST /api/v1/analysis/deep-scan`, `GET /api/v1/admin/data-sources` | `skills`, `occupations`, `occupation_skills`, `data_sources` | **Automated**: `test_unit_open_data.py` (16 offline/mock tests), `test_integration_api.py::test_open_data_provider_failure_falls_back_to_offline`; **Optional Live**: `pytest -m live_esco` |
| **FR-09** | UC-06, UC-10 | `uml/activity`, `uml/class`, `generated/erd` | `backend/app/modules/scoring/` (`engine.py`, `strategies.py`), `backend/app/infrastructure/database/seed.py` | `GET /api/v1/admin/scoring-profiles`, `PATCH /api/v1/admin/scoring-profiles/{profile_id}` | `scoring_profiles`, `scoring_weights` | **Automated**: `test_unit_scoring.py`, `test_architecture_fitness.py::test_seeded_scoring_profiles_invariants` |
| **FR-10** | UC-06, UC-08 | `uml/activity`, `uml/sequence`, `uml/class` | `backend/app/modules/scoring/`, `backend/app/modules/analysis/service.py` | `POST /api/v1/analysis/quick-scan`, `GET /api/v1/analysis/{session_id}` | `analysis_sessions`, `analysis_results`, `recommendations` | **Automated**: `test_integration_api.py::test_quick_scan_deep_scan_and_history_filtering`, `test_e2e_workflow.py` |
| **FR-11** | UC-07 | `uml/activity`, `uml/sequence`, `11-architecture` | `backend/app/infrastructure/ai/`, `backend/app/modules/recommendations/`, `backend/app/modules/analysis/` | `POST /api/v1/analysis/deep-scan` | `analysis_sessions`, `analysis_results`, `recommendations` | **Automated**: `test_integration_api.py::test_ai_provider_failure_falls_back_to_rule_based`, `test_e2e_workflow.py` |
| **FR-12** | UC-06, UC-07 | `uml/class`, `uml/state-machine` | `backend/app/modules/analysis/state_machine.py` | `POST /api/v1/analysis/quick-scan`, `POST /api/v1/analysis/deep-scan`, `GET /api/v1/analysis/{session_id}` | `analysis_sessions` | **Automated**: `test_unit_state_machine.py` |
| **FR-13** | UC-08, UC-09 | `04-dfd-level-1`, `uml/class`, `generated/erd` | `backend/app/modules/recommendations/`, `backend/app/infrastructure/ai/` | `GET /api/v1/analysis/{session_id}`, `GET /api/v1/analysis/{session_id}/recommendations` | `analysis_results`, `recommendations` | **Automated**: `test_integration_api.py`, `test_e2e_workflow.py` |
| **FR-14** | UC-10..UC-12 | `01-bfd`, `uml/use-case`, `uml/component` | `backend/app/modules/admin/` | `GET/PATCH /api/v1/admin/*` | `users`, `scoring_profiles`, `scoring_weights`, `data_sources` | **Automated**: `test_integration_api.py::test_admin_scoring_profiles_data_sources_and_health`, `test_e2e_workflow.py` |
| **NFR-01** | UC-06, UC-07 | `uml/sequence`, `uml/deployment` | `backend/app/config/settings.py`, `backend/app/infrastructure/ai/`, `backend/app/modules/open_data/` | `POST /api/v1/analysis/*`, `GET /api/v1/health` | — | **Automated**: `test_integration_api.py` timeout fallback + `scripts/benchmark_analysis.py` |
| **NFR-02** | UC-03..UC-07 | `uml/activity`, `uml/sequence`, `11-architecture` | `backend/app/core/security.py`, `backend/app/core/errors.py` | All `/api/v1/*` | — | **Automated**: `test_unit_parsing.py`, `test_security.py::test_prompt_injection_in_cv_is_flagged_and_does_not_inflate_score` |
| **NFR-03** | UC-06..UC-10 | `01-bfd`, `02-context` | `backend/app/modules/scoring/`, `docs/architecture/system-architecture.md` | `GET /api/v1/admin/scoring-profiles` | `scoring_profiles` (`is_provisional`) | **Automated + Manual**: `test_architecture_fitness.py`, UX & doc review |
| **NFR-04..06** | All | `11-architecture`, `uml/component`, `uml/deployment` | `scripts/*.py`, `.github/workflows/ci.yml` | `GET /api/v1/health` | All 13 tables | **Automated**: `generate_diagrams.py`, `validate_diagrams.py`, `verify_schema_erd.py`, `export_openapi.py`, `check_model_drift.py`, `test_architecture_fitness.py`, `ruff`, `tsc`, `vite build` |
