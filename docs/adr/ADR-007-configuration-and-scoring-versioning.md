# ADR-007: Immutable Scoring Profile & Resume Version Snapshots

- **Title**: Immutable Scoring Profile & Resume Version Snapshots
- **Status**: Accepted
- **Date**: 2026-12-18

---

## Context

In an ATS evaluation platform, both candidate resumes and administrative scoring weights evolve over time:
1. A candidate uploads `CV v1`, runs a Quick Scan, improves the resume, and uploads `CV v2`. Comparing `v1` vs `v2` progress requires that `v1`'s text, parsed structure, and historical analysis scores remain intact.
2. An administrator calibrates weights for `QUICK_SCAN` / `JUNIOR` (e.g., adjusting `ats_compatibility` from `0.14` to `0.20`). Updating weights in place would silently invalidate the mathematical explanation of historical `analysis_sessions` (`overall_score != sum(score * weight)`).

---

## Decision

Enforce **append-only immutable versioning** for both scoring configurations and uploaded resume files:

1. **Immutable `ScoringProfile` Versioning ([models.py](file:///home/dmin/Resuvo/backend/app/infrastructure/database/models.py), [admin/service.py](file:///home/dmin/Resuvo/backend/app/modules/admin/service.py))**:
   - `scoring_profiles` enforces a unique constraint `uq_scoring_profiles_scan_level_version` on `(scan_type, career_level, version)`.
   - Both `AdminService.create_scoring_profile()` and `AdminService.update_scoring_profile()` **never** mutate existing `ScoringProfile` or `ScoringWeight` rows. Instead, they:
     1. Validate weights sum to `1.0 ± 1e-4` with exact criterion keys for that `ScanType`.
     2. Deactivate prior active rows for that specific `(scan_type, career_level)` (`is_active = False`) without touching any other career level or scan type.
     3. Insert a new `ScoringProfile` with `version = max_version + 1`, `is_active = True`, and its own `ScoringWeight` rows.
   - `AnalysisSession.scoring_profile_id` points via foreign key to the exact `ScoringProfile` version active at execution time, and `AnalysisResult.criterion_scores_json` persists the exact per-criterion scores, weights, and weighted contributions.
2. **Immutable `ResumeVersion` Snapshots ([models.py](file:///home/dmin/Resuvo/backend/app/infrastructure/database/models.py), [resumes/service.py](file:///home/dmin/Resuvo/backend/app/modules/resumes/service.py))**:
   - `resume_versions` enforces `uq_resume_versions_resume_version` on `(resume_id, version_number)`.
   - `ResumeService.add_version()` creates a new storage object (`{user_id}/{resume_id}/v{N}_{uuid}{ext}`), computes SHA-256 `file_hash`, stores `raw_text`, `parsed_json`, and `parse_warnings`, and advances `Resume.current_version_id` without overwriting prior versions.
   - `AnalysisSession.resume_version_id` locks each analysis to the exact snapshot analyzed.

---

## Alternatives Considered

1. **In-Place `UPDATE` on `scoring_weights` and `resumes`**:
   - Rejected because mutating weights or overwriting resume text destroys historical auditability, breaks score-explanation parity on past sessions, and prevents version-over-version resume comparison.
2. **Event Sourcing for All Domain Entities**:
   - Rejected as unnecessary complexity when targeted versioned tables (`scoring_profiles` + `resume_versions`) solve reproducibility cleanly within standard relational SQL.

---

## Consequences

### Positive
- **100% historical reproducibility**: Any past `AnalysisSession` can always be inspected against its exact `ScoringProfile` version and `ResumeVersion` snapshot.
- **Cross-level isolation**: Updating `JUNIOR` weights never alters `INTERN`, `FRESHER`, `MIDDLE`, or `SENIOR` active profiles (verified in `test_architecture_fitness.py`).
- **Audit trail**: `created_by` and `created_at` on `ScoringProfile` record who published each calibration version.

### Negative / Trade-offs
- **Append-only storage growth**: Repeated profile edits and resume uploads accumulate historical rows and stored files until a resume is explicitly deleted (`DELETE /api/v1/resumes/{id}` cascades and deletes the storage prefix).
- **Query discipline**: Services must explicitly filter `ScoringProfile.is_active.is_(True)` ordered by `version DESC` when starting new analyses.
