# Resuvo (P04) — AI-Powered ATS Resume Evaluation & Optimization System

**Vietnamese Title**: *Hệ thống đánh giá và tối ưu CV bằng AI theo tiêu chí ATS*  
**University**: University of Transport Ho Chi Minh City (UTH)  
**Subject**: Information Systems Analysis and Design  
**Project ID**: P04 | **Academic Team Size**: 6

Resuvo is an intelligent full-stack resume evaluation and optimization platform designed to help candidates assess ATS compatibility, benchmark resumes against specific job descriptions (JDs), normalize skills using open occupational data (ESCO), and receive evidence-based improvement recommendations across five career levels (`INTERN`, `FRESHER`, `JUNIOR`, `MIDDLE`, `SENIOR`).

> **Scope & Ethics Statement**: Resuvo is a candidate self-improvement tool. It does **not** perform automated hiring decisions, does **not** claim to replicate any proprietary commercial ATS algorithm, and never fabricates candidate skills, experience, or certifications.

---

## 1. Key Features

- **Authentication & Role-Based Access Control (RBAC)**: JWT-based registration, login, logout, personal data deletion, and strict server-side ownership & `CANDIDATE` / `ADMIN` isolation (with Supabase Auth/Storage adapter support).
- **Resume Parsing & Versioning**: Upload PDF and DOCX resumes with MIME/magic-byte validation, file-size limits, encrypted/corrupt/empty detection, scanned-PDF OCR limitation warnings, prompt-injection sanitization, structured extraction (`ParsedResume`), and multi-version history (`v1`, `v2`, ...).
- **Quick Scan (CV-only Evaluation)**: Evaluates resumes across **7 measurable criteria** (`ats_compatibility`, `resume_structure`, `information_completeness`, `readability`, `skills`, `experience`, `content_quality`) weighted by the active career-level profile.
- **Deep Scan (CV vs Job Description)**: Compares resume content against a structured JD across **5 measurable criteria** (`keyword_match`, `semantic_similarity`, `experience_match`, `education_qualifications`, `ats_readiness`) using TF-IDF cosine similarity and ESCO skill normalization.
- **Adaptive ATS Scoring Engine**: Deterministic weighted formula `Final Score = SUM(Criterion Score × Normalized Weight)` across 5 career levels × 2 scan modes, with admin-configurable **immutable profile versioning** (updating a profile publishes `version + 1` while preserving historical analyses verbatim).
- **Open Data Integration (ESCO)**: Live integration with the European Commission **ESCO API** (`https://ec.europa.eu/esco/api`) with relevance filtering, DB skill caching, occupation mapping, timeout handling, and transparent `esco_offline_fallback` labeling when offline or unreachable.
- **AI Recommendations + Deterministic Fallback**: Provider-independent `AIProvider` supporting Google Gemini (with PII redaction and untrusted-input isolation) and an automatic deterministic `RuleBasedRecommendationProvider` (`rule_based_fallback`) when credentials are missing or API errors occur.
- **Admin Console**: User management, live weight-sum-validated Scoring Profile Editor, Open Data Source configuration, and System Health dashboard.
- **Model Automation**: 13 Diagram-as-Code Mermaid specifications, automated diagram validation, OpenAPI JSON export, SQL/ORM/ERD parity verification, and requirements traceability.

---

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript 5.8, Vite 6, Tailwind CSS v4, React Router v7, TanStack Query v5, Recharts, Lucide Icons |
| **Backend** | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, PyJWT, HTTPX, scikit-learn (TF-IDF), pypdf, python-docx |
| **Database & Storage** | PostgreSQL / Supabase (DDL + RLS migrations), SQLite (zero-config local demo), Local & Supabase Storage providers |
| **AI & Open Data** | Google Gemini REST API (`AIProvider`), Rule-based deterministic fallback, ESCO REST API (`OpenDataProvider`) + offline fixture |
| **QA & DevOps** | Pytest, Ruff, Docker & Docker Compose, GitHub Actions CI |

