import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import MetaData, Table, insert, inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.open_data.interface import NormalizedSkill, OccupationMatch

logger = logging.getLogger(__name__)


class OpenDataCacheRepository:
    """Caches ESCO skills and occupations in SQLAlchemy tables when db is given, or in-memory otherwise."""

    def __init__(self, db: Session | None = None) -> None:
        self._db = db
        self._skill_by_query: dict[str, NormalizedSkill] = {}
        self._skill_by_uri: dict[str, NormalizedSkill] = {}
        self._occupation_by_query: dict[str, list[OccupationMatch]] = {}
        self._occupation_skills: dict[str, list[str]] = {}
        self._tables_cache: dict[str, Table | None] = {}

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

    def get_skill(self, query_or_alias: str) -> NormalizedSkill | None:
        key = query_or_alias.strip().lower()
        if not key:
            return None
        if key in self._skill_by_query:
            return self._skill_by_query[key]

        table = self._get_table("skills")
        if table is not None and self._db is not None:
            try:
                label_col = self._pick_column(table, ["preferred_label", "label", "name", "title"])
                uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
                type_col = self._pick_column(table, ["skill_type", "type"])
                alias_col = self._pick_column(table, ["alt_labels_json", "alt_labels", "aliases"])
                source_col = self._pick_column(table, ["provider_source", "source", "provider"])

                if label_col and uri_col:
                    rows = self._db.execute(select(table)).mappings().all()
                    for row in rows:
                        pref = str(row.get(label_col) or "").strip()
                        uri = str(row.get(uri_col) or "").strip()
                        raw_aliases = row.get(alias_col) if alias_col else []
                        aliases = self._parse_aliases(raw_aliases)
                        if pref.lower() == key or key in [a.lower() for a in aliases]:
                            skill = NormalizedSkill(
                                raw_name=query_or_alias,
                                uri=uri,
                                preferred_label=pref,
                                skill_type=str(row.get(type_col) or "skill/competence") if type_col else "skill/competence",
                                aliases=aliases,
                                source=str(row.get(source_col) or "cache") if source_col else "cache",
                                confidence=1.0,
                            )
                            self._skill_by_query[key] = skill
                            if uri:
                                self._skill_by_uri[uri] = skill
                            return skill
            except SQLAlchemyError as exc:
                logger.warning("Failed reading skill cache from DB (%s).", type(exc).__name__)
        return None

    def get_skill_by_uri(self, uri: str) -> NormalizedSkill | None:
        cleaned = uri.strip()
        if not cleaned:
            return None
        if cleaned in self._skill_by_uri:
            return self._skill_by_uri[cleaned]

        table = self._get_table("skills")
        if table is not None and self._db is not None:
            try:
                uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
                label_col = self._pick_column(table, ["preferred_label", "label", "name", "title"])
                type_col = self._pick_column(table, ["skill_type", "type"])
                alias_col = self._pick_column(table, ["alt_labels_json", "alt_labels", "aliases"])
                source_col = self._pick_column(table, ["provider_source", "source", "provider"])

                if uri_col and label_col:
                    stmt = select(table).where(table.c[uri_col] == cleaned)
                    row = self._db.execute(stmt).mappings().first()
                    if row:
                        skill = NormalizedSkill(
                            raw_name=str(row.get(label_col) or ""),
                            uri=cleaned,
                            preferred_label=str(row.get(label_col) or ""),
                            skill_type=str(row.get(type_col) or "skill/competence") if type_col else "skill/competence",
                            aliases=self._parse_aliases(row.get(alias_col) if alias_col else []),
                            source=str(row.get(source_col) or "cache") if source_col else "cache",
                            confidence=1.0,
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

            existing = self._db.execute(
                select(table).where(table.c[uri_col] == skill.uri)
            ).first()
            if existing is not None:
                return

            values: dict[str, Any] = {
                uri_col: skill.uri,
                label_col: skill.preferred_label,
            }
            self._maybe_populate_pk(table, values)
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
            if "cached_at" in table.c:
                values["cached_at"] = datetime.now(UTC)

            self._db.execute(insert(table).values(**values))
            self._db.flush()
        except SQLAlchemyError as exc:
            logger.warning("Failed writing skill cache to DB (%s).", type(exc).__name__)
            try:
                self._db.rollback()
            except SQLAlchemyError:
                pass

    def get_occupations(self, query: str) -> list[OccupationMatch]:
        key = query.strip().lower()
        if not key:
            return []
        if key in self._occupation_by_query:
            return list(self._occupation_by_query[key])

        table = self._get_table("occupations")
        if table is not None and self._db is not None:
            try:
                uri_col = self._pick_column(table, ["canonical_uri", "esco_uri", "uri"])
                label_col = self._pick_column(table, ["preferred_label", "title", "name", "label"])
                desc_col = self._pick_column(table, ["description", "summary"])
                source_col = self._pick_column(table, ["provider_source", "source", "provider"])
                if uri_col and label_col:
                    rows = self._db.execute(select(table)).mappings().all()
                    matches: list[OccupationMatch] = []
                    for row in rows:
                        label = str(row.get(label_col) or "")
                        if key in label.lower():
                            matches.append(
                                OccupationMatch(
                                    uri=str(row.get(uri_col) or ""),
                                    preferred_label=label,
                                    description=str(row.get(desc_col) or "") if desc_col else "",
                                    source=str(row.get(source_col) or "cache") if source_col else "cache",
                                )
                            )
                    if matches:
                        self._occupation_by_query[key] = matches
                        return matches
            except SQLAlchemyError as exc:
                logger.warning("Failed reading occupations from DB (%s).", type(exc).__name__)
        return []

    def save_occupations(self, query: str, occupations: list[OccupationMatch]) -> None:
        key = query.strip().lower()
        if key:
            self._occupation_by_query[key] = list(occupations)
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
                existing = self._db.execute(
                    select(occ_table).where(occ_table.c[uri_col] == occ.uri)
                ).mappings().first()
                if existing is not None:
                    continue
                values: dict[str, Any] = {
                    uri_col: occ.uri,
                    label_col: occ.preferred_label,
                }
                self._maybe_populate_pk(occ_table, values)
                if desc_col:
                    values[desc_col] = occ.description
                if source_col:
                    values[source_col] = occ.source
                if "cached_at" in occ_table.c:
                    values["cached_at"] = datetime.now(UTC)
                self._db.execute(insert(occ_table).values(**values))
            self._db.flush()
        except SQLAlchemyError as exc:
            logger.warning("Failed writing occupations to DB (%s).", type(exc).__name__)
            try:
                self._db.rollback()
            except SQLAlchemyError:
                pass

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
