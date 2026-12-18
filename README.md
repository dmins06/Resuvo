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
| Project ID | P04 |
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

```mermaid
flowchart LR
    C["Candidate"] -->|"Credentials, CV, career level, optional JD"| R["Resuvo Information System"]
    R -->|"Scores, evidence, recommendations, history"| C
    A["Administrator"] -->|"User and scoring configuration"| R
    R -->|"Profile versions, source status, metrics"| A
    R -->|"Skill lookup queries"| E["ESCO Open Data"]
    E -->|"Skill and occupation metadata"| R
    R -->|"Minimized analysis context"| G["Gemini AI"]
    G -->|"Structured recommendations"| R
```

### 2. End-to-End Business Process

Quick Scan and Deep Scan share the same ingestion, scoring, recommendation and persistence pipeline. Only Deep Scan requires a job description.

```mermaid
flowchart TD
    S(["Start"]) --> AUTH["Authenticate and authorize"]
    AUTH --> CV["Upload or select resume version"]
    CV --> PARSE["Validate and extract PDF or DOCX text"]
    PARSE --> VALID{"Valid resume?"}
    VALID -->|No| ERR["Return validation error"]
    VALID -->|Yes| MODE{"Choose scan mode"}
    MODE -->|Quick Scan| Q["CV-only criteria"]
    MODE -->|Deep Scan| J["Submit and parse job description"]
    J --> D["CV-JD matching criteria"]
    Q --> P["Select career level and active scoring profile"]
    D --> P
    P --> N["Create session and normalize skills"]
    N --> E["ESCO lookup, cache or offline taxonomy"]
    E --> W["Calculate criterion scores and weighted total"]
    W --> AI{"AI provider available?"}
    AI -->|Yes| R["Generate structured recommendations"]
    AI -->|No| F["Rule-based recommendations"]
    R --> SAVE["Persist result, recommendations and profile version"]
    F --> SAVE
    SAVE --> OUT["Display report and analysis history"]
    OUT --> NEXT{"Revise resume?"}
    NEXT -->|Yes| CV
    NEXT -->|No| END(["End"])
    ERR --> END
```

### 3. Information System Data Flow — Functional Decomposition

| Process | Inputs | Processing | Information output |
| :--- | :--- | :--- | :--- |
| 1.0 Identity & access | Credentials, profile | Authentication, role and ownership checks | Identity/session information |
| 2.0 Resume ingestion | PDF/DOCX, resume ID | Validation, text extraction, structured parsing | Stored resume version |
| 3.0 Job & skill resolution | CV skills, optional JD | JD parsing, ESCO lookup, normalization and cache | Normalized skills and requirements |
| 4.0 Adaptive evaluation | Parsed resume, optional JD, career level, active profile | Deterministic scoring by scan mode | Criterion scores and total |
| 5.0 Recommendations & reporting | Scores, evidence, skill gaps | AI or rule-based suggestions, result persistence | Analysis report and history |
| 6.0 Administration | User settings, weights, source configuration | Authorized management, versioning, health monitoring | Updated profiles and operational information |

Full academic models:

[BFD](docs/diagrams/01-bfd.mmd) · [Context](docs/diagrams/02-context.mmd) · [DFD Level 0](docs/diagrams/03-dfd-level-0.mmd) · [DFD Level 1](docs/diagrams/04-dfd-level-1.mmd)

## System Architecture

Resuvo follows a **Modular Monolith** with seven logical layers. Domain scoring remains separate from HTTP transport, persistence and external service providers.

```mermaid
flowchart TD
    subgraph P["1. Presentation"]
        UI["React · TypeScript · Tailwind CSS"]
    end
    subgraph API["2. API and Transport"]
        REST["FastAPI REST API · Pydantic"]
    end
    subgraph APP["3. Application"]
        SVC["Auth · Resumes · Jobs · Analysis · Admin services"]
    end
    subgraph DOMAIN["4. Domain"]
        STATE["Analysis State Machine"]
        SCORE["Adaptive Scoring Engine"]
    end
    subgraph NLP["5. AI and NLP"]
        MATCH["TF-IDF and keyword matching"]
        AIP["AIProvider · rule-based fallback"]
    end
    subgraph DATA["6. Open Data Integration"]
        DP["ESCO adapter · skill normalization · cache"]
    end
    subgraph INFRA["7. Infrastructure and Persistence"]
        ORM["SQLAlchemy"]
        FS["Local / Supabase Storage"]
    end
    UI --> REST --> SVC
    SVC --> STATE
    SVC --> SCORE
    SCORE --> MATCH
    SVC --> AIP
    SVC --> DP
    SVC --> ORM
    SVC --> FS
    AIP --> GEM["Gemini API"]
    DP --> ESCO["ESCO REST API"]
    DP --> ORM
    ORM --> DB[("SQLite / PostgreSQL")]
```