---

## 3. System Architecture

Resuvo implements a **Modular Monolith** combined with a **7-Layer Architecture**:

```text
React Frontend (Presentation)
  └─▶ FastAPI REST API (/api/v1)
        └─▶ Application Services (Auth, Users, Resumes, Jobs, Analysis, Admin)
              └─▶ Domain Modules (Parsing, Adaptive Scoring, Recommendations, Open Data)
                    └─▶ Infrastructure (SQLAlchemy DB, Storage Provider, AI Provider)
                          └─▶ Persistence & External Systems (PostgreSQL/SQLite, Local/Supabase Storage, Gemini, ESCO)
```

Key design patterns:
- **Strategy Pattern**: `QuickScanStrategy` and `DeepScanStrategy` under `AdaptiveScoringEngine`.
- **Adapter Pattern**: `AIProvider` (`GeminiProvider`, `RuleBasedRecommendationProvider`), `OpenDataProvider` (`ESCOProvider`), `SemanticMatcher` (`TfidfSemanticMatcher`), `FileStorageProvider` (`LocalFileStorage`, `SupabaseStorageProvider`).
- **State Machine**: `AnalysisStateMachine` enforcing `PENDING -> PROCESSING -> COMPLETED | FAILED` and `PENDING -> FAILED` with bounded retries.

See [docs/architecture/system-architecture.md](docs/architecture/system-architecture.md) for full details.

---

## 4. Repository Structure

```text
resuvo/
├── backend/
│   ├── app/
│   │   ├── api/v1/              # FastAPI REST routers (/auth, /users, /resumes, /job-descriptions, /analysis, /admin, /health)
│   │   ├── config/              # Pydantic Settings
│   │   ├── core/                # Shared enums, errors, PBKDF2/JWT/sanitization security helpers
│   │   ├── infrastructure/      # DB models/session/seed, file storage, Gemini & rule-based AI providers
│   │   └── modules/             # auth, users, resumes, parsing, jobs, scoring, open_data, recommendations, analysis, admin
│   ├── tests/                   # Unit, integration, security, and 12-step E2E pytest suites (58 tests)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # RouteGuards, ResumeSelector
│   │   ├── hooks/               # useAuth, useTheme
│   │   ├── layouts/             # Responsive SaaS AppLayout
│   │   ├── pages/               # Landing, Login, Register, Dashboard, Resumes, QuickScan, DeepScan, Results, History, Settings, Admin/*
│   │   ├── services/api.ts      # Typed fetch client
│   │   └── types/api.ts         # Shared TypeScript API contracts
│   ├── Dockerfile
│   └── package.json
├── database/
│   ├── migrations/              # 001_initial_schema.sql (13 tables), 002_rls_policies.sql
│   └── seeds/                   # 001_default_scoring_profiles.sql
├── docs/
│   ├── diagrams/                # 13 Mermaid Diagram-as-Code files (01-bfd.mmd .. 13-deployment.mmd)
│   ├── requirements/            # FR, NFR, BR, Use Cases & Traceability Matrix
│   ├── architecture/            # System Architecture & Adaptive Scoring documentation
│   ├── api/                     # REST API Contract & exported openapi.json
│   └── testing/                 # Test Plan
├── scripts/                     # validate_diagrams.py, verify_schema_erd.py, export_openapi.py
├── .github/workflows/ci.yml     # Automated backend, frontend, diagram, ERD & OpenAPI CI
├── docker-compose.yml
├── .env.example
└── IMPLEMENTATION_STATUS.md
```

---

## 5. Database Design

The schema comprises **13 relational tables** defined in [database/migrations/001_initial_schema.sql](database/migrations/001_initial_schema.sql), protected by Supabase/PostgreSQL RLS policies in [database/migrations/002_rls_policies.sql](database/migrations/002_rls_policies.sql), and mirrored by SQLAlchemy 2.0 ORM models in [backend/app/infrastructure/database/models.py](backend/app/infrastructure/database/models.py):

