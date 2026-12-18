# ADR-005: Diagram-as-Code, Deterministic Generation & Drift Validation

- **Title**: Diagram-as-Code, Deterministic Generation & Drift Validation
- **Status**: Accepted
- **Date**: 2026-12-18

---

## Context

Software architecture documentation quickly becomes stale ("diagram rot") when diagrams are authored in binary GUI tools (e.g., Draw.io, Visio, Lucidchart) disconnected from source code, database schemas, and CI pipelines. Additionally, Resuvo requires both:
1. High-level system, data-flow, architecture, and ERD diagrams rendered natively in GitHub Markdown.
2. Standard UML diagrams (Use Case, Activity, Sequence, Class, State Machine, Component, Deployment) conforming to UML notation, with deterministic verification against Python code and SQLAlchemy ORM metadata.

---

## Decision

1. **Mermaid for System, Data-Flow & Architecture Diagrams (`docs/diagrams/*.mmd`)**:
   - Maintain 13 core Mermaid diagrams (`01-bfd.mmd` through `13-deployment.mmd`) covering BFD, Context, DFD Level 0/1, Use Case, Activity, Sequence, Class, State Machine, ERD, Architecture, Component, and Deployment.
   - Validated automatically via [validate_diagrams.py](file:///home/dmin/Resuvo/scripts/validate_diagrams.py) (directive validation, balanced quotes/brackets/blocks, required state transitions, and ERD table checks).
2. **PlantUML for the 7 Standard UML Diagrams**:
   - Use PlantUML (`.puml`) for formal UML notation (Use Case, Activity, Sequence, Class, State Machine, Component, Deployment) where Mermaid's UML expressiveness (e.g., formal use-case boundaries, lifelines, UML visibility/stereotypes) is constrained.
3. **Deterministic AST & ORM Diagram Generation**:
   - Generate code-backed structural views (SQLAlchemy ORM ERD and Python AST module/class views) deterministically from source code rather than relying solely on manual edits, and enforce parity across SQL migration (`database/migrations/001_initial_schema.sql`), SQLAlchemy `Base.metadata` (`backend/app/infrastructure/database/models.py`), and `docs/diagrams/10-erd.mmd` via [verify_schema_erd.py](file:///home/dmin/Resuvo/scripts/verify_schema_erd.py).
4. **Kroki SVG Rendering & CI Drift Validation**:
   - Render `.mmd`/`.puml` sources to deterministic SVG artifacts via Kroki for embedded documentation, and run automated diagram/schema validation in GitHub Actions (`.github/workflows/ci.yml` jobs `diagram-validation` and `database-schema-validation` invoking `generate_diagrams.py --no-render`, `validate_diagrams.py`, `generate_erd.py`, and `verify_schema_erd.py`).

---

## Alternatives Considered

1. **Manual GUI Diagrams (Draw.io / Lucidchart PNGs)**:
   - Rejected because binary/proprietary diagram exports cannot be diffed meaningfully in Git PRs or verified automatically against ORM models and AST imports.
2. **Mermaid-Only Without PlantUML or AST/ORM Generation**:
   - Rejected because Mermaid lacks full UML fidelity for certain standard UML diagrams and hand-maintained class/ERD diagrams still drift from `models.py` without automated generation and parity checks.

---

## Consequences

### Positive
- **Git-diffable & reviewable**: Every diagram change is plain text in pull requests.
- **Zero schema/diagram drift**: CI fails automatically if ORM models, SQL migrations, and ERD diverge, or if diagram syntax/state-machine invariants break.
- **Reproducible rendering**: Kroki SVG rendering eliminates local headless-browser/Java runtime variance across developer machines.

### Negative / Trade-offs
- **Dual tooling surface**: Contributors must understand both Mermaid and PlantUML syntax, and offline environments rely on `--no-render` mode when Kroki network access is unavailable.
- **Generator maintenance**: AST and ORM diagram generators must be kept in sync when new ORM constructs or module patterns are introduced.
