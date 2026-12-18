# ADR-008: Scalability Bottlenecks, Local Benchmark & Deployment Evolution

- **Title**: Scalability Bottlenecks, Local Benchmark & Deployment Evolution
- **Status**: Accepted (Current Architecture) / Proposed for Future Evolution (Async Worker Tier)
- **Date**: 2026-12-18

---

## Context

Resuvo currently deploys as a 3-container Docker Compose stack ([docker-compose.yml](file:///home/dmin/Resuvo/docker-compose.yml): `postgres`, `backend` running Uvicorn + FastAPI, and `frontend` Nginx static bundle) or locally against SQLite. **No Redis, Celery, Kafka, message broker, or Kubernetes cluster is currently deployed.**

To ensure honest capacity planning and avoid premature over-engineering, the team needs:
1. An accurate inventory of current synchronous runtime bottlenecks in the codebase.
2. Reproducible local benchmark measurements via [benchmark_analysis.py](file:///home/dmin/Resuvo/scripts/benchmark_analysis.py).
3. A clear, staged evolution path when production concurrency or external API latency justifies asynchronous workers.

---

## Decision

### 1. Honest Assessment of Current Bottlenecks (As Implemented)

All resume parsing and analysis endpoints currently execute **synchronously inside the HTTP request lifecycle**:
1. **CV Upload & Parsing (`ResumeService.upload_resume` / `add_version`)**: Runs `pypdf` / `python-docx` extraction and regex skill matching synchronously before returning `201 Created` (`MAX_UPLOAD_SIZE = 5 MB`).
2. **External ESCO HTTP Lookups (`ESCOProvider` via `SkillNormalizationService`)**: When `OPEN_DATA_PROVIDER="esco"` and skills are not yet cached in `OpenDataCacheRepository`, `normalize_skills()` executes sequential synchronous `httpx.Client.get()` calls (up to `OPEN_DATA_TIMEOUT_SECONDS = 5.0` per call).
3. **External Gemini LLM Calls (`GeminiProvider` via `RecommendationService`)**: When `AI_PROVIDER="gemini"` and `GEMINI_API_KEY` is configured, `generate_recommendations()` executes a synchronous `httpx.Client.post()` call (up to `AI_TIMEOUT_SECONDS = 15.0`), blocking the FastAPI worker thread until Gemini responds or falls back.
4. **Synchronous SQLAlchemy Sessions (`session.py`)**: Sync `def` FastAPI routes use AnyIO's worker threadpool with blocking SQLAlchemy `Session` calls (`get_db()`). Each `run_quick_scan` / `run_deep_scan` performs three commits (`PENDING` -> `PROCESSING` -> `COMPLETED`), which serializes concurrent writers when backed by SQLite in local/dev mode.

### 2. Measured Local Baseline Benchmark (`scripts/benchmark_analysis.py`)

Measured locally using `scripts/benchmark_analysis.py` (`requests=20`, `concurrency=4` via `ThreadPoolExecutor`, temporary SQLite DB, `OPEN_DATA_PROVIDER=offline`, `AI_PROVIDER=rule_based`, FastAPI `TestClient`):

| Scenario | Requests | Concurrency | Success | Error Rate | Throughput (req/s) | Min (ms) | Avg (ms) | P50 (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Quick Scan (Sequential) | 20 | 1 | 20 | 0.00% | 7.31 | 96.45 | 136.77 | 136.45 | 148.46 | 167.51 |
| Quick Scan (Concurrent x4) | 20 | 4 | 20 | 0.00% | 6.48 | 308.06 | 587.53 | 578.17 | 894.95 | 944.99 |
| Deep Scan (Sequential) | 20 | 1 | 20 | 0.00% | 9.07 | 54.21 | 110.26 | 92.29 | 176.49 | 179.99 |
| Deep Scan (Concurrent x4) | 20 | 4 | 20 | 0.00% | 11.19 | 250.32 | 342.53 | 317.76 | 489.31 | 531.29 |

**Observations**:
- **Deterministic core is fast**: Pure parsing, TF-IDF cosine similarity, weighted scoring, DB persistence, and rule-based recommendations complete in **~110–137 ms** sequentially with **0.00% errors**.
- **Concurrency contention**: Under 4 concurrent threads against SQLite, average latency rises to **342.53–587.53 ms** and throughput remains ~6.5–11.2 req/s due to Python's GIL, AnyIO threadpool scheduling, and SQLite write-lock serialization.
- **External API dominance in live mode**: In production with `AI_PROVIDER=gemini` and uncached `OPEN_DATA_PROVIDER=esco`, external network round-trips (typically 500 ms–5,000 ms) will dominate total request duration far more than local scoring CPU time.

### 3. Proposed Future Evolution (Triggered by Traffic / Latency Thresholds)

Keep the current synchronous Modular Monolith for single-node / moderate traffic, and evolve in three incremental stages **only when measured traffic or SLA targets justify the operational cost**:

1. **Stage 1 — Connection Pooling & Concurrent External I/O (In-Process)**:
   - Use PostgreSQL in production (`docker-compose.yml` already provides `postgres:16-alpine`) with explicit SQLAlchemy pool sizing (`pool_size`, `max_overflow`).
   - Convert `ESCOProvider` uncached skill batch lookups and `GeminiProvider` calls to `httpx.AsyncClient` (`asyncio.gather` for uncached skills) so network waits do not block Uvicorn threads.
2. **Stage 2 — Asynchronous Job Queue (`202 Accepted` + Worker Pool)**:
   - Return `202 Accepted` with `session_id` (`status=PENDING`) from `POST /api/v1/analysis/quick-scan` and `/deep-scan`, enqueueing jobs to a durable worker queue (e.g., Redis-backed ARQ/Celery/RQ or PostgreSQL `SKIP LOCKED` job table).
   - Resuvo's schema and domain layer are already prepared for this transition: `AnalysisSession` already models `PENDING -> PROCESSING -> COMPLETED | FAILED` via `AnalysisStateMachine`, `retry_count`, `started_at`, and `completed_at`.
   - Frontend polls `GET /api/v1/analysis/{session_id}` (or upgrades to SSE/WebSocket) until `COMPLETED`.
3. **Stage 3 — Horizontal Stateless API Scaling**:
   - Run multiple stateless FastAPI replicas behind a reverse proxy/load balancer, using `STORAGE_PROVIDER=supabase` (shared object storage instead of local filesystem volumes) and managed PostgreSQL.

---

## Alternatives Considered

1. **Deploying Celery + Redis + Multiple Worker Containers Immediately**:
   - Rejected for the initial release because synchronous offline/cached execution takes <100 ms, and adding a broker + worker cluster + polling UI complexity before traffic requires it slows iteration and complicates Docker Compose setup.
2. **Moving All Scoring to Serverless Functions**:
   - Rejected because cold starts and fragmented DB connection limits would worsen latency compared to an always-warm FastAPI service with PostgreSQL pooling.

---

## Consequences

### Positive
- **Simple, honest deployment today**: 3 containers in Docker Compose with zero broker/queue maintenance overhead.
- **Measured baseline**: `scripts/benchmark_analysis.py` gives teams a repeatable regression benchmark for scoring and persistence overhead.
- **Zero-rewrite async readiness**: `AnalysisStateMachine` (`PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`) and `retry_count` already exist on `AnalysisSession` for Stage 2 worker adoption.

### Negative / Trade-offs
- **HTTP worker tying under live AI**: While Gemini (`AI_TIMEOUT_SECONDS=15.0`) or uncached ESCO lookups run synchronously, each concurrent live Deep Scan holds one Uvicorn worker thread for the duration of the outbound HTTP call.
- **SQLite is dev-only**: Concurrent writes under SQLite serialize on file locks; production deployments must use PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`).
