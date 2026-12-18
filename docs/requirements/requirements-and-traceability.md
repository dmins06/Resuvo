# Resuvo (P04) — Requirements & Traceability Matrix

> **System**: Resuvo — AI-Powered ATS Resume Evaluation & Optimization System  
> **Scope**: Functional Requirements, Non-Functional Requirements, Business Rules, Use Cases, and End-to-End Traceability Matrix

---

## 1. Functional Requirements (FR-01 .. FR-14)

| ID | Title | Priority | Description |
|---|---|---|---|
| **FR-01** | Candidate Registration & Password Security | P0 | Allow new users to register with email, password, full name, and default `target_career_level` (`INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, `SENIOR`). Passwords must be hashed using PBKDF2-HMAC-SHA256 (`120,000` iterations, 16-byte random salt). |
| **FR-02** | JWT Authentication & Session Identity | P0 | Authenticate registered users via `POST /api/v1/auth/login` and issue HS256 JWT access tokens (`sub`, `role`, `email`, `iss="resuvo"`), supporting both local JWT and optional Supabase JWT verification. |
| **FR-03** | Role-Based Access Control (RBAC) & Ownership Isolation | P0 | Enforce `UserRole` (`CANDIDATE`, `ADMIN`) and resource ownership checks across all resume, job description, and analysis endpoints, complemented by database-level Row-Level Security (RLS) policies in PostgreSQL. |
| **FR-04** | Candidate Profile & Career Level Management | P1 | Enable authenticated users to view and update their profile (`full_name`, `target_career_level`) via `/api/v1/users/me`. |
| **FR-05** | Resume Upload & Multi-Format Parsing | P0 | Support uploading resumes in PDF and DOCX formats (up to `MAX_UPLOAD_SIZE = 5 MB`), extracting `raw_text`, generating structured `parsed_json`, recording `parse_warnings`, and computing SHA-256 `file_hash`. |
| **FR-06** | Resume Versioning & Storage Abstraction | P0 | Maintain immutable sequential `resume_versions` (`version_number` 1, 2, ...) linked to a parent `resumes` record (`current_version_id`), backed by swappable `StorageProvider` (`local` filesystem or `supabase` storage bucket). |
| **FR-07** | Job Description Creation & Skill Parsing | P0 | Allow candidates to create, list, inspect, and delete target `job_descriptions` with `title`, `company`, `career_level`, and `raw_text`, extracting normalized skill requirements into `parsed_json`. |
| **FR-08** | ESCO Open Data Integration & Offline Fallback | P0 | Resolve skills and occupations against the European Commission ESCO REST API (`https://ec.europa.eu/esco/api`) with automatic transparent fallback to seeded local `skills`, `occupations`, and `occupation_skills` taxonomy when offline or timed out. |
| **FR-09** | Adaptive Career-Level Scoring Profiles | P0 | Resolve the active `scoring_profiles` and `scoring_weights` tailored to `(scan_type, career_level)` so evaluation weights adapt appropriately across `INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, and `SENIOR` candidates. |
| **FR-10** | Quick Scan Deterministic ATS Evaluation | P0 | Execute `QUICK_SCAN` analyses without external LLM calls, producing deterministic `overall_score`, `keyword_match_score`, `experience_match_score`, `criterion_scores_json`, `matched_skills_json`, `missing_skills_json`, and rule-based `recommendations`. |
| **FR-11** | Deep Scan AI Semantic Analysis & Fallback | P0 | Execute `DEEP_SCAN` analyses combining deterministic scoring with Google Gemini semantic evaluation (`gemini-2.0-flash`), automatically falling back to `RuleBasedAIProvider` if `GEMINI_API_KEY` is absent or the API times out. |
| **FR-12** | Analysis Lifecycle State Machine | P0 | Govern every `analysis_sessions` record through deterministic state transitions (`PENDING -> PROCESSING -> COMPLETED`, `PENDING -> FAILED`, `PROCESSING -> FAILED`), raising `InvalidStateTransitionError` (`409`) on illegal transitions. |
| **FR-13** | Prioritized Actionable Recommendations | P1 | Persist structured `recommendations` per `analysis_results` row with `issue`, `criterion`, `evidence`, `explanation`, `suggested_improvement`, `priority` (`HIGH`, `MEDIUM`, `LOW`), and `source`. |
| **FR-14** | Admin Governance, Profile Versioning & ESCO Sync | P1 | Allow `ADMIN` users to create/version/activate `scoring_profiles` and `scoring_weights`, inspect `data_sources`, trigger ESCO taxonomy sync, and view platform audit metrics. |

---

## 2. Non-Functional Requirements (NFR-01 .. NFR-06)

| ID | Category | Target / Constraint |
|---|---|---|
| **NFR-01** | **Performance & Latency** | `QUICK_SCAN` completes deterministically in < 1.5s locally; `DEEP_SCAN` enforces `AI_TIMEOUT_SECONDS = 15.0` and `OPEN_DATA_TIMEOUT_SECONDS = 5.0` with graceful fallback so requests never hang indefinitely. |
| **NFR-02** | **Security & Privacy** | Untrusted CV/JD text is sanitized (`sanitize_untrusted_text`) and checked for prompt-injection patterns (`detect_prompt_injection`). Email addresses and phone numbers are redacted (`redact_pii`) before external AI API calls. No stack traces or secrets leak in HTTP responses. |
| **NFR-03** | **Ethical AI & Human-in-the-Loop** | Resuvo is strictly an advisory candidate optimization tool—it never performs automated hiring, rejection, or employment screening decisions. Scoring profiles carry explicit `is_provisional` transparency flags. |
| **NFR-04** | **Portability & Swappability** | Clean separation via `AIProvider`, `OpenDataProvider`, and `StorageProvider` adapters allows running fully offline (`SQLite` + `local` storage + `rule_based` AI + `offline` taxonomy) or in cloud production (`PostgreSQL/Supabase` + `gemini` + `esco`). |
| **NFR-05** | **Reliability & Graceful Degradation** | External service outages (Gemini API failure/quota or ESCO API downtime) degrade gracefully to deterministic rule-based insights and cached/seeded taxonomy without failing user evaluations. |
| **NFR-06** | **Maintainability & Verification** | Automated model checks (`validate_diagrams.py`, `verify_schema_erd.py`, `export_openapi.py`), static linting (`ruff`), type checking (`tsc`), and automated tests (`pytest`) enforce consistency across code, schema, and docs. |

---

## 3. Business Rules (BR-01 .. BR-08)

| ID | Rule Statement | Enforcement Mechanism |
|---|---|---|
| **BR-01** | **Unique Account Email**: Every user account must have a unique lowercase-normalized email address; duplicate registration returns `409 Conflict`. | `users.email` UNIQUE constraint + `AuthService` check |
| **BR-02** | **Upload Size & Format Guard**: Uploaded resume files must not exceed `5 MB` (`5,242,880` bytes) and must be valid PDF or DOCX files with extractable text. | `ResumeService` validation + `FileParsingError` (`400`) |
| **BR-03** | **Monotonic Resume Versions**: Each upload under a resume increments `version_number` sequentially (`1, 2, ...`), preserving historical `resume_versions` and updating `resumes.current_version_id`. | `(resume_id, version_number)` UNIQUE constraint + `ResumeService` |
| **BR-04** | **Strict Resource Ownership**: A `CANDIDATE` can only read, modify, or analyze their own `resumes`, `job_descriptions`, and `analysis_sessions`. | Service-layer ownership checks (`403`/`404`) + PostgreSQL RLS (`002_rls_policies.sql`) |
| **BR-05** | **Valid State Transitions Only**: `AnalysisStatus` may only transition `PENDING -> PROCESSING`, `PENDING -> FAILED`, `PROCESSING -> COMPLETED`, or `PROCESSING -> FAILED`. Terminal states (`COMPLETED`, `FAILED`) cannot re-open. | `AnalysisStateMachine` raising `InvalidStateTransitionError` (`409`) |
| **BR-06** | **Single Active Scoring Profile per `(scan_type, career_level)`**: Activating a `ScoringProfile` version deactivates prior versions for the same `(scan_type, career_level)` pair, and scoring weights must sum to `1.0` (within floating-point tolerance). | `AdminService` transactional activation + weight validation (`422`) |
| **BR-07** | **PII Minimization Before AI Egress**: Direct contact identifiers (email addresses and phone numbers >= 8 digits) must be masked (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`) before sending CV text to external AI APIs. | `security.redact_pii()` invoked prior to `AIProvider` call |
| **BR-08** | **Standardized Error Envelope**: All non-2xx API responses must conform to `{"error": {"code", "message", "details"}}`. | Global FastAPI exception handlers in `backend/app/core/errors.py` |