- **Identity & Content**: `users`, `resumes`, `resume_versions`, `job_descriptions`
- **Adaptive Scoring & Analysis**: `scoring_profiles`, `scoring_weights`, `analysis_sessions`, `analysis_results`, `recommendations`
- **Open Data & Provenance**: `skills`, `occupations`, `occupation_skills`, `data_sources`

---

## 6. Installation & Environment Configuration

### Prerequisites
- Python `3.13+`
- Node.js `20+` (verified on `v24.18.0`) & `npm`

### Environment Variables
1. Copy `.env.example` to `.env` for backend configuration (zero-config local demo works out of the box with SQLite and deterministic fallbacks — no API keys required to start).
2. Keep frontend variables strictly public (`VITE_API_BASE_URL`, `VITE_APP_NAME` in `frontend/.env` if overriding defaults). Never expose `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET_KEY`, or `GEMINI_API_KEY` to `frontend/`.

---

## 7. Running Locally

### Backend Startup
```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
backend/.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000
```
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/v1/health`

### Frontend Startup
```bash
cd frontend
npm install
npm run dev
```
- Open `http://localhost:5173` (Vite proxies `/api/*` automatically to `http://127.0.0.1:8000`).

### Docker Compose Startup
```bash
docker compose up --build
```
- Starts PostgreSQL 16 (with migrations auto-loaded), FastAPI backend (`:8000`), and Nginx-served React frontend (`:5173`).

---

## 8. Running Tests & Model Automation

```bash
# Backend lint
backend/.venv/bin/ruff check backend/app backend/tests scripts

# Full automated test suite (58 unit, integration, security & 12-step E2E tests)
backend/.venv/bin/pytest -v backend/tests

# Model Automation checks
backend/.venv/bin/python scripts/validate_diagrams.py
backend/.venv/bin/python scripts/verify_schema_erd.py
backend/.venv/bin/python scripts/export_openapi.py

# Frontend typecheck & production build
cd frontend && npx tsc --noEmit && npm run build
```

---

## 9. Demonstration Workflow

When the backend starts with `SEED_DEMO_DATA=true` (enabled by default), two demo accounts are seeded idempotently:
- **Candidate**: `candidate@resuvo.demo` / `ResuvoDemo123!`
- **Administrator**: `admin@resuvo.demo` / `ResuvoAdmin123!`

1. Open `http://localhost:5173` and log in as **Candidate** (or register a new account).
2. Navigate to **My Resumes** and upload a PDF or DOCX CV; inspect parsed sections and upload a second version (`v2`).
3. Run a **Quick Scan** choosing any of the 5 career levels (`INTERN`..`SENIOR`) and review the 7-criterion breakdown and recommendations.
4. Run a **Deep Scan** by pasting a Job Description and inspect keyword match, TF-IDF semantic similarity, ESCO-normalized matched/missing skills, and evidence-based recommendations.
5. View **History** to verify both scans are recorded.
6. Log in as **Administrator**, open **Scoring Profiles**, adjust weights (sum = `1.00`), and save to publish `version 2`.
7. Run a new Quick Scan as Candidate to confirm `v2` is applied while earlier scans in History remain bound to `v1`.

---

## 10. Open Data Attribution & Known Limitations

- **Open Data Attribution**: Uses the European Skills, Competences, Qualifications and Occupations (**ESCO**) taxonomy provided by the European Commission (`https://ec.europa.eu/esco/api`). When offline or for niche developer tooling outside ESCO, Resuvo transparently labels results as `esco_offline_fallback`.
- **Known Limitations**:
  - Image-only scanned PDFs are detected and flagged with an explicit warning because OCR is not bundled in the default configuration.
  - External Gemini AI recommendations require `GEMINI_API_KEY`; without it, Resuvo operates cleanly using deterministic `rule_based_fallback`.
  - Initial seeded scoring weights are marked `is_provisional=True` pending domain validation or admin customization.
