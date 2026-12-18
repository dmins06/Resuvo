# ADR-001: Modular Monolith with 7-Layer Clean Architecture

- **Title**: Modular Monolith with 7-Layer Clean Architecture
- **Status**: Accepted
- **Date**: 2026-12-18

---

## Context

Resuvo (P04) is an AI-assisted ATS resume evaluation and optimization platform supporting candidate authentication, PDF/DOCX resume upload and versioning, job description parsing, 7-criterion Quick Scan and 5-criterion Deep Scan evaluation, ESCO skill normalization, AI/rule-based recommendations, and administrative scoring configuration.

Early in system design, the team had to choose an architectural style that:
1. Enforces clear domain, AI, open-data, and persistence boundaries so components can be tested and evolved independently.
2. Keeps local development, Docker Compose deployment (`postgres`, `backend`, `frontend`), and CI verification fast and reliable for a small engineering team.
3. Supports future extraction of compute- or I/O-heavy workloads (such as external LLM or taxonomy calls) without a rewrite.

---

## Decision

Adopt a **Modular Monolith** organized into **7 logical layers** inside `backend/app/` and `frontend/`:

1. **Layer 1 — Presentation (`frontend/`)**: Vite + React + TypeScript + Tailwind CSS SPA consuming `/api/v1`.
2. **Layer 2 — API & Transport (`backend/app/api/v1/*`, `backend/app/main.py`, `backend/app/core/errors.py`)**: FastAPI routers (`auth`, `users`, `resumes`, `jobs`, `analysis`, `admin`, `health`), Pydantic v2 DTOs, CORS middleware, and standardized `{"error": {"code", "message", "details"}}` exception handlers.
3. **Layer 3 — Application / Use-Case (`backend/app/modules/*/service.py`)**: Feature modules (`auth`, `users`, `resumes`, `jobs`, `analysis`, `admin`) orchestrating authorization checks, transactions, and domain pipelines.
4. **Layer 4 — Domain (`backend/app/core/enums.py`, `backend/app/modules/analysis/state_machine.py`, `backend/app/modules/parsing/`, `backend/app/modules/scoring/`)**: Framework-agnostic enums, `AnalysisStateMachine`, `ResumeParserService`, `JobDescriptionParser`, and `AdaptiveScoringEngine`.
5. **Layer 5 — AI & NLP (`backend/app/infrastructure/ai/*`, `backend/app/modules/recommendations/service.py`, `backend/app/core/security.py`)**: Prompt-injection detection, PII redaction (`redact_pii`), `AIProvider` abstraction (`GeminiProvider`, `RuleBasedRecommendationProvider`).
6. **Layer 6 — Open Data Integration (`backend/app/modules/open_data/*`)**: `OpenDataProvider` interface, `ESCOProvider`, offline fixture fallback, validation, and caching repository.
7. **Layer 7 — Infrastructure & Persistence (`backend/app/infrastructure/database/*`, `backend/app/infrastructure/storage/file_storage.py`, `database/migrations/*`)**: SQLAlchemy 2.0 ORM models, SQLite/PostgreSQL session management, RLS SQL policies (`002_rls_policies.sql`), `FileStorageProvider` (`LocalFileStorage`, `SupabaseStorageProvider`), and PBKDF2/JWT security utilities.

Module boundaries and cycle-freedom across `app.modules.*` are automatically verified by AST-based fitness tests in [test_architecture_fitness.py](file:///home/dmin/Resuvo/backend/tests/test_architecture_fitness.py).

---

## Alternatives Considered

1. **Microservices from Day 1** (separate Auth, Parsing, Scoring, ESCO, and Recommendation services over HTTP/gRPC or message brokers):
   - Rejected due to unnecessary operational complexity (service discovery, distributed transactions, multi-repo/multi-container CI overhead, network serialization latency) for Resuvo's current scale and team size.
2. **Unlayered CRUD Monolith** (putting SQLAlchemy queries, scoring math, and HTTP calls directly inside FastAPI route handlers):
   - Rejected because tight coupling makes unit testing slow, prevents swapping AI/storage/open-data providers, and mixes security boundaries with transport code.

---

## Consequences

### Positive
- **Single deployable unit**: `docker-compose.yml` runs cleanly with 3 containers (`postgres`, `backend`, `frontend`) and zero distributed-systems overhead.
- **Fast deterministic testing**: Domain modules (`parsing`, `scoring`, `open_data`, `state_machine`) run in-process with SQLite or pure Python objects without mocks over network RPCs.
- **Enforced modularity**: AST fitness tests guarantee `app.modules.*` forms a directed acyclic graph (DAG) and prevent `app.core`, `app.config`, `app.infrastructure`, and domain modules from depending on `app.api` or `app.main`.
- **Clean extraction seams**: Because AI, Open Data, Storage, and Scoring sit behind abstract interfaces, any heavy subsystem can later be moved to an async worker or separate service without rewriting domain rules.

### Negative / Trade-offs
- **Shared runtime resource pool**: CPU-heavy parsing, synchronous DB sessions, and outbound HTTP calls share one FastAPI/Uvicorn process until an async worker tier is introduced (see [ADR-008](file:///home/dmin/Resuvo/docs/adr/ADR-008-scalability-and-deployment-evolution.md)).
- **Discipline required**: Without automated AST import checks (`test_architecture_fitness.py`), developers could accidentally introduce cross-module cycles or leak ORM/API dependencies into domain logic.
