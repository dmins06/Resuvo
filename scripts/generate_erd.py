"""Deterministically generate `docs/diagrams/generated/erd.mmd` from SQLAlchemy Base.metadata."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import UniqueConstraint

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
DEFAULT_OUTPUT_PATH = ROOT_DIR / "docs" / "diagrams" / "generated" / "erd.mmd"
HEADER_COMMENT = "%% Auto-generated from SQLAlchemy Base.metadata — DO NOT EDIT MANUALLY"


def _ensure_backend_on_path() -> None:
    backend_str = str(BACKEND_DIR)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)


def normalize_sa_type(sa_type: Any) -> str:
    """Map a SQLAlchemy column type to a canonical uppercase ERD type."""
    type_name = type(sa_type).__name__.upper()
    if type_name in {"STRING", "VARCHAR", "CHAR"}:
        length = getattr(sa_type, "length", None)
        return f"VARCHAR({length})" if length else "VARCHAR"
    if type_name in {"INTEGER", "INT", "BIGINT", "SMALLINT"}:
        return "INTEGER"
    if type_name in {"FLOAT", "DOUBLE", "DOUBLE_PRECISION", "NUMERIC", "REAL"}:
        return "FLOAT"
    if type_name in {"BOOLEAN", "BOOL"}:
        return "BOOLEAN"
    if type_name in {"DATETIME", "TIMESTAMP"}:
        return "DATETIME"
    if type_name == "TEXT":
        return "TEXT"
    if type_name in {"JSON", "JSONB"}:
        return "JSON"
    return type_name


def _extract_unique_constraints(table: Any) -> tuple[set[str], list[tuple[str, ...]]]:
    """Return (single_column_uniques, sorted_composite_uniques) for a SQLAlchemy Table."""
    single_uniques: set[str] = {col.name for col in table.columns if col.unique}
    composite_uniques: set[tuple[str, ...]] = set()

    for constraint in table.constraints:
        if isinstance(constraint, UniqueConstraint):
            col_names = tuple(col.name for col in constraint.columns)
            if len(col_names) == 1:
                single_uniques.add(col_names[0])
            elif len(col_names) > 1:
                composite_uniques.add(col_names)

    return single_uniques, sorted(composite_uniques)


def build_erd_mermaid() -> str:
    """Inspect SQLAlchemy Base.metadata and return deterministic Mermaid erDiagram source."""
    _ensure_backend_on_path()
    from app.infrastructure.database.models import Base  # noqa: PLC0415

    lines: list[str] = [HEADER_COMMENT, "erDiagram"]
    table_names = sorted(Base.metadata.tables.keys())

    composite_unique_comments: list[str] = []
    relationships: list[tuple[str, str, str, str, str]] = []

    for table_name in table_names:
        table = Base.metadata.tables[table_name]
        single_uniques, composite_uniques = _extract_unique_constraints(table)

        for cols in composite_uniques:
            composite_unique_comments.append(f"%% UK: {table_name}({', '.join(cols)})")

        lines.append(f"    {table_name} {{")
        for col in table.columns:
            col_type = normalize_sa_type(col.type)
            keys: list[str] = []
            if col.primary_key:
                keys.append("PK")
            if col.foreign_keys:
                keys.append("FK")
            if col.name in single_uniques:
                keys.append("UK")

            nullability = "NULL" if col.nullable else "NOT NULL"
            if keys:
                lines.append(f'        {col_type} {col.name} {",".join(keys)} "{nullability}"')
            else:
                lines.append(f'        {col_type} {col.name} "{nullability}"')

            for fk in sorted(col.foreign_keys, key=lambda item: item.target_fullname):
                target_table = fk.column.table.name
                target_col = fk.column.name
                parent_card = "|o" if col.nullable else "||"
                child_card = "o|" if col.name in single_uniques or col.primary_key else "o{"
                rel_line = (
                    f'    {target_table} {parent_card}--{child_card} {table_name} '
                    f': "{col.name} -> {target_table}.{target_col}"'
                )
                relationships.append((target_table, table_name, col.name, target_col, rel_line))

        lines.append("    }")
        lines.append("")

    if composite_unique_comments:
        lines.extend(composite_unique_comments)
        lines.append("")

    for _, _, _, _, rel_line in sorted(relationships):
        lines.append(rel_line)

    return "\n".join(lines).rstrip() + "\n"


def generate_erd(output_path: Path | None = None) -> Path:
    """Write the deterministic Mermaid ERD to `output_path` and return the path."""
    target = output_path or DEFAULT_OUTPUT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    content = build_erd_mermaid()
    target.write_text(content, encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Mermaid ERD from SQLAlchemy models.")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Destination path for generated erd.mmd",
    )
    args = parser.parse_args()
    out = generate_erd(args.output)
    try:
        display_path = out.resolve().relative_to(ROOT_DIR.resolve())
    except ValueError:
        display_path = out
    print(f"[OK] Generated ERD: {display_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