---

## 4. Use Cases (UC-01 .. UC-12)

| UC ID | Use Case Name | Primary Actor | Preconditions | Main Flow Summary |
|---|---|---|---|---|
| **UC-01** | Register Candidate Account | Candidate | Unauthenticated | Submit email, password, full name, and target career level -> validate -> hash password -> persist `users` -> return profile + token/confirmation. |
| **UC-02** | Login & Manage Profile | Candidate / Admin | Registered account | Authenticate with email/password -> receive JWT -> inspect/update `full_name` and `target_career_level`. |
| **UC-03** | Upload Resume (PDF/DOCX) | Candidate | Authenticated | Upload PDF/DOCX file -> validate size/MIME -> save to storage -> extract & sanitize text -> create `resumes` and `resume_versions` v1. |
| **UC-04** | Manage Resume Versions | Candidate | Authenticated, owns Resume | Upload new file to existing resume (creates v2, v3...) or inspect/delete resume and version history. |
| **UC-05** | Create & Parse Job Description | Candidate | Authenticated | Submit JD title, company, career level, and raw text -> extract skills via ESCO/offline taxonomy -> persist `job_descriptions`. |
| **UC-06** | Run Quick Scan Analysis | Candidate | Owns ResumeVersion & JD | Select resume version, JD, career level, and `QUICK_SCAN` -> state machine `PENDING -> PROCESSING -> COMPLETED` -> deterministic scoring + rule recommendations. |
| **UC-07** | Run Deep Scan AI Analysis | Candidate | Owns ResumeVersion & JD | Select `DEEP_SCAN` -> deterministic scoring -> sanitize & redact PII -> invoke Gemini (or rule-based fallback) -> persist enriched `analysis_results` & `recommendations`. |
| **UC-08** | View Score Breakdown & Gaps | Candidate | Analysis `COMPLETED` | Inspect `overall_score`, criterion breakdown, `matched_skills_json`, `missing_skills_json`, strengths, and issues. |
| **UC-09** | Review Prioritized Recommendations | Candidate | Analysis `COMPLETED` | Filter/read `HIGH`, `MEDIUM`, `LOW` recommendations with concrete evidence and suggested CV improvements. |
| **UC-10** | Manage Scoring Profiles & Weights | Admin | Authenticated as `ADMIN` | Create new versioned `scoring_profiles` with `scoring_weights` summing to `1.0`, or activate an existing profile version. |
| **UC-11** | Trigger ESCO Taxonomy Sync | Admin | Authenticated as `ADMIN` | Inspect `data_sources` status and trigger synchronization against ESCO REST API (with offline resilience) updating `skills` and `occupations`. |
| **UC-12** | View Platform Audit & Metrics | Admin | Authenticated as `ADMIN` | View aggregate counts of users, resumes, analyses by status/scan type, active AI/Open Data provider health, and recent audit activity. |