| Design pattern | Application |
| :--- | :--- |
| Strategy | Quick Scan and Deep Scan scoring strategies |
| Adapter | AI, semantic matching, file storage and open data provider interfaces |
| Dependency Injection | FastAPI dependencies and centralized configuration |
| State Machine | Validated lifecycle of each analysis session |

### Analysis Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PENDING --> FAILED
    PROCESSING --> COMPLETED
    PROCESSING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
```

See the [architecture specification](docs/architecture/system-architecture.md), [component diagram](docs/diagrams/12-component.mmd), [sequence diagram](docs/diagrams/07-sequence.mmd) and [deployment diagram](docs/diagrams/13-deployment.mmd) for the detailed proposed implementation models.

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
| **Model Automation** | 13 version-controlled Mermaid models; validation scripts; OpenAPI export; SQL/ORM/ERD parity checks; requirement-to-test traceability. Model changes still require review where checks cannot establish semantic equivalence. |
| **Open Data Integration** | ESCO REST integration, skill normalization, caching, source/version metadata and transparent offline fallback. AI and open data services are kept separate. |
| **Adaptive / Evolutionary Architecture** | Scoring strategies, versioned weights, provider adapters and modular services enable incremental updates without redesigning the entire application. |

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

13 relational entities cover identity, document management, evaluation, configuration and taxonomy.

```mermaid
erDiagram
    users ||--o{ resumes : owns
    users ||--o{ job_descriptions : creates
    users ||--o{ analysis_sessions : requests
    resumes ||--o{ resume_versions : contains
    resumes ||--o{ analysis_sessions : evaluated_in
    resume_versions ||--o{ analysis_sessions : analyzed_in
    job_descriptions o|--o{ analysis_sessions : targets
    scoring_profiles ||--o{ scoring_weights : defines
    scoring_profiles ||--o{ analysis_sessions : applied_to
    analysis_sessions ||--o| analysis_results : produces
    analysis_results ||--o{ recommendations : contains
    skills ||--o{ occupation_skills : maps
    occupations ||--o{ occupation_skills : requires
```

The diagram above focuses on business relationships. Provider provenance is stored alongside taxonomy and analysis records, with provider metadata in `data_sources`.

[Full ERD](docs/diagrams/10-erd.mmd) · [SQL schema](database/migrations/001_initial_schema.sql) · [Supabase RLS policies](database/migrations/002_rls_policies.sql) · [ORM models](backend/app/infrastructure/database/models.py)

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
│   ├── architecture/
│   ├── diagrams/
│   ├── requirements/
│   ├── api/
│   └── testing/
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

Use the [Settings implementation](backend/app/config/settings.py) as the source of truth. The repository includes [.env.example](.env.example), but some names and enum values in the example differ from the runtime settings.

Useful optional root `.env` values:

```dotenv
AI_PROVIDER=rule_based
OPEN_DATA_PROVIDER=offline
```

This selects local recommendations and offline taxonomy for a predictable demonstration.

To request live ESCO and Gemini recommendations, set:

```dotenv
OPEN_DATA_PROVIDER=esco
AI_PROVIDER=gemini
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=your_supported_model
```

Keep secrets in backend configuration. Use `JWT_SECRET_KEY` for the signing key and JSON-array syntax for `ALLOWED_ORIGINS` when overriding them.

Never commit real credentials.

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

> Important: the current startup code also seeds fixed demo accounts. Use this only in local development. Before public deployment, remove or explicitly gate demo seeding, replace default credentials and signing secrets, and review authentication, storage and database permissions.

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

## Testing & Model Automation

From the repository root:

```bash
backend/.venv/bin/python -m ruff check backend/app backend/tests

PYTHONPATH=backend backend/.venv/bin/python -m pytest -v backend/tests

backend/.venv/bin/python scripts/validate_diagrams.py
backend/.venv/bin/python scripts/verify_schema_erd.py
backend/.venv/bin/python scripts/export_openapi.py

cd frontend
npm run lint
npm run build
```

```mermaid
flowchart LR
    SPEC["Requirements and models"] --> CODE["Source code and migrations"]
    CODE --> TEST["Automated tests"]
    CODE --> API["OpenAPI export"]
    SPEC --> CHECK["Diagram and ERD checks"]
    CODE --> BUILD["Frontend typecheck and build"]
    TEST --> CI["GitHub Actions"]
    API --> CI
    CHECK --> CI
    BUILD --> CI
```

The [implementation report](IMPLEMENTATION_STATUS.md) records 58 backend tests passed during development, along with 13 model checks and successful frontend build verification.

The live CI badge and [Actions history](https://github.com/dmins06/Resuvo/actions) reflect subsequent repository checks; the CI run reviewed on 18 December 2026 failed at backend Ruff lint, while the frontend job passed.

## Documentation

| Model / document | Reference |
| :--- | :--- |
| Requirements, business rules and traceability | [Requirements specification](docs/requirements/requirements-and-traceability.md) |
| Business function decomposition | [BFD](docs/diagrams/01-bfd.mmd) |
| System boundary and data flow | [Context](docs/diagrams/02-context.mmd) · [DFD 0](docs/diagrams/03-dfd-level-0.mmd) · [DFD 1](docs/diagrams/04-dfd-level-1.mmd) |
| Functional and behavioral models | [Use Case](docs/diagrams/05-use-case.mmd) · [Activity](docs/diagrams/06-activity.mmd) · [Sequence](docs/diagrams/07-sequence.mmd) |
| Structural and lifecycle models | [Class](docs/diagrams/08-class.mmd) · [State Machine](docs/diagrams/09-state-machine.mmd) · [ERD](docs/diagrams/10-erd.mmd) |
| Architecture and deployment | [Architecture](docs/diagrams/11-architecture.mmd) · [Component](docs/diagrams/12-component.mmd) · [Deployment](docs/diagrams/13-deployment.mmd) |
| API documentation | [API contract](docs/api/api-contract.md) · [OpenAPI](docs/api/openapi.json) |
| Quality assurance | [Test plan](docs/testing/test-plan.md) · [Implementation status](IMPLEMENTATION_STATUS.md) |

## Responsible AI, Privacy & Limitations

- The application uses deterministic scoring and keeps AI recommendations separate from the final weighted score.
- File validation, server-side access checks, prompt-injection detection and redaction helpers support safer processing. They are not a substitute for a production security review.
- Resuvo should never invent qualifications, achievements or experience. Recommendations are advisory.
- Image-only PDFs are flagged; OCR is not included in the default configuration.
- The current text similarity engine uses TF-IDF with cosine similarity, not Sentence Transformers embeddings.
- Gemini requires a working key and supported model; the rule-based fallback remains available.
- ESCO is an occupational taxonomy, not an exhaustive catalog of every technology. Unavailable or unmatched terms may use labeled offline fixtures.
- Initial scoring weights are provisional and require further domain evaluation.
- Local demo credentials and configuration must be hardened before any public deployment.

## Open Data Attribution

Resuvo integrates the European Skills, Competences, Qualifications and Occupations (**ESCO**) classification provided by the European Commission.

- [ESCO portal](https://esco.ec.europa.eu/)
- [ESCO API](https://ec.europa.eu/esco/api)

The integration records provider source and version information, and distinguishes live ESCO responses from offline fallback data.

The project does not imply endorsement by the European Commission.

---

<div align="center">

**RESUVO** — Build better resumes with transparent, adaptive intelligence.

Academic Information Systems Project · P04 · UTH

<a href="https://github.com/dmins06">
<img src="https://img.shields.io/badge/GITHUB-DIMINN-111111?style=for-the-badge&logo=github&logoColor=white" alt="DIMINN GitHub"/>
</a>

<img src="https://capsule-render.vercel.app/api?type=rect&color=111111&height=55&section=footer" width="100%" alt="Resuvo footer"/>

</div>
