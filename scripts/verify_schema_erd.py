"""Verify 100% table parity across SQL migration, SQLAlchemy ORM models, and Mermaid ERD."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
SQL_PATH = ROOT_DIR / "database" / "migrations" / "001_initial_schema.sql"
ERD_PATH = ROOT_DIR / "docs" / "diagrams" / "10-erd.mmd"
MODELS_PATH = BACKEND_DIR / "app" / "infrastructure" / "database" / "models.py"

EXPECTED_TABLES: set[str] = {
    "users",
    "resumes",
    "resume_versions",
    "job_descriptions",
    "scoring_profiles",
    "scoring_weights",
    "analysis_sessions",
    "analysis_results",
    "recommendations",
    "skills",
    "occupations",
    "occupation_skills",
    "data_sources",
}


def parse_sql_tables(sql_path: Path) -> set[str]:
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:[A-Za-z0-9_]+\.)?\"?([A-Za-z0-9_]+)\"?",
        re.IGNORECASE,
    )
    return {match.group(1) for match in pattern.finditer(text)}


def parse_erd_tables(erd_path: Path) -> set[str]:
    text = erd_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^\s*([A-Za-z0-9_]+)\s*\{", re.MULTILINE)
    return {match.group(1) for match in pattern.finditer(text)}


def load_orm_tables() -> set[str]:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.infrastructure.database.models import Base  # type: ignore import-not-found

    return set(Base.metadata.tables.keys())


def main() -> int:
    missing_artifacts = [
        p for p in (SQL_PATH, ERD_PATH, MODELS_PATH) if not p.exists()
    ]
    if missing_artifacts:
        print("[ERROR] Required schema/model artifacts are missing:", file=sys.stderr)
        for path in missing_artifacts:
            print(f"  - {path}", file=sys.stderr)
        return 1

    sql_tables = parse_sql_tables(SQL_PATH)
    erd_tables = parse_erd_tables(ERD_PATH)
    try:
        orm_tables = load_orm_tables()
    except (ImportError, RuntimeError, OSError) as exc:
        print(f"[ERROR] Failed to load SQLAlchemy Base.metadata.tables: {exc}", file=sys.stderr)
        return 1

    sources = {
        "SQL migration": sql_tables,
        "Mermaid ERD": erd_tables,
        "SQLAlchemy ORM": orm_tables,
    }

    has_error = False
    for label, found in sources.items():
        missing = sorted(EXPECTED_TABLES - found)
        extra = sorted(found - EXPECTED_TABLES)
        if missing or extra:
            has_error = True
            print(f"[FAIL] {label} table mismatch:", file=sys.stderr)
            if missing:
                print(f"  Missing: {missing}", file=sys.stderr)
            if extra:
                print(f"  Extra:   {extra}", file=sys.stderr)
        else:
            print(f"[OK] {label}: {len(found)} tables match expected schema.")

    if sql_tables != erd_tables or sql_tables != orm_tables:
        has_error = True
        print("[FAIL] Cross-artifact table sets are not identical.", file=sys.stderr)

    if has_error:
        return 1

    print(f"\nVerified 100% parity across SQL, ORM, and ERD ({len(EXPECTED_TABLES)} tables).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