---

## 5. End-to-End Traceability Matrix

> **Verification Legend**:  
> - **Automated**: Executed via `pytest`, `ruff`, `tsc`/`vite build`, or `scripts/*.py` in CI and local verification.  
> - **Manual**: Verified through interactive UI walkthrough, visual diagram rendering, or live external API exploratory checks.

| Req ID | Use Case | Diagram(s) | Source Module(s) | API Endpoint(s) | DB Entity / Table(s) | Verification Type & Test Reference |
|---|---|---|---|---|---|---|
| **FR-01** | UC-01 | `01-bfd`, `04-dfd-level-1`, `05-use-case`, `10-erd` | `core/security.py`, `modules/auth/` | `POST /api/v1/auth/register` | `users` | **Automated**: `pytest` auth registration & PBKDF2 hashing unit/integration tests |
| **FR-02** | UC-02 | `02-context`, `04-dfd-level-1`, `05-use-case`, `11-architecture` | `core/security.py`, `modules/auth/` | `POST /api/v1/auth/login`, `GET /api/v1/auth/me` | `users` | **Automated**: `pytest` JWT issue/decode & expiry tests |
| **FR-03** | UC-01..UC-12 | `01-bfd`, `11-architecture`, `12-component` | `modules/auth/dependencies.py`, `database/migrations/002_rls_policies.sql` | All protected `/api/v1/*` routes | `users`, `resumes`, `job_descriptions`, `analysis_sessions` | **Automated**: `pytest` RBAC & cross-user isolation security tests |
| **FR-04** | UC-02 | `01-bfd`, `05-use-case`, `08-class` | `modules/users/` | `GET /api/v1/users/me`, `PATCH /api/v1/users/me` | `users` | **Automated**: `pytest` user profile read/update integration tests |
| **FR-05** | UC-03 | `03-dfd-level-0`, `04-dfd-level-1`, `06-activity` | `modules/resumes/parser.py`, `core/security.py` | `POST /api/v1/resumes` | `resumes`, `resume_versions` | **Automated**: `pytest` PDF/DOCX extraction, oversize rejection & corrupt file tests |
| **FR-06** | UC-03, UC-04 | `08-class`, `10-erd`, `12-component` | `modules/resumes/`, `infrastructure/storage/` | `POST /api/v1/resumes/{id}/versions`, `GET /api/v1/resumes` | `resumes`, `resume_versions` | **Automated**: `pytest` version increment & storage adapter unit/integration tests |
| **FR-07** | UC-05 | `04-dfd-level-1`, `05-use-case`, `10-erd` | `modules/jobs/` | `POST /api/v1/jobs`, `GET /api/v1/jobs`, `DELETE /api/v1/jobs/{id}` | `job_descriptions` | **Automated**: `pytest` JD CRUD & skill extraction tests |
| **FR-08** | UC-05, UC-11 | `02-context`, `07-sequence`, `11-architecture`, `12-component` | `infrastructure/open_data/` | `GET /api/v1/admin/data-sources`, `POST /api/v1/admin/esco/sync` | `skills`, `occupations`, `occupation_skills`, `data_sources` | **Automated**: `pytest` mocked ESCO + offline fallback tests; **Manual**: Live ESCO API 200 OK smoke check |
| **FR-09** | UC-06, UC-10 | `06-activity`, `08-class`, `10-erd` | `domain/scoring/`, `modules/admin/` | `GET /api/v1/admin/scoring-profiles` | `scoring_profiles`, `scoring_weights` | **Automated**: `pytest` adaptive weight resolution across all 5 `CareerLevel` values |
| **FR-10** | UC-06, UC-08 | `06-activity`, `07-sequence`, `08-class` | `domain/scoring/`, `modules/analyses/` | `POST /api/v1/analyses` (`QUICK_SCAN`), `GET /api/v1/analyses/{id}` | `analysis_sessions`, `analysis_results`, `recommendations` | **Automated**: `pytest` deterministic Quick Scan & 12-step E2E workflow |
| **FR-11** | UC-07 | `06-activity`, `07-sequence`, `11-architecture` | `infrastructure/ai/`, `modules/analyses/` | `POST /api/v1/analyses` (`DEEP_SCAN`) | `analysis_sessions`, `analysis_results`, `recommendations` | **Automated**: `pytest` Deep Scan mocked Gemini + automatic RuleBased fallback tests |
| **FR-12** | UC-06, UC-07 | `08-class`, `09-state-machine` | `domain/state_machine.py` | `POST /api/v1/analyses`, `GET /api/v1/analyses/{id}` | `analysis_sessions` | **Automated**: `pytest` valid/invalid state transition tests (`PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`) |
| **FR-13** | UC-08, UC-09 | `04-dfd-level-1`, `08-class`, `10-erd` | `modules/analyses/`, `infrastructure/ai/` | `GET /api/v1/analyses/{id}` | `analysis_results`, `recommendations` | **Automated**: `pytest` recommendation priority & evidence serialization tests |
| **FR-14** | UC-10..UC-12 | `01-bfd`, `05-use-case`, `12-component` | `modules/admin/` | `/api/v1/admin/*` | `scoring_profiles`, `scoring_weights`, `data_sources` | **Automated**: `pytest` admin authorization (`403` for candidate) & profile versioning tests |
| **NFR-01** | UC-06, UC-07 | `07-sequence`, `13-deployment` | `config/settings.py`, `infrastructure/ai/`, `infrastructure/open_data/` | `POST /api/v1/analyses`, `GET /api/v1/health` | — | **Automated**: `pytest` timeout fallback tests; **Manual**: latency benchmarking under load |
| **NFR-02** | UC-03..UC-07 | `06-activity`, `07-sequence`, `11-architecture` | `core/security.py`, `core/errors.py` | All `/api/v1/*` | — | **Automated**: `pytest` prompt-injection detection, PII redaction & error envelope tests |
| **NFR-03** | UC-06..UC-10 | `01-bfd`, `02-context` | `domain/scoring/`, `docs/architecture/system-architecture.md` | `GET /api/v1/admin/scoring-profiles` | `scoring_profiles` (`is_provisional`) | **Manual**: Architecture & UX copy review confirming advisory-only framing |
| **NFR-04..06** | All | `11-architecture`, `12-component`, `13-deployment` | `scripts/*.py`, `.github/workflows/` | `GET /api/v1/health` | All 13 tables | **Automated**: `validate_diagrams.py`, `verify_schema_erd.py`, `export_openapi.py`, `ruff`, `tsc`, `vite build` |
