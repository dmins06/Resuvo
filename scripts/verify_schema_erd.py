"""Verify 100% schema parity across SQL migration, SQLAlchemy ORM, and generated Mermaid ERD."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import UniqueConstraint

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
SQL_PATH = ROOT_DIR / "database" / "migrations" / "001_initial_schema.sql"
GENERATED_ERD_PATH = ROOT_DIR / "docs" / "diagrams" / "generated" / "erd.mmd"
MODELS_PATH = BACKEND_DIR / "app" / "infrastructure" / "database" / "models.py"


@dataclass(frozen=True)
class ColumnSchema:
    name: str
    data_type: str
    nullable: bool
    is_pk: bool
    is_fk: bool
    is_uk: bool


@dataclass
class TableSchema:
    name: str
    columns: dict[str, ColumnSchema] = field(default_factory=dict)
    foreign_keys: set[tuple[str, str, str]] = field(default_factory=set)  # (col, target_table, target_col)
    composite_uniques: set[tuple[str, ...]] = field(default_factory=set)


def normalize_type_name(raw_type: str) -> str:
    """Normalize SQL, SQLAlchemy, and ERD type names into canonical uppercase forms."""
    cleaned = re.sub(r"\s+", " ", raw_type.strip().upper())
    if cleaned in {"INT", "INTEGER", "BIGINT", "SMALLINT"}:
        return "INTEGER"
    if cleaned in {"FLOAT", "DOUBLE", "DOUBLE PRECISION", "REAL", "NUMERIC"}:
        return "FLOAT"
    if cleaned in {"BOOL", "BOOLEAN"}:
        return "BOOLEAN"
    if cleaned in {"DATETIME", "TIMESTAMPTZ", "TIMESTAMP", "TIMESTAMP WITH TIME ZONE"}:
        return "DATETIME"
    if cleaned == "TEXT":
        return "TEXT"
    if cleaned in {"JSON", "JSONB"}:
        return "JSON"
    varchar_match = re.match(r"^(?:VARCHAR|STRING|CHARACTER VARYING)(?:\((\d+)\))?$", cleaned)
    if varchar_match:
        length = varchar_match.group(1)
        return f"VARCHAR({length})" if length else "VARCHAR"
    return cleaned


def _normalize_sa_type(sa_type: Any) -> str:
    type_name = type(sa_type).__name__.upper()
    if type_name in {"STRING", "VARCHAR", "CHAR"}:
        length = getattr(sa_type, "length", None)
        return normalize_type_name(f"VARCHAR({length})" if length else "VARCHAR")
    return normalize_type_name(type_name)


def _split_top_level_commas(block: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    in_single_quote = False
    for ch in block:
        if ch == "'":
            in_single_quote = not in_single_quote
            current.append(ch)
            continue
        if not in_single_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                piece = "".join(current).strip()
                if piece:
                    parts.append(piece)
                current = []
                continue
        current.append(ch)
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_sql_schema(sql_path: Path) -> dict[str, TableSchema]:
    """Parse PostgreSQL DDL statements into structured TableSchema objects."""
    raw_lines = [
        line for line in sql_path.read_text(encoding="utf-8").splitlines()
        if not line.strip().startswith("--")
    ]
    text = "\n".join(raw_lines)
    tables: dict[str, TableSchema] = {}

    create_re = re.compile(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:[A-Za-z0-9_]+\.)?\"?([A-Za-z0-9_]+)\"?\s*\(",
        re.IGNORECASE,
    )
    pos = 0
    while True:
        match = create_re.search(text, pos)
        if not match:
            break
        table_name = match.group(1)
        start_idx = match.end()
        depth = 1
        idx = start_idx
        while idx < len(text) and depth > 0:
            if text[idx] == "(":
                depth += 1
            elif text[idx] == ")":
                depth -= 1
            idx += 1
        body = text[start_idx : idx - 1]
        pos = idx

        table = TableSchema(name=table_name)
        single_uniques: set[str] = set()
        pk_cols: set[str] = set()
        pending_cols: list[tuple[str, str, bool]] = []

        for item in _split_top_level_commas(body):
            normalized_item = re.sub(r"\s+", " ", item.strip())
            upper_item = normalized_item.upper()

            if upper_item.startswith(("CONSTRAINT ", "UNIQUE ", "PRIMARY KEY ", "FOREIGN KEY ")):
                uq_match = re.search(r"UNIQUE\s*\(([^)]+)\)", normalized_item, re.IGNORECASE)
                if uq_match:
                    cols = tuple(c.strip().strip('"') for c in uq_match.group(1).split(","))
                    if len(cols) == 1:
                        single_uniques.add(cols[0])
                    else:
                        table.composite_uniques.add(cols)
                pk_match = re.search(r"PRIMARY\s+KEY\s*\(([^)]+)\)", normalized_item, re.IGNORECASE)
                if pk_match:
                    for col_name in pk_match.group(1).split(","):
                        pk_cols.add(col_name.strip().strip('"'))
                fk_match = re.search(
                    r"FOREIGN\s+KEY\s*\(([^)]+)\)\s+REFERENCES\s+([A-Za-z0-9_]+)\s*\(([^)]+)\)",
                    normalized_item,
                    re.IGNORECASE,
                )
                if fk_match:
                    fk_col = fk_match.group(1).strip().strip('"')
                    target_table = fk_match.group(2).strip().strip('"')
                    target_col = fk_match.group(3).strip().strip('"')
                    table.foreign_keys.add((fk_col, target_table, target_col))
                continue

            col_match = re.match(
                r'^"?([A-Za-z0-9_]+)"?\s+'
                r"(VARCHAR\(\d+\)|VARCHAR|INTEGER|INT|DOUBLE\s+PRECISION|FLOAT|BOOLEAN|TIMESTAMPTZ|TIMESTAMP(?:\s+WITH\s+TIME\s+ZONE)?|TEXT|JSONB|JSON)"
                r"(.*)$",
                normalized_item,
                re.IGNORECASE,
            )
            if not col_match:
                raise ValueError(f"Unable to parse SQL column definition in `{table_name}`: {normalized_item}")

            col_name = col_match.group(1)
            col_type = normalize_type_name(col_match.group(2))
            rest = col_match.group(3)
            rest_upper = rest.upper()

            is_pk = "PRIMARY KEY" in rest_upper
            if is_pk:
                pk_cols.add(col_name)
            is_uk = bool(re.search(r"\bUNIQUE\b", rest_upper))
            if is_uk:
                single_uniques.add(col_name)

            nullable = not (is_pk or "NOT NULL" in rest_upper)

            ref_match = re.search(
                r"REFERENCES\s+([A-Za-z0-9_]+)\s*\(([^)]+)\)",
                rest,
                re.IGNORECASE,
            )
            if ref_match:
                table.foreign_keys.add(
                    (col_name, ref_match.group(1).strip(), ref_match.group(2).strip())
                )

            pending_cols.append((col_name, col_type, nullable))

        fk_cols = {fk[0] for fk in table.foreign_keys}
        for col_name, col_type, nullable in pending_cols:
            is_pk = col_name in pk_cols
            table.columns[col_name] = ColumnSchema(
                name=col_name,
                data_type=col_type,
                nullable=False if is_pk else nullable,
                is_pk=is_pk,
                is_fk=col_name in fk_cols,
                is_uk=col_name in single_uniques,
            )
        tables[table_name] = table

    return tables


def load_orm_schema() -> dict[str, TableSchema]:
    """Load structured TableSchema objects from SQLAlchemy Base.metadata."""
    backend_str = str(BACKEND_DIR)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)
    from app.infrastructure.database.models import Base  # noqa: PLC0415

    tables: dict[str, TableSchema] = {}
    for table_name, sa_table in Base.metadata.tables.items():
        table = TableSchema(name=table_name)
        single_uniques: set[str] = {col.name for col in sa_table.columns if col.unique}
        for constraint in sa_table.constraints:
            if isinstance(constraint, UniqueConstraint):
                cols = tuple(c.name for c in constraint.columns)
                if len(cols) == 1:
                    single_uniques.add(cols[0])
                elif len(cols) > 1:
                    table.composite_uniques.add(cols)

        for col in sa_table.columns:
            for fk in col.foreign_keys:
                table.foreign_keys.add((col.name, fk.column.table.name, fk.column.name))
            table.columns[col.name] = ColumnSchema(
                name=col.name,
                data_type=_normalize_sa_type(col.type),
                nullable=bool(col.nullable),
                is_pk=bool(col.primary_key),
                is_fk=bool(col.foreign_keys),
                is_uk=col.name in single_uniques,
            )
        tables[table_name] = table
    return tables


def parse_erd_schema(erd_path: Path) -> dict[str, TableSchema]:
    """Parse `docs/diagrams/generated/erd.mmd` into structured TableSchema objects."""
    lines = erd_path.read_text(encoding="utf-8").splitlines()
    tables: dict[str, TableSchema] = {}
    current_table: TableSchema | None = None

    entity_start_re = re.compile(r"^\s*([A-Za-z0-9_]+)\s*\{\s*$")
    col_re = re.compile(
        r'^\s*([A-Za-z0-9_()]+)\s+([A-Za-z0-9_]+)(?:\s+([A-Z,]+))?\s+"(NOT NULL|NULL)"\s*$'
    )
    rel_re = re.compile(
        r'^\s*([A-Za-z0-9_]+)\s+[|}{o.]+--[|}{o.]+\s+([A-Za-z0-9_]+)\s*:\s*"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)"\s*$'
    )
    comp_uk_re = re.compile(r"^\s*%%\s*UK:\s*([A-Za-z0-9_]+)\(([^)]+)\)\s*$")

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        comp_uk = comp_uk_re.match(stripped)
        if comp_uk:
            tname = comp_uk.group(1)
            cols = tuple(c.strip() for c in comp_uk.group(2).split(","))
            if tname in tables:
                tables[tname].composite_uniques.add(cols)
            continue

        if stripped.startswith("%%") or stripped == "erDiagram":
            continue

        if current_table is None:
            ent_match = entity_start_re.match(line)
            if ent_match:
                tname = ent_match.group(1)
                current_table = TableSchema(name=tname)
                tables[tname] = current_table
                continue

            rel_match = rel_re.match(line)
            if rel_match:
                parent_table = rel_match.group(1)
                child_table = rel_match.group(2)
                fk_col = rel_match.group(3)
                target_table = rel_match.group(4)
                target_col = rel_match.group(5)
                if target_table != parent_table:
                    raise ValueError(
                        f"ERD relationship mismatch in `{line}`: `{parent_table}` != `{target_table}`"
                    )
                if child_table not in tables:
                    raise ValueError(f"ERD relationship references unknown table `{child_table}`")
                tables[child_table].foreign_keys.add((fk_col, target_table, target_col))
                continue

            raise ValueError(f"Unrecognized ERD line outside entity block: `{line}`")
        else:
            if stripped == "}":
                current_table = None
                continue
            col_match = col_re.match(line)
            if not col_match:
                raise ValueError(f"Unable to parse ERD column in `{current_table.name}`: `{line}`")
            col_type = normalize_type_name(col_match.group(1))
            col_name = col_match.group(2)
            key_tokens = set((col_match.group(3) or "").split(",")) - {""}
            nullability = col_match.group(4)
            current_table.columns[col_name] = ColumnSchema(
                name=col_name,
                data_type=col_type,
                nullable=(nullability == "NULL"),
                is_pk=("PK" in key_tokens),
                is_fk=("FK" in key_tokens),
                is_uk=("UK" in key_tokens),
            )

    if current_table is not None:
        raise ValueError(f"Unclosed ERD entity block `{current_table.name}`")

    return tables


def compare_schemas(
    label_a: str,
    schema_a: dict[str, TableSchema],
    label_b: str,
    schema_b: dict[str, TableSchema],
) -> list[str]:
    """Compare two TableSchema maps and return human-readable drift error strings."""
    errors: list[str] = []
    tables_a = set(schema_a.keys())
    tables_b = set(schema_b.keys())

    if tables_a != tables_b:
        missing = sorted(tables_a - tables_b)
        extra = sorted(tables_b - tables_a)
        if missing:
            errors.append(f"[{label_a} vs {label_b}] Missing tables in {label_b}: {missing}")
        if extra:
            errors.append(f"[{label_a} vs {label_b}] Extra tables in {label_b}: {extra}")

    for tname in sorted(tables_a & tables_b):
        ta = schema_a[tname]
        tb = schema_b[tname]

        cols_a = set(ta.columns.keys())
        cols_b = set(tb.columns.keys())
        if cols_a != cols_b:
            missing_cols = sorted(cols_a - cols_b)
            extra_cols = sorted(cols_b - cols_a)
            if missing_cols:
                errors.append(f"[{label_a} vs {label_b}] Table `{tname}` missing columns in {label_b}: {missing_cols}")
            if extra_cols:
                errors.append(f"[{label_a} vs {label_b}] Table `{tname}` extra columns in {label_b}: {extra_cols}")

        for cname in sorted(cols_a & cols_b):
            ca = ta.columns[cname]
            cb = tb.columns[cname]
            if ca.data_type != cb.data_type:
                errors.append(
                    f"[{label_a} vs {label_b}] `{tname}.{cname}` type drift: {ca.data_type} != {cb.data_type}"
                )
            if ca.nullable != cb.nullable:
                errors.append(
                    f"[{label_a} vs {label_b}] `{tname}.{cname}` nullability drift: nullable={ca.nullable} != {cb.nullable}"
                )
            if ca.is_pk != cb.is_pk:
                errors.append(
                    f"[{label_a} vs {label_b}] `{tname}.{cname}` PK drift: {ca.is_pk} != {cb.is_pk}"
                )
            if ca.is_fk != cb.is_fk:
                errors.append(
                    f"[{label_a} vs {label_b}] `{tname}.{cname}` FK drift: {ca.is_fk} != {cb.is_fk}"
                )
            if ca.is_uk != cb.is_uk:
                errors.append(
                    f"[{label_a} vs {label_b}] `{tname}.{cname}` UK drift: {ca.is_uk} != {cb.is_uk}"
                )

        if ta.foreign_keys != tb.foreign_keys:
            errors.append(
                f"[{label_a} vs {label_b}] Table `{tname}` FK target drift: "
                f"{sorted(ta.foreign_keys)} != {sorted(tb.foreign_keys)}"
            )

        if ta.composite_uniques != tb.composite_uniques:
            errors.append(
                f"[{label_a} vs {label_b}] Table `{tname}` composite UK drift: "
                f"{sorted(ta.composite_uniques)} != {sorted(tb.composite_uniques)}"
            )

    return errors


def main() -> int:
    missing = [p for p in (SQL_PATH, MODELS_PATH, GENERATED_ERD_PATH) if not p.exists()]
    if missing:
        print("[ERROR] Missing required schema/ERD artifacts:", file=sys.stderr)
        for path in missing:
            print(f"  - {path}", file=sys.stderr)
        return 1

    try:
        sql_schema = parse_sql_schema(SQL_PATH)
        orm_schema = load_orm_schema()
        erd_schema = parse_erd_schema(GENERATED_ERD_PATH)
    except Exception as exc:
        print(f"[ERROR] Failed to parse schema artifact: {exc}", file=sys.stderr)
        return 1

    errors: list[str] = []
    errors.extend(compare_schemas("SQL", sql_schema, "ORM", orm_schema))
    errors.extend(compare_schemas("ORM", orm_schema, "ERD", erd_schema))

    if errors:
        print("[FAIL] Schema/ERD parity drift detected:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    total_cols = sum(len(t.columns) for t in orm_schema.values())
    total_fks = sum(len(t.foreign_keys) for t in orm_schema.values())
    print(
        f"[OK] Verified 100% column, type, PK, FK, UK, and nullability parity across "
        f"SQL migration, SQLAlchemy ORM, and generated ERD ({len(orm_schema)} tables, "
        f"{total_cols} columns, {total_fks} foreign keys)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
