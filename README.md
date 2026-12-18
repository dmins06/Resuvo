<div align="center">

<img src="https://capsule-render.vercel.app/api?type=rect&color=111111&height=180&section=header&text=RESUVO&fontSize=68&fontColor=ffffff&fontAlignY=46&desc=AI-powered%20resume%20intelligence&descSize=17&descAlignY=72" width="100%" alt="Resuvo — AI-powered resume intelligence"/>

**Evaluate your resume. Understand your gaps. Improve with evidence.**

An adaptive, AI-assisted information system for ATS compatibility analysis and job-description matching.

[![CI](https://github.com/dmins06/Resuvo/actions/workflows/ci.yml/badge.svg)](https://github.com/dmins06/Resuvo/actions/workflows/ci.yml)
[![Project](https://img.shields.io/badge/PROJECT-P04-111111?style=flat-square)](IMPLEMENTATION_STATUS.md)
[![Architecture](https://img.shields.io/badge/ARCHITECTURE-MODULAR%20MONOLITH-111111?style=flat-square)](docs/architecture/system-architecture.md)

[Overview](#overview) · [System Workflow](#system-workflow) · [Architecture](#system-architecture) · [Technology Stack](#technology-stack) · [Getting Started](#getting-started) · [Documentation](#documentation)

</div>

---

## Overview

**Resuvo** is a candidate-facing resume evaluation and optimization platform developed for the Information Systems Analysis and Design course at the University of Transport Ho Chi Minh City (UTH).

The system transforms PDF/DOCX resumes and job descriptions (JDs) into structured information, assesses them using career-level-specific scoring profiles, integrates occupational skill data, and produces actionable recommendations. Candidates can revise and re-upload resumes while retaining earlier evaluation records.

| Project information | Description |
| :--- | :--- |
| Vietnamese title | Hệ thống đánh giá và tối ưu CV bằng AI theo tiêu chí ATS |
| Institution | University of Transport Ho Chi Minh City (UTH) |
| Academic team | 6 members |
| System type | AI-assisted information system |
| Primary design principles | Model Automation · Open Data Integration · Adaptive / Evolutionary Architecture |

> Resuvo is a self-improvement tool for candidates, not an automated hiring system. Its scores do not reproduce proprietary ATS algorithms or guarantee shortlisting. Default scoring profiles are provisional configurations.

## Core Features

<table>
<tr>
<td width="50%" valign="top">

### Quick Scan

Evaluate a resume without providing a JD. Review seven criteria covering ATS readiness, structure, completeness, readability, skills, experience and content quality.

</td>
<td width="50%" valign="top">

### Deep Scan

Compare a resume with a target JD using keyword overlap, normalized skills, TF-IDF cosine similarity, experience alignment and qualification matching.

</td>
</tr>
<tr>
<td valign="top">

### Adaptive ATS Scoring

Choose Intern, Fresher, Junior, Middle or Senior. Each scan type and career level has a configurable, versioned evaluation profile.

</td>
<td valign="top">

### AI Recommendations

Receive evidence-linked improvement suggestions through the Gemini provider, with deterministic rule-based recommendations when AI is unavailable.

</td>
</tr>
<tr>
<td valign="top">

### Resume & Analysis Management

Upload PDF/DOCX files, manage resume versions, retrieve historical analyses, and compare evaluations using stored scoring-profile versions.

</td>
<td valign="top">

### Administration & Governance

Manage user accounts, scoring profiles, weight configurations, data-source settings, and system health through role-protected APIs.

</td>
</tr>
</table>

## System Workflow

### 1. System Boundary — Context Diagram

Four principal actors exchange information with Resuvo: the candidate, administrator, external AI service and open data provider. Persistence and file storage support the internal processes.

![Resuvo System Context Diagram](docs/diagrams/generated/02-context.svg)

### 2. End-to-End Business Process (UML Activity)

Quick Scan and Deep Scan share the same ingestion, skill normalization, scoring, recommendation and persistence pipeline. Only Deep Scan requires a job description (`job_description_id` or inline `jd_text`); both modes support AI-powered recommendations with deterministic rule-based fallback.

![Resuvo UML Activity Diagram](docs/diagrams/generated/uml-activity.svg)

### 3. Evaluation Sequence (UML Sequence)

![Resuvo UML Sequence Diagram](docs/diagrams/generated/uml-sequence.svg)

### 4. Information System Data Flow — Functional Decomposition

| Process | Inputs | Processing | Information output |
| :--- | :--- | :--- | :--- |
| 1.0 Identity & access | Credentials, profile | Authentication, role and ownership checks | Identity/session information |
| 2.0 Resume ingestion | PDF/DOCX, resume ID | Validation, text extraction, structured parsing | Stored resume version |
| 3.0 Job & skill resolution | CV skills, optional JD | JD parsing, ESCO lookup, normalization and TTL cache | Normalized skills with provenance |
| 4.0 Adaptive evaluation | Parsed resume, optional JD, career level, active profile | Deterministic scoring by scan mode | Criterion scores and total |
| 5.0 Recommendations & reporting | Scores, evidence, skill gaps | Gemini AI (PII-redacted) or rule-based fallback | Analysis report and history |
| 6.0 Administration | User settings, weights, source configuration | Authorized management, profile versioning, health monitoring | Updated profiles and operational metrics |

Full models: [BFD](docs/diagrams/01-bfd.mmd) · [Context](docs/diagrams/02-context.mmd) · [DFD Level 0](docs/diagrams/03-dfd-level-0.mmd) · [DFD Level 1](docs/diagrams/04-dfd-level-1.mmd) · [UML Use Case (PlantUML)](docs/diagrams/uml/use-case.puml) · [UML Activity (PlantUML)](docs/diagrams/uml/activity.puml) · [UML Sequence (PlantUML)](docs/diagrams/uml/sequence.puml)

## System Architecture

Resuvo follows a **Modular Monolith** with seven logical layers. Domain scoring remains isolated from HTTP transport, persistence, and external service providers (enforced by automated AST fitness tests in [test_architecture_fitness.py](backend/tests/test_architecture_fitness.py)).

![Resuvo System Architecture Diagram](docs/diagrams/generated/11-architecture.svg)

| Design pattern | Application |
| :--- | :--- |
| Strategy | Quick Scan (`QuickScanStrategy`) and Deep Scan (`DeepScanStrategy`) scoring strategies |
| Adapter | `AIProvider`, `OpenDataProvider`, `SemanticMatcher`, and `FileStorageProvider` interfaces |
| Registry / Factory | `OpenDataProviderRegistry` and `get_ai_provider()` runtime resolution |
| Dependency Injection | FastAPI dependencies and centralized Pydantic settings |
| State Machine | Validated `AnalysisStateMachine` lifecycle with bounded retry (`reset_for_retry`) |

### Module Dependency Graph (Generated from Python AST)

![Resuvo Generated Module Dependency Graph](docs/diagrams/generated/module-dependencies.svg)

### Analysis Lifecycle (UML State Machine)

![Resuvo UML State Machine Diagram](docs/diagrams/generated/uml-state-machine.svg)

See [system-architecture.md](docs/architecture/system-architecture.md), [Architecture Decision Records](docs/adr/ADR-001-modular-monolith.md), [UML Component (PlantUML)](docs/diagrams/uml/component.puml), and [UML Deployment (PlantUML)](docs/diagrams/uml/deployment.puml) for detailed architectural models.

## Adaptive ATS Scoring

The scoring engine uses versioned, career-dependent weighting rather than letting an LLM choose the final score.

$$
S = \sum_{i=1}^{n} s_i w_i,\qquad
0 \leq s_i \leq 100,\quad
\sum_{i=1}^{n}w_i=1
$$

| Career level | Evaluation emphasis |
| :--- | :--- |
| Intern | Foundational skills, academic experience, projects and resume clarity |
| Fresher | Technical skills, internship and project evidence |
| Junior | Practical skills and relevant experience |
| Middle | Experience, expertise and demonstrated impact |
| Senior | Specialized expertise, relevant experience and content quality |

**Quick Scan:** 7 weighted criteria.

**Deep Scan:** 5 weighted criteria.

Together, the five levels and two scan modes form ten default scoring profiles.

| Criterion | Quick Scan | Deep Scan |
| :--- | :---: | :---: |
| ATS compatibility / readiness | ✓ | ✓ |
| Resume structure | ✓ | |
| Information completeness | ✓ | |
| Readability | ✓ | |
| Skills presentation | ✓ | |
| Experience / experience relevance | ✓ | ✓ |
| Content quality | ✓ | |
| Keyword and skill match | | ✓ |
| Text similarity (TF-IDF cosine) | | ✓ |
| Education and qualifications | | ✓ |

Publishing a new weight configuration creates a new scoring-profile version; earlier analyses retain their original profile reference.

Default weights can be reviewed in the [seed implementation](backend/app/infrastructure/database/seed.py).

## Three Information Systems Design Principles

| Principle | Implementation in Resuvo |
| :--- | :--- |
| **Model Automation** | 13 Mermaid system/flow models + 7 PlantUML UML diagrams (`docs/diagrams/uml/*.puml`) + deterministic AST/ORM generators (`scripts/generate_diagrams.py`, `scripts/generate_erd.py`) + 15 verified SVGs (`docs/diagrams/generated/*.svg`) + deep SQL/ORM/ERD parity (13 tables, 123 columns, 14 FKs) + OpenAPI-to-`openapi-typescript` contract drift checks (`scripts/check_model_drift.py`). Hand-authored behavioral diagrams still require human review for semantic completeness. |
| **Open Data Integration** | `OpenDataProvider` abstraction + `OpenDataProviderRegistry`, live ESCO REST integration (`ESCOProvider` with bounded retries, relevance filter, skill-only query sanitization), TTL-aware DB cache (`OpenDataCacheRepository`), and labeled offline fallback using local namespace `urn:resuvo:skill:*` (`canonical_uri=None`, `is_fallback=True`) so synthetic IDs are never represented as official ESCO concepts. |
| **Adaptive / Evolutionary Architecture** | Versioned career-level scoring strategies (`QuickScanStrategy`, `DeepScanStrategy`), immutable `ScoringProfile` & `ResumeVersion` versioning, replaceable provider adapters (`AIProvider`, `OpenDataProvider`, `SemanticMatcher`, `FileStorageProvider`), 8 ADRs (`docs/adr/`), AST architecture fitness tests (`test_architecture_fitness.py`), and reproducible local load benchmarks (`scripts/benchmark_analysis.py`). |

## Technology Stack

<div align="center">

**FRONTEND DEVELOPMENT**

<img src="https://skillicons.dev/icons?i=react,typescript,vite,tailwind&theme=light" alt="React, TypeScript, Vite and Tailwind CSS"/>

React 19 · TypeScript 5.8 · Vite 6 · Tailwind CSS 4

<p>
<img src="https://img.shields.io/badge/TanStack_Query-111111?style=flat-square&logo=reactquery&logoColor=white" alt="TanStack Query"/>
<img src="https://img.shields.io/badge/React_Router-111111?style=flat-square&logo=reactrouter&logoColor=white" alt="React Router"/>
<img src="https://img.shields.io/badge/Recharts-111111?style=flat-square" alt="Recharts"/>
<img src="https://img.shields.io/badge/Lucide-111111?style=flat-square&logo=lucide&logoColor=white" alt="Lucide"/>
</p>

**BACKEND & API**

<img src="https://skillicons.dev/icons?i=python,fastapi&theme=light" alt="Python and FastAPI"/>

Python 3.13 · FastAPI · Pydantic · SQLAlchemy

<p>
<img src="https://img.shields.io/badge/Pydantic-111111?style=flat-square&logo=pydantic&logoColor=white" alt="Pydantic"/>
<img src="https://img.shields.io/badge/SQLAlchemy-111111?style=flat-square&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy"/>
<img src="https://img.shields.io/badge/OpenAPI-111111?style=flat-square&logo=openapiinitiative&logoColor=white" alt="OpenAPI"/>
<img src="https://img.shields.io/badge/JWT-111111?style=flat-square&logo=jsonwebtokens&logoColor=white" alt="JWT"/>
</p>

**AI, NLP & OPEN DATA**

<p>
<img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/scikitlearn/scikitlearn-original.svg" width="48" height="48" alt="scikit-learn"/>
<img src="https://cdn.simpleicons.org/googlegemini/4285F4" width="48" height="48" alt="Google Gemini"/>
</p>

scikit-learn · TF-IDF · Google Gemini API · ESCO taxonomy

<p>
<img src="https://img.shields.io/badge/ESCO-111111?style=flat-square" alt="ESCO open data"/>
<img src="https://img.shields.io/badge/PDF_%26_DOCX_Parsing-111111?style=flat-square" alt="PDF and DOCX parsing"/>
</p>

**DATABASE & STORAGE**

<img src="https://skillicons.dev/icons?i=postgres,sqlite,supabase&theme=light" alt="PostgreSQL, SQLite and Supabase"/>

PostgreSQL · SQLite (local mode) · Supabase adapters

<br/>

**QUALITY ASSURANCE & INFRASTRUCTURE**

<img src="https://skillicons.dev/icons?i=docker,git,github,githubactions&theme=light" alt="Docker, Git, GitHub and GitHub Actions"/>

<p>
<img src="https://img.shields.io/badge/Pytest-111111?style=flat-square&logo=pytest&logoColor=white" alt="Pytest"/>
<img src="https://img.shields.io/badge/Ruff-111111?style=flat-square&logo=ruff&logoColor=white" alt="Ruff"/>
<img src="https://img.shields.io/badge/Mermaid-111111?style=flat-square&logo=mermaid&logoColor=white" alt="Mermaid"/>
</p>

</div>

## Database Design

13 relational entities cover identity, document management, evaluation, configuration and taxonomy. The ERD below is **auto-generated directly from SQLAlchemy `Base.metadata`** and verified for 100% column, type, PK, FK, unique-constraint, and nullability parity against [001_initial_schema.sql](database/migrations/001_initial_schema.sql).

![Resuvo Auto-Generated Database ERD](docs/diagrams/generated/erd.svg)

[Generated ERD source](docs/diagrams/generated/erd.mmd) · [Conceptual ERD](docs/diagrams/10-erd.mmd) · [SQL schema](database/migrations/001_initial_schema.sql) · [Supabase RLS policies](database/migrations/002_rls_policies.sql) · [ORM models](backend/app/infrastructure/database/models.py)

## Repository Structure

```text
Resuvo/
├── backend/
│   ├── app/
│   │   ├── api/v1/           # Versioned REST endpoints
│   │   ├── config/           # Application settings
│   │   ├── core/             # Enums, errors, security helpers
│   │   ├── infrastructure/   # Database, storage, AI providers
│   │   └── modules/          # Auth, resumes, scoring, analysis, open data, admin
│   ├── tests/                # Unit, integration, security, E2E
│   └── requirements.txt
├── frontend/
│   ├── src/                  # Pages, components, hooks, API client
│   └── package.json
├── database/
│   ├── migrations/           # SQL schema and RLS definitions
│   └── seeds/                # Default scoring configuration
├── docs/
│   ├── adr/                  # Architecture Decision Records (ADR-001..008)
│   ├── api/                  # API contract & exported openapi.json
│   ├── architecture/         # System architecture specification
│   ├── audit/                # Baseline audit & final verification reports
│   ├── diagrams/             # Mermaid (.mmd), UML PlantUML (uml/*.puml) & generated SVGs (generated/)
│   ├── requirements/         # Requirements & end-to-end traceability matrix
│   └── testing/              # Test plan
├── scripts/                  # Model and API automation
├── .github/workflows/        # CI pipeline
├── .env.example
├── docker-compose.yml
├── start_dev.sh
└── IMPLEMENTATION_STATUS.md
```

## Getting Started

### Prerequisites

- Python 3.13 (the CI runtime)
- Node.js 24 and npm (the CI runtime)
- Git

The default local configuration uses SQLite and rule-based fallbacks when external services cannot be reached. A Gemini API key is optional for local evaluation.

### 1. Clone and Install

```bash
git clone https://github.com/dmins06/Resuvo.git
cd Resuvo

python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt

cd frontend
npm ci
cd ..
```

On Windows, use `backend\.venv\Scripts\python.exe` instead of `backend/.venv/bin/python`.

### 2. Run the Backend

From the repository root:

```bash
backend/.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload --port 8004
```

### 3. Run the Frontend

In a second terminal:

```bash
cd frontend
npm run dev
```

| Service | Local URL |
| :--- | :--- |
| React application | [http://localhost:5173](http://localhost:5173) |
| Swagger UI | [http://127.0.0.1:8004/docs](http://127.0.0.1:8004/docs) |
| Health check | [http://127.0.0.1:8004/api/v1/health](http://127.0.0.1:8004/api/v1/health) |

Vite proxies relative `/api` calls to port 8004 by default.

Alternatively, after installing frontend dependencies, run:

```bash
bash start_dev.sh
```

The startup script defaults to ports **8004** and **5176**.

### Environment Configuration

Use [backend/app/config/settings.py](backend/app/config/settings.py) and [.env.example](.env.example) as configuration references.

Useful optional root `.env` values for deterministic offline evaluation:

```dotenv
APP_ENV=development
SEED_DEMO_DATA=true
AI_PROVIDER=rule_based
OPEN_DATA_PROVIDER=offline
```

To use live ESCO normalization and Gemini recommendations:

```dotenv
OPEN_DATA_PROVIDER=esco
OPEN_DATA_MAX_RETRIES=2
OPEN_DATA_CACHE_TTL_SECONDS=86400
AI_PROVIDER=gemini
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=gemini-2.5-flash
```

Keep secrets in backend configuration only. Use `JWT_SECRET_KEY` for the signing key and JSON-array syntax for `ALLOWED_ORIGINS` when overriding them. Demo user seeding (`candidate@resuvo.demo`, `admin@resuvo.demo`) is automatically disabled whenever `APP_ENV=production` or `SEED_DEMO_DATA=false`. Never commit real credentials.

### Container Deployment

A [Docker Compose configuration](docker-compose.yml) defines PostgreSQL, backend and frontend containers.

PostgreSQL/Supabase deployment requires validating the database driver, migration compatibility and configuration first; the RLS migration references Supabase's `auth.uid()`.

Local SQLite mode is the recommended first-run path.

## Demonstration Workflow

1. Open the local application; register or use the local demo accounts defined in [seed.py](backend/app/infrastructure/database/seed.py).
2. Upload a synthetic PDF or DOCX resume.
3. Select a career level and run **Quick Scan**.
4. Paste a target job description and run **Deep Scan**.
5. Review criterion scores, skills gaps, evidence and recommendations.
6. Upload a revised version and check Analysis History.
7. Sign in as a local demo administrator, update a scoring profile and publish a new version.
8. Run another evaluation and verify the new profile version is used while earlier analyses retain their original reference.

> Security guard: Demo accounts (`candidate@resuvo.demo`, `admin@resuvo.demo`) are seeded only in non-production environments (`APP_ENV != "production"` and `SEED_DEMO_DATA=true`). Before public deployment, set `APP_ENV=production`, replace `JWT_SECRET_KEY` with a strong secret, and validate database/storage permissions.

## API Reference

All routes below are under `/api/v1`.

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| POST | `/auth/register`, `/auth/login` | Register and authenticate |
| GET | `/users/me` | Current user profile |
| POST | `/resumes` | Upload resume |
| GET | `/resumes`, `/resumes/{resume_id}` | Resume management |
| POST | `/resumes/{resume_id}/versions` | Add resume version |
| POST | `/job-descriptions` | Create target JD |
| POST | `/analysis/quick-scan` | CV-only evaluation |
| POST | `/analysis/deep-scan` | CV-to-JD evaluation |
| GET | `/analysis`, `/analysis/{session_id}` | History and detailed results |
| GET | `/admin/scoring-profiles` | View scoring configuration |
| PATCH | `/admin/scoring-profiles/{profile_id}` | Publish a new profile version |
| GET | `/admin/system-health` | Administrative health metrics |

[API contract](docs/api/api-contract.md) · [OpenAPI JSON](docs/api/openapi.json) · Swagger UI at `/docs`.

## Testing, Model Automation & CI

From the repository root:

```bash
# 1. Backend lint & automated test suite (offline deterministic CI + optional live ESCO)
ruff check backend/app backend/tests scripts
PYTHONPATH=backend pytest -v backend/tests -m "not live_esco"
PYTHONPATH=backend pytest -v backend/tests -m live_esco

# 2. Model Automation (code-generated diagrams, Kroki SVGs, deep ERD & OpenAPI drift)
python scripts/generate_diagrams.py          # use --no-render for offline CI
python scripts/validate_diagrams.py
python scripts/verify_schema_erd.py
python scripts/export_openapi.py
python scripts/check_model_drift.py

# 3. Reproducible local scalability benchmark
python scripts/benchmark_analysis.py

# 4. Frontend API type generation, typecheck & production build
cd frontend
npm run generate:api-types
npx tsc --noEmit
npm run build
```

[GitHub Actions CI](.github/workflows/ci.yml) runs **7 independent validation jobs** (with zero `continue-on-error` bypasses):
1. `backend-lint` (`ruff check backend/app backend/tests scripts`)
2. `backend-tests` (`pytest -v backend/tests -m "not live_esco"`)
3. `diagram-validation` (`generate_diagrams.py --no-render` + `validate_diagrams.py`)
4. `database-schema-validation` (`generate_erd.py` + `verify_schema_erd.py`)
5. `api-contract-validation` (`check_model_drift.py` across OpenAPI, ERD, and `generated-api.ts`)
6. `frontend-typecheck` (`npx tsc --noEmit`)
7. `frontend-build` (`npm run build`)

Full verification evidence and measured benchmark numbers are documented in [docs/audit/final-verification-report.md](docs/audit/final-verification-report.md).

## Documentation

| Model / document | Reference |
| :--- | :--- |
| Audit & verification reports | [Baseline Audit](docs/audit/repository-audit.md) · [Final Verification & Compliance](docs/audit/final-verification-report.md) |
| Architecture Decision Records | [ADR-001](docs/adr/ADR-001-modular-monolith.md) · [ADR-002](docs/adr/ADR-002-adaptive-scoring-strategies.md) · [ADR-003](docs/adr/ADR-003-ai-provider-abstraction.md) · [ADR-004](docs/adr/ADR-004-esco-open-data-integration.md) · [ADR-005](docs/adr/ADR-005-diagram-as-code.md) · [ADR-006](docs/adr/ADR-006-api-contract-synchronization.md) · [ADR-007](docs/adr/ADR-007-configuration-and-scoring-versioning.md) · [ADR-008](docs/adr/ADR-008-scalability-and-deployment-evolution.md) |
| Requirements, business rules and traceability | [Requirements specification](docs/requirements/requirements-and-traceability.md) |
| Business function & data flow (Mermaid) | [BFD](docs/diagrams/01-bfd.mmd) · [Context](docs/diagrams/02-context.mmd) · [DFD 0](docs/diagrams/03-dfd-level-0.mmd) · [DFD 1](docs/diagrams/04-dfd-level-1.mmd) |
| Standard UML models (PlantUML) | [Use Case](docs/diagrams/uml/use-case.puml) · [Activity](docs/diagrams/uml/activity.puml) · [Sequence](docs/diagrams/uml/sequence.puml) · [Class](docs/diagrams/uml/class.puml) · [State Machine](docs/diagrams/uml/state-machine.puml) · [Component](docs/diagrams/uml/component.puml) · [Deployment](docs/diagrams/uml/deployment.puml) |
| Auto-generated models & SVGs | [Generated ERD](docs/diagrams/generated/erd.mmd) · [Generated Class UML](docs/diagrams/generated/class-diagram.puml) · [Module Dependencies](docs/diagrams/generated/module-dependencies.mmd) · [SVG Assets](docs/diagrams/generated/) |
| API documentation & contracts | [API contract](docs/api/api-contract.md) · [OpenAPI JSON](docs/api/openapi.json) · [Generated TS Types](frontend/src/types/generated-api.ts) |
| Quality assurance | [Test plan](docs/testing/test-plan.md) · [Implementation status](IMPLEMENTATION_STATUS.md) |

## Responsible AI, Privacy, Limitations & Roadmap

- **Deterministic scoring separation**: Scoring weights and criterion calculations remain deterministic; AI recommendations never compute or override numeric ATS scores.
- **Privacy & untrusted input guards**: Direct contact identifiers (`redact_pii`) are masked before Gemini calls, skill queries sent to ESCO contain short skill tokens only, and prompt-injection patterns in uploaded CVs/JDs are flagged without executing instructions.
- **Known limitations**:
  - Image-only scanned PDFs are detected and flagged (`is_scanned_suspect=True`); OCR is not bundled in the default configuration.
  - Current semantic similarity uses TF-IDF cosine similarity (`TfidfSemanticMatcher`) rather than neural embeddings (`SentenceTransformer` is proposed as a future `SemanticMatcher` adapter).
  - Live Google Gemini API and Supabase cloud deployments require external credentials not stored in the repository; CI verifies Gemini via HTTP mocks and deterministic `rule_based_fallback`.
  - ESCO is an occupational taxonomy rather than an exhaustive catalog of developer frameworks; unmapped terms use local fallback fixtures under `urn:resuvo:skill:*` (`canonical_uri=None`, `is_fallback=True`).
  - Default scoring weights carry `is_provisional=True` and require domain validation or admin tuning.
  - Analysis execution is currently synchronous inside FastAPI request handlers (see [ADR-008](docs/adr/ADR-008-scalability-and-deployment-evolution.md) for measured local throughput and future async worker evolution).
- **Future roadmap**: Optional OCR adapter for scanned PDFs, `SentenceTransformer` semantic matcher implementation, asynchronous job queue (`ADR-008`) when concurrent load justifies it, and empirical calibration of provisional weights.

## Open Data Attribution

Resuvo integrates the European Skills, Competences, Qualifications and Occupations (**ESCO**) classification provided by the European Commission.

- [ESCO portal](https://esco.ec.europa.eu/)
- [ESCO API](https://ec.europa.eu/esco/api)

The integration records provider source and version information, and distinguishes live ESCO responses from offline fallback data.

The project does not imply endorsement by the European Commission.

---

<div align="center">

**RESUVO** — Build better resumes with transparent, adaptive intelligence.

Academic Information Systems Project · Group 11 · UTH

<a href="https://github.com/dmins06">
<img src="https://img.shields.io/badge/GITHUB-DIMINN-111111?style=for-the-badge&logo=github&logoColor=white" alt="DIMINN GitHub"/>
</a>

<img src="https://capsule-render.vercel.app/api?type=rect&color=111111&height=55&section=footer" width="100%" alt="Resuvo footer"/>

</div>
