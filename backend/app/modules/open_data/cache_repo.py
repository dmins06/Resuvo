import contextlib
import json
import logging
import re
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import MetaData, Table, insert, inspect, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.modules.open_data.interface import (
    NormalizedSkill,
    OccupationMatch,
    _slugify_identifier,
)
from app.modules.open_data.offline_fixture import OFFLINE_SOURCE_LABEL

logger = logging.getLogger(__name__)

_UUID_RE = re.compile(
    r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _extract_external_id(uri: str) -> str | None:
    if not uri:
        return None
    match = _UUID_RE.search(uri)
    if match:
        return match.group(1).lower()
    parsed = urlparse(uri)
    if parsed.scheme in {"http", "https"} and parsed.path:
        segment = parsed.path.rstrip("/").rsplit("/", 1)[-1].strip()
        return segment or None
    return None


class OpenDataCacheRepository:
    """Caches open-data skills and occupations with TTL expiration in SQLAlchemy or memory."""

    def __init__(self, db: Session | None = None, ttl_seconds: int | None = None) -> None:
        self._db = db
        self._ttl_seconds = (
            int(get_settings().OPEN_DATA_CACHE_TTL_SECONDS)
            if ttl_seconds is None
            else int(ttl_seconds)
        )
        self._skill_by_query: dict[str, NormalizedSkill] = {}
        self._skill_by_uri: dict[str, NormalizedSkill] = {}
        self._occupation_by_query: dict[str, tuple[datetime, list[OccupationMatch]]] = {}
        self._occupation_skills: dict[str, list[str]] = {}
        self._tables_cache: dict[str, Table | None] = {}

    @property
    def ttl_seconds(self) -> int:
        return self._ttl_seconds

    def _is_expired(self, timestamp: datetime | None) -> bool:
        if self._ttl_seconds <= 0:
            return True
        ts = _ensure_utc(timestamp)
        if ts is None:
            return True
        return (datetime.now(UTC) - ts).total_seconds() >= self._ttl_seconds

    def _get_table(self, table_name: str) -> Table | None:
        if self._db is None:
            return None
        if table_name in self._tables_cache:
            return self._tables_cache[table_name]
        try:
            conn = self._db.connection()
            inspector = inspect(conn)
            if not inspector.has_table(table_name):
                self._tables_cache[table_name] = None
                return None
            metadata = MetaData()
            table = Table(table_name, metadata, autoload_with=conn)
            self._tables_cache[table_name] = table
            return table
        except SQLAlchemyError:
            self._tables_cache[table_name] = None
            return None

    @staticmethod
    def _pick_column(table: Table, candidates: list[str]) -> str | None:
        col_names = set(table.c.keys())
        for name in candidates:
            if name in col_names:
                return name
        return None

    @staticmethod
    def _hydrate_skill(
        row: Mapping[str, Any],
        raw_name: str,
        uri_col: str,
        label_col: str,
        type_col: str | None,
        alias_col: str | None,
        source_col: str | None,
        aliases: list[str] | None = None,
    ) -> NormalizedSkill:
        stored_uri = str(row.get(uri_col) or "").strip()
        pref = str(row.get(label_col) or "").strip()
        source = str(row.get(source_col) or "cache") if source_col else "cache"
        dataset_version = str(row.get("dataset_version") or "")
        cached_at = _ensure_utc(row.get("cached_at")) or datetime.now(UTC)
        is_fallback = source == OFFLINE_SOURCE_LABEL
        is_official = (not is_fallback) and stored_uri.startswith(("http://", "https://"))
        canonical_uri = stored_uri if is_official else None
        internal_id = (
            stored_uri
            if stored_uri.startswith("urn:")
            else f"urn:resuvo:skill:{_slugify_identifier(pref or raw_name)}"
        )
        parsed_aliases = (
            aliases
            if aliases is not None
            else OpenDataCacheRepository._parse_aliases(row.get(alias_col) if alias_col else [])
        )

        return NormalizedSkill(
            internal_id=internal_id,
            external_id=_extract_external_id(stored_uri) if is_official else None,
            canonical_uri=canonical_uri,
            uri=stored_uri or internal_id,
            raw_name=raw_name,
            preferred_label=pref,
            aliases=parsed_aliases,
            language="en",
            skill_type=str(row.get(type_col) or "skill/competence") if type_col else "skill/competence",
            source=source,
            dataset_version=dataset_version,
            retrieved_at=cached_at,
            confidence=1.0,
            is_fallback=is_fallback,
        )

    def get_skill(self, query_or_alias: str) -> NormalizedSkill | None:
        key = query_or_alias.strip().lower()
        if not key:
            return None

        in_mem = self._skill_by_query.get(key)
        if in_mem is not None:
            if not self._is_expired(in_mem.retrieved_at):
                return in_mem
            self._skill_by_query.pop(key, None)

        table = self._get_table("skills")
        if table is not None and self._db is not None:
            try:
                label_col = self._pick_column(table, ["preferred_label", "label", "name", "title"])
                uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
                type_col = self._pick_column(table, ["skill_type", "type"])
                alias_col = self._pick_column(table, ["alt_labels_json", "alt_labels", "aliases"])
                source_col = self._pick_column(table, ["provider_source", "source", "provider"])
                has_cached_at = "cached_at" in table.c

                if label_col and uri_col:
                    rows = self._db.execute(select(table)).mappings().all()
                    for row in rows:
                        if has_cached_at and self._is_expired(row.get("cached_at")):
                            continue
                        pref = str(row.get(label_col) or "").strip()
                        raw_aliases = row.get(alias_col) if alias_col else []
                        aliases = self._parse_aliases(raw_aliases)
                        if pref.lower() == key or key in [a.lower() for a in aliases]:
                            skill = self._hydrate_skill(
                                row=row,
                                raw_name=query_or_alias,
                                uri_col=uri_col,
                                label_col=label_col,
                                type_col=type_col,
                                alias_col=alias_col,
                                source_col=source_col,
                                aliases=aliases,
                            )
                            self._skill_by_query[key] = skill
                            if skill.uri:
                                self._skill_by_uri[skill.uri] = skill
                            return skill
            except SQLAlchemyError as exc:
                logger.warning("Failed reading skill cache from DB (%s).", type(exc).__name__)
        return None

    def get_skill_by_uri(self, uri: str) -> NormalizedSkill | None:
        cleaned = uri.strip()
        if not cleaned:
            return None

        in_mem = self._skill_by_uri.get(cleaned)
        if in_mem is not None:
            if not self._is_expired(in_mem.retrieved_at):
                return in_mem
            self._skill_by_uri.pop(cleaned, None)

        table = self._get_table("skills")
        if table is not None and self._db is not None:
            try:
                uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
                label_col = self._pick_column(table, ["preferred_label", "label", "name", "title"])
                type_col = self._pick_column(table, ["skill_type", "type"])
                alias_col = self._pick_column(table, ["alt_labels_json", "alt_labels", "aliases"])
                source_col = self._pick_column(table, ["provider_source", "source", "provider"])
                has_cached_at = "cached_at" in table.c

                if uri_col and label_col:
                    stmt = select(table).where(table.c[uri_col] == cleaned)
                    row = self._db.execute(stmt).mappings().first()
                    if row:
                        if has_cached_at and self._is_expired(row.get("cached_at")):
                            return None
                        skill = self._hydrate_skill(
                            row=row,
                            raw_name=str(row.get(label_col) or ""),
                            uri_col=uri_col,
                            label_col=label_col,
                            type_col=type_col,
                            alias_col=alias_col,
                            source_col=source_col,
                        )
                        self._skill_by_uri[cleaned] = skill
                        return skill
            except SQLAlchemyError as exc:
                logger.warning("Failed reading skill by URI from DB (%s).", type(exc).__name__)
        return None

    @staticmethod
    def _maybe_populate_pk(table: Table, values: dict[str, Any]) -> None:
        if "id" in table.c:
            col_type = str(table.c["id"].type).lower()
            if "int" not in col_type:
                values["id"] = str(uuid.uuid4())

    def save_skill(self, query_or_alias: str, skill: NormalizedSkill) -> None:
        key = query_or_alias.strip().lower()
        if key:
            self._skill_by_query[key] = skill
        if skill.preferred_label:
            self._skill_by_query[skill.preferred_label.strip().lower()] = skill
        if skill.uri:
            self._skill_by_uri[skill.uri] = skill

        table = self._get_table("skills")
        if table is None or self._db is None:
            return

        try:
            uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
            label_col = self._pick_column(table, ["preferred_label", "label", "name", "title"])
            if not uri_col or not label_col:
                return

            values: dict[str, Any] = {
                label_col: skill.preferred_label,
            }
            type_col = self._pick_column(table, ["skill_type", "type"])
            if type_col:
                values[type_col] = skill.skill_type
            alias_col = self._pick_column(table, ["alt_labels_json", "alt_labels", "aliases"])
            if alias_col:
                col_type = str(table.c[alias_col].type).lower()
                values[alias_col] = skill.aliases if "json" in col_type else json.dumps(skill.aliases)
            source_col = self._pick_column(table, ["provider_source", "source", "provider"])
            if source_col:
                values[source_col] = skill.source
            if "dataset_version" in table.c and skill.dataset_version:
                values["dataset_version"] = skill.dataset_version
            if "cached_at" in table.c:
                values["cached_at"] = _ensure_utc(skill.retrieved_at) or datetime.now(UTC)

            existing = self._db.execute(
                select(table).where(table.c[uri_col] == skill.uri)
            ).first()
            if existing is not None:
                self._db.execute(
                    update(table).where(table.c[uri_col] == skill.uri).values(**values)
                )
            else:
                values[uri_col] = skill.uri
                self._maybe_populate_pk(table, values)
                self._db.execute(insert(table).values(**values))
            self._db.flush()
        except SQLAlchemyError as exc:
            logger.warning("Failed writing skill cache to DB (%s).", type(exc).__name__)
            with contextlib.suppress(SQLAlchemyError):
                self._db.rollback()

    def get_occupations(self, query: str) -> list[OccupationMatch]:
        key = query.strip().lower()
        if not key:
            return []

        in_mem = self._occupation_by_query.get(key)
        if in_mem is not None:
            cached_at, matches = in_mem
            if not self._is_expired(cached_at):
                return list(matches)
            self._occupation_by_query.pop(key, None)

        table = self._get_table("occupations")
        if table is not None and self._db is not None:
            try:
                uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
                label_col = self._pick_column(table, ["preferred_label", "title", "name", "label"])
                desc_col = self._pick_column(table, ["description", "summary"])
                source_col = self._pick_column(table, ["provider_source", "source", "provider"])
                has_cached_at = "cached_at" in table.c

                if uri_col and label_col:
                    rows = self._db.execute(select(table)).mappings().all()
                    matches_db: list[OccupationMatch] = []
                    for row in rows:
                        if has_cached_at and self._is_expired(row.get("cached_at")):
                            continue
                        label = str(row.get(label_col) or "")
                        if key in label.lower():
                            stored_uri = str(row.get(uri_col) or "").strip()
                            source = str(row.get(source_col) or "cache") if source_col else "cache"
                            is_fallback = source == OFFLINE_SOURCE_LABEL
                            is_official = (not is_fallback) and stored_uri.startswith(("http://", "https://"))
                            internal_id = (
                                stored_uri
                                if stored_uri.startswith("urn:")
                                else f"urn:resuvo:occupation:{_slugify_identifier(label)}"
                            )
                            cached_at_val = _ensure_utc(row.get("cached_at")) or datetime.now(UTC)
                            matches_db.append(
                                OccupationMatch(
                                    internal_id=internal_id,
                                    canonical_uri=stored_uri if is_official else None,
                                    uri=stored_uri or internal_id,
                                    preferred_label=label,
                                    description=str(row.get(desc_col) or "") if desc_col else "",
                                    language="en",
                                    source=source,
                                    dataset_version=str(row.get("dataset_version") or ""),
                                    retrieved_at=cached_at_val,
                                    is_fallback=is_fallback,
                                )
                            )
                    if matches_db:
                        self._occupation_by_query[key] = (datetime.now(UTC), matches_db)
                        return matches_db
            except SQLAlchemyError as exc:
                logger.warning("Failed reading occupations from DB (%s).", type(exc).__name__)
        return []

    def save_occupations(self, query: str, occupations: list[OccupationMatch]) -> None:
        key = query.strip().lower()
        now = datetime.now(UTC)
        if key:
            self._occupation_by_query[key] = (now, list(occupations))
        for occ in occupations:
            if occ.matched_skills:
                self._occupation_skills[occ.uri] = list(occ.matched_skills)

        occ_table = self._get_table("occupations")
        if occ_table is None or self._db is None:
            return

        try:
            uri_col = self._pick_column(occ_table, ["canonical_uri", "esco_uri", "uri"])
            label_col = self._pick_column(occ_table, ["preferred_label", "title", "name", "label"])
            if not uri_col or not label_col:
                return

            desc_col = self._pick_column(occ_table, ["description", "summary"])
            source_col = self._pick_column(occ_table, ["provider_source", "source", "provider"])

            for occ in occupations:
                values: dict[str, Any] = {
                    label_col: occ.preferred_label,
                }
                if desc_col:
                    values[desc_col] = occ.description
                if source_col:
                    values[source_col] = occ.source
                if "dataset_version" in occ_table.c and occ.dataset_version:
                    values["dataset_version"] = occ.dataset_version
                if "cached_at" in occ_table.c:
                    values["cached_at"] = _ensure_utc(occ.retrieved_at) or now

                existing = self._db.execute(
                    select(occ_table).where(occ_table.c[uri_col] == occ.uri)
                ).mappings().first()
                if existing is not None:
                    self._db.execute(
                        update(occ_table).where(occ_table.c[uri_col] == occ.uri).values(**values)
                    )
                else:
                    values[uri_col] = occ.uri
                    self._maybe_populate_pk(occ_table, values)
                    self._db.execute(insert(occ_table).values(**values))
            self._db.flush()
        except SQLAlchemyError as exc:
            logger.warning("Failed writing occupations to DB (%s).", type(exc).__name__)
            with contextlib.suppress(SQLAlchemyError):
                self._db.rollback()

    @staticmethod
    def _parse_aliases(raw: Any) -> list[str]:
        if isinstance(raw, list):
            return [str(x).strip() for x in raw if str(x).strip()]
        if isinstance(raw, str) and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except ValueError:
                return [part.strip() for part in raw.split(",") if part.strip()]
        return []
