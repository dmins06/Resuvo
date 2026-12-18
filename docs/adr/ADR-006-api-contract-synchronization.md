# ADR-006: API Contract Synchronization via FastAPI OpenAPI 3.1

- **Title**: API Contract Synchronization via FastAPI OpenAPI 3.1
- **Status**: Accepted
- **Date**: 2026-12-18

---

## Context

Resuvo's backend (`backend/app/api/v1/*`) uses FastAPI and Pydantic v2 schemas, while the frontend (`frontend/src/`) is a TypeScript React SPA. When backend request/response models evolve (e.g., adding `scoring_profile_version`, `open_data_source`, or `ai_provider_used`), hand-maintained TypeScript interfaces in `frontend/src/types/api.ts` and Markdown contract docs risk drifting out of sync, causing runtime serialization mismatches that pass isolated unit tests.

---

## Decision

Establish **FastAPI's generated OpenAPI 3.1 schema** as the single source of truth for REST API contracts:

1. **Deterministic OpenAPI Export**:
   - `scripts/export_openapi.py` imports `app` from [main.py](file:///home/dmin/Resuvo/backend/app/main.py), calls `app.openapi()`, writes sorted JSON to [openapi.json](file:///home/dmin/Resuvo/docs/api/openapi.json), and verifies presence of all core `/api/v1/*` routes (`/health`, `/auth/register`, `/auth/login`, `/users/me`, `/resumes`, `/job-descriptions`, `/analysis`, `/analysis/quick-scan`, `/analysis/deep-scan`, `/admin/scoring-profiles`).
2. **Typed Frontend Generation (`openapi-typescript`)**:
   - Generate TypeScript definitions directly from `docs/api/openapi.json` using `openapi-typescript`, eliminating manual drift between Pydantic v2 DTOs and TypeScript types.
3. **CI Drift Detection**:
   - The `api-contract-validation` job in [.github/workflows/ci.yml](file:///home/dmin/Resuvo/.github/workflows/ci.yml) runs `python scripts/check_model_drift.py` (alongside `frontend-typecheck`: `npx tsc --noEmit`) so pull requests fail automatically if backend schemas change without regenerating `docs/api/openapi.json` and TypeScript API types.

---

## Alternatives Considered

1. **Hand-Maintained TypeScript Types (`frontend/src/types/api.ts`)**:
   - Rejected as a sole mechanism because manual edits inevitably miss optionality, enum additions, or field renames on Pydantic models.
2. **Contract-First YAML Authored Separately from FastAPI**:
   - Rejected because maintaining a standalone OpenAPI YAML file plus FastAPI Pydantic models duplicates schema definitions and creates a reverse drift vector.

---

## Consequences

### Positive
- **Single source of truth**: Pydantic v2 models in `backend/app/modules/*/schemas.py` automatically drive validation, Swagger/OpenAPI 3.1 docs, and TypeScript types.
- **Compile-time frontend safety**: `tsc --noEmit` catches breaking backend DTO changes immediately after type regeneration.
- **Automated PR gate**: CI catches forgotten OpenAPI or TS type regeneration before merge.

### Negative / Trade-offs
- **Extra developer step**: Changing a backend Pydantic schema requires re-exporting `docs/api/openapi.json` and regenerating frontend types before pushing.
- **OpenAPI 3.1 nuance**: Generated `openapi-typescript` types reflect OpenAPI nullable/union semantics faithfully, which can occasionally differ ergonomically from hand-tuned interfaces and require thin adapter helpers or type aliases.
