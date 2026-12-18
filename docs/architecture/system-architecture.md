# Resuvo (P04) — System Architecture

> **Project**: Resuvo — AI-Powered ATS Resume Evaluation & Optimization System  
> **Architectural Style**: Modular Monolith with 7-Layer Clean Architecture  
> **Primary Diagrams**: [11-architecture.mmd](file:///home/dmin/Resuvo/docs/diagrams/11-architecture.mmd), [12-component.mmd](file:///home/dmin/Resuvo/docs/diagrams/12-component.mmd), [13-deployment.mmd](file:///home/dmin/Resuvo/docs/diagrams/13-deployment.mmd)

---

## 1. Architectural Overview

Resuvo is designed as a **Modular Monolith** organized into **7 logical layers**. This gives the team strict separation of domain logic, external adapters, and persistence without the operational overhead of distributed microservices, while keeping module boundaries clean enough to extract services (such as an asynchronous AI worker) if scale demands it later.

### 1.1 The 7 Architectural Layers

1. **Layer 1 — Presentation Layer (`frontend/`)**:  
   Vite + React + TypeScript + Tailwind CSS Single-Page Application (SPA). Consumes `/api/v1` via a typed fetch client, enforces client-side route guards (`CANDIDATE` vs `ADMIN`), and visualizes score gauges, skill gap matrices, resume version diffs, and admin weight configuration.
2. **Layer 2 — API & Transport Layer (`backend/app/api/`, `backend/app/main.py`, `backend/app/core/errors.py`)**:  
   FastAPI routers grouped by feature domain (`auth`, `users`, `resumes`, `jobs`, `analyses`, `admin`, `health`), Pydantic v2 request/response DTOs, CORS middleware, and global exception handlers producing the uniform `{"error": {"code", "message", "details"}}` envelope.
3. **Layer 3 — Application / Use-Case Layer (Module Services)**:  
   Orchestrates transactional workflows (`AuthService`, `ResumeService`, `JobService`, `AnalysisService`, `AdminService`), coordinates ownership checks, invokes domain strategies, and manages unit-of-work commits.
4. **Layer 4 — Domain Layer (`backend/app/core/enums.py`, Domain Entities, State Machine & Scoring)**:  
   Pure, framework-agnostic business logic:
   - Shared enums (`UserRole`, `CareerLevel`, `ScanType`, `AnalysisStatus`, `RecommendationPriority`)
   - `AnalysisStateMachine` enforcing `PENDING -> PROCESSING -> COMPLETED`, `PENDING -> FAILED`, and `PROCESSING -> FAILED`
   - `AdaptiveScoringEngine` calculating weighted ATS sub-scores independent of HTTP or SQLAlchemy
5. **Layer 5 — AI & NLP Layer (`AIProvider` Adapters)**:  
   Handles prompt-injection detection, control-character sanitization, PII redaction (`redact_pii`), and semantic insight generation via `GeminiAIProvider` or deterministic `RuleBasedAIProvider`.
6. **Layer 6 — Open Data Integration Layer (`OpenDataProvider` Adapters)**:  
   Normalizes occupational and skill taxonomies via `ESCOOpenDataProvider` (REST API) or `OfflineTaxonomyProvider` (database/seed fallback).
7. **Layer 7 — Infrastructure & Persistence Layer**:  
   SQLAlchemy ORM models (`backend/app/infrastructure/database/models.py`), repository implementations, PostgreSQL RLS policies (`002_rls_policies.sql`), `StorageProvider` (`local` / `supabase`), and cryptographic security helpers (`PBKDF2-HMAC-SHA256`, `PyJWT`).

---

## 2. Core Design Patterns

| Pattern | Where Applied | Purpose & Benefit |
|---|---|---|
| **Strategy Pattern** | `ScoringStrategy` / `AdaptiveScoringEngine` | Swaps or parameterizes evaluation criteria and weights dynamically by `ScanType` (`QUICK_SCAN` vs `DEEP_SCAN`) and `CareerLevel` (`INTERN`..`SENIOR`). |
| **Adapter Pattern** | `AIProvider`, `OpenDataProvider`, `StorageProvider` | Isolates third-party SDKs/APIs (Google Gemini, ESCO REST API, Supabase Storage) behind stable internal interfaces with local/offline counterparts. |
| **Repository Pattern** | SQLAlchemy Repositories per aggregate | Decouples application services from raw ORM queries, enabling deterministic SQLite in-memory tests and PostgreSQL production execution. |
| **Dependency Injection (DI)** | FastAPI `Depends(...)` + `Settings` (`backend/app/config/settings.py`) | Wires active providers (`AI_PROVIDER`, `OPEN_DATA_PROVIDER`, `STORAGE_PROVIDER`, `AUTH_PROVIDER`) from environment configuration without code edits. |
| **State Machine Pattern** | `AnalysisStateMachine` ([09-state-machine.mmd](file:///home/dmin/Resuvo/docs/diagrams/09-state-machine.mmd)) | Guarantees monotonic, auditable lifecycle transitions for `analysis_sessions` and prevents duplicate execution or terminal-state mutation. |

---

## 3. Adaptive & Evolutionary Architecture

Resuvo explicitly avoids static, hard-coded ATS heuristics that unfairly penalize early-career candidates or lock the platform to a single vendor:

1. **Career-Level Adaptive Weights**:  
   `scoring_weights` vary by `CareerLevel` (`INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, `SENIOR`). For example, `INTERN` and `FRESHER` profiles emphasize foundational skills, education/projects, and formatting clarity, whereas `SENIOR` profiles place higher weight on quantified impact, domain depth, and leadership experience.
2. **Scoring Profile Versioning (`scoring_profiles`)**:  
   Every scoring configuration has a `(scan_type, career_level, version)` tuple, `is_active` toggle, and `is_provisional` flag. Historical `analysis_sessions` retain a foreign key `scoring_profile_id` to the exact profile version used at evaluation time, ensuring reproducibility even after admins publish new weight versions.
3. **Swappable AI Providers (`AI_PROVIDER`)**:  
   Controlled via `Settings.AI_PROVIDER` (`"gemini"` | `"rule_based"`). When `"gemini"` is selected and `GEMINI_API_KEY` is configured, `DEEP_SCAN` enriches deterministic scoring with structured LLM feedback; on missing key, timeout (`AI_TIMEOUT_SECONDS = 15.0`), or API error, Resuvo automatically degrades to `RuleBasedAIProvider` and records `ai_provider_used` on `analysis_results`.
4. **Swappable Open Data Providers (`OPEN_DATA_PROVIDER`)**:  
   Controlled via `Settings.OPEN_DATA_PROVIDER` (`"esco"` | `"offline"`). Live queries against `ESCO_API_BASE_URL` are cached into local `skills` and `occupations` tables and seamlessly fall back to offline seeded taxonomy when external connectivity is unavailable.

---

## 4. ESCO Open Data Attribution & Licensing Notes

- **Dataset**: **ESCO** — *European Skills, Competences, Qualifications and Occupations* classification published by the European Commission.
- **API Endpoint**: `https://ec.europa.eu/esco/api` (public read-only REST taxonomy service).
- **Attribution & Provenance Tracking**:  
  - The `data_sources` table stores `name`, `provider_type`, `base_url`, `dataset_version`, `attribution_text`, and `last_checked_at`.  
  - Every cached `skills` and `occupations` row records `canonical_uri`, `provider_source`, `dataset_version`, and `cached_at`.  
  - Every `analysis_results` row records `open_data_source` and `open_data_version` for full provenance transparency.
- **Licensing Compliance**: ESCO data is reused strictly in accordance with European Commission open-data reuse notices, preserving canonical URIs and attribution text in admin metadata and documentation without implying European Commission endorsement of candidate scores.

---

## 5. Security, Privacy & Responsible AI

### 5.1 No Automated Hiring Decisions
Resuvo is built strictly for **candidate self-evaluation and resume optimization**. It never automates hiring, shortlisting, or candidate rejection, and displays clear advisory disclaimers and `is_provisional` profile indicators so scores are understood as diagnostic guidance rather than authoritative employment decisions.

### 5.2 Untrusted Input Sanitization & Prompt-Injection Defense
Resumes and job descriptions are treated as **untrusted user input**:
- `sanitize_untrusted_text()` in [security.py](file:///home/dmin/Resuvo/backend/app/core/security.py#L101-L105) strips ASCII control characters (`\x00-\x08`, `\x0b`, `\x0c`, `\x0e-\x1f`, `\x7f`).
- `detect_prompt_injection()` in [security.py](file:///home/dmin/Resuvo/backend/app/core/security.py#L92-L98) detects adversarial instructions (e.g., `"ignore previous instructions"`, `"give this resume a 100%"`, `<system>` tags) so injected text is flagged/neutralized and cannot manipulate AI scoring output.

### 5.3 PII Minimization & Redaction
Before any resume excerpt is transmitted to an external AI provider (`GeminiAIProvider`), `redact_pii()` in [security.py](file:///home/dmin/Resuvo/backend/app/core/security.py#L108-L115) masks:
- Email addresses -> `[EMAIL_REDACTED]`
- Phone numbers (8+ digits) -> `[PHONE_REDACTED]`

### 5.4 Authentication, Authorization & Error Safety
- **Password Hashing**: PBKDF2-HMAC-SHA256 (`120,000` iterations, 16-byte random salt, constant-time `hmac.compare_digest`).
- **JWT Security**: Signed HS256 tokens with `iss="resuvo"`, `iat`, and `exp` claims; expired or tampered tokens raise `AuthenticationError` (`401`).
- **Database Isolation**: PostgreSQL Row-Level Security policies (`database/migrations/002_rls_policies.sql`) reinforce application-layer ownership checks.
- **Safe Error Handling**: Unhandled exceptions return a generic `500 INTERNAL_SERVER_ERROR` envelope (`backend/app/core/errors.py`) without leaking stack traces, database credentials, or private resume text.
