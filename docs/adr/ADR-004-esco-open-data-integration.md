# ADR-004: ESCO Open Data Integration, Local Fallback Namespace & Caching

- **Title**: ESCO Open Data Integration, Local Fallback Namespace & Caching
- **Status**: Accepted
- **Date**: 2026-12-18

---

## Context

Raw skill strings in resumes and job descriptions vary widely across aliases and abbreviations (e.g., `"postgres"` vs `"PostgreSQL"`, `"js"` vs `"JavaScript"`, `"k8s"` vs `"Kubernetes"`). Normalizing skills against an authoritative open taxonomy improves matching consistency and career exploration.

However, integrating an external open-data API (`https://ec.europa.eu/esco/api`) introduces challenges:
1. **Availability & latency**: External HTTP calls can time out, rate-limit, or fail in air-gapped/CI environments.
2. **Semantic mismatch**: Stemmed full-text API searches can return false positives (e.g., searching `"Redis"` returning `"redistribute wagered money"`).
3. **URI namespace integrity**: Synthetic offline fallback records must never masquerade as official European Commission ESCO URIs (`http://data.europa.eu/esco/*`) without live verification.
4. **Candidate privacy**: External taxonomy queries must never leak candidate PII or raw resume prose.

---

## Decision

1. **`OpenDataProvider` Interface (`backend/app/modules/open_data/interface.py`)**:
   - Define `OpenDataProvider` ABC (`provider_name`, `dataset_version`, `search_skill`, `get_skill_details`, `search_occupation`) returning Pydantic `NormalizedSkill` and `OccupationMatch` models.
2. **`ESCOProvider` & Relevance Guard (`backend/app/modules/open_data/esco_provider.py`)**:
   - Queries `Settings.ESCO_API_BASE_URL` with `OPEN_DATA_TIMEOUT_SECONDS = 5.0` and `OPEN_DATA_MAX_RETRIES = 2`.
   - Applies `_is_relevant_label()` to reject unrelated stem-matched ESCO labels.
   - Controlled by `Settings.OPEN_DATA_PROVIDER` (`"esco"` | `"offline"`) and runtime admin toggle `DataSource.is_enabled` in `AnalysisService`.
3. **Local `urn:resuvo:*` Offline Fallback Namespace**:
   - When `OPEN_DATA_PROVIDER="offline"` or the live ESCO API is unreachable, `SkillNormalizationService` and `OccupationMappingService` fall back seamlessly to the curated local fixture (`backend/app/modules/open_data/offline_fixture.py`).
   - Synthetic offline identifiers are assigned under the local `urn:resuvo:*` namespace (distinct from live `http://data.europa.eu/esco/*` URIs) with explicit fallback provenance (`source="esco_offline_fallback"`), preventing misattribution to official EC URIs.
4. **Two-Tier Caching with TTL**:
   - `OpenDataCacheRepository` (`backend/app/modules/open_data/cache_repo.py`) caches normalized skills and occupations both in memory and in SQLAlchemy `skills` / `occupations` tables with `cached_at` timestamps governed by `Settings.OPEN_DATA_CACHE_TTL_SECONDS = 86400` (24 hours).
5. **Privacy-Preserving Skill-Only Queries**:
   - `SkillNormalizationService.normalize_skills()` sends **only** discrete skill tokens extracted locally by `ResumeParserService` / `JobDescriptionParser` — never raw CV text, candidate names, emails, or job descriptions.
6. **Provenance & Attribution**:
   - `AnalysisResult` records `open_data_source` and `open_data_version`; the `data_sources` table stores official ESCO attribution (`European Skills, Competences, Qualifications and Occupations (ESCO) — European Commission`).

---

## Alternatives Considered

1. **Static Local Dictionary Only (No Live ESCO Integration)**:
   - Rejected because it eliminates live open-data enrichment and fails to keep pace with evolving taxonomy labels outside the curated fixture.
2. **Synchronous Uncached ESCO Lookups on Every Analysis**:
   - Rejected because calling the ESCO REST API for 10–20 skills on every scan adds 1–5+ seconds of network latency and risks rate-limiting.

---

## Consequences

### Positive
- **Deterministic offline & CI execution**: Tests and local benchmarks run reliably with `OPEN_DATA_PROVIDER="offline"` without network dependencies.
- **Namespace & provenance honesty**: Live `http://data.europa.eu/esco/*` URIs and offline `urn:resuvo:*` fallback entries are cleanly separated and recorded on every `AnalysisResult`.
- **Zero PII leakage**: Only short skill tokens cross the network boundary.

### Negative / Trade-offs
- **Curated offline coverage ceiling**: Skills outside the curated offline fixture remain un-normalized when operating offline unless previously cached from a live ESCO lookup.
- **Cache staleness window**: Cached entries remain valid up to `OPEN_DATA_CACHE_TTL_SECONDS` (default 24h) before re-querying ESCO.
