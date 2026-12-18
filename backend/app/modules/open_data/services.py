from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from app.config.settings import Settings
from app.modules.open_data.cache_repo import OpenDataCacheRepository
from app.modules.open_data.esco_provider import ESCOProvider
from app.modules.open_data.interface import (
    NormalizedSkill,
    OccupationMatch,
    OpenDataProvider,
)
from app.modules.open_data.offline_fixture import (
    OFFLINE_DATASET_VERSION,
    OFFLINE_SOURCE_LABEL,
    get_all_offline_occupations,
    search_offline_skills,
)
from app.modules.open_data.registry import OpenDataProviderRegistry


class DataValidationService:
    """Validates canonical URIs, labels, and provenance invariants for open-data records."""

    @staticmethod
    def is_valid_uri(uri: str) -> bool:
        cleaned = (uri or "").strip()
        return cleaned.startswith(("http://", "https://", "urn:")) and len(cleaned) > 10

    @staticmethod
    def _has_valid_provenance(record: NormalizedSkill | OccupationMatch) -> bool:
        if record.is_fallback and record.canonical_uri is not None:
            return False
        return record.canonical_uri is None or record.canonical_uri.startswith(("http://", "https://"))

    def validate_skill(self, skill: NormalizedSkill) -> bool:
        if not skill.preferred_label or not skill.preferred_label.strip():
            return False
        if not skill.raw_name or not skill.raw_name.strip():
            return False
        if not self.is_valid_uri(skill.uri):
            return False
        return self._has_valid_provenance(skill)

    def validate_occupation(self, occupation: OccupationMatch) -> bool:
        if not occupation.preferred_label or not occupation.preferred_label.strip():
            return False
        if not self.is_valid_uri(occupation.uri):
            return False
        return self._has_valid_provenance(occupation)


class SkillNormalizationService:
    """Normalizes raw skill strings via cache -> OpenDataProvider -> offline fallback."""

    def __init__(
        self,
        provider: OpenDataProvider | None = None,
        cache_repo: OpenDataCacheRepository | None = None,
        validator: DataValidationService | None = None,
        provider_key: str | None = None,
        registry: OpenDataProviderRegistry | None = None,
        settings: Settings | None = None,
    ) -> None:
        if provider is not None:
            self._provider = provider
        else:
            resolved_registry = registry or OpenDataProviderRegistry()
            self._provider = resolved_registry.get_provider(name=provider_key, settings=settings)
        self._cache = cache_repo or OpenDataCacheRepository()
        self._validator = validator or DataValidationService()

    def normalize_skill(self, raw_skill: str) -> NormalizedSkill | None:
        cleaned = (raw_skill or "").strip()
        if not cleaned:
            return None

        cached = self._cache.get_skill(cleaned)
        if cached is not None and self._validator.validate_skill(cached):
            return cached.model_copy(update={"raw_name": cleaned})

        results = self._provider.search_skill(cleaned)
        valid_candidates = [s for s in results if self._validator.validate_skill(s)]

        if not valid_candidates:
            fallback_candidates = search_offline_skills(cleaned, limit=3)
            valid_candidates = [s for s in fallback_candidates if self._validator.validate_skill(s)]

        if not valid_candidates:
            return None

        best = valid_candidates[0].model_copy(update={"raw_name": cleaned})
        self._cache.save_skill(cleaned, best)
        return best

    def normalize_skills(
        self,
        raw_skills: Sequence[str],
    ) -> tuple[list[NormalizedSkill], dict[str, Any]]:
        normalized: list[NormalizedSkill] = []
        seen_uris: set[str] = set()

        for raw in raw_skills:
            skill = self.normalize_skill(raw)
            if skill is None:
                continue
            dedup_key = skill.uri or skill.preferred_label.lower()
            if dedup_key in seen_uris:
                continue
            seen_uris.add(dedup_key)
            normalized.append(skill)

        live_items = [
            s for s in normalized if not s.is_fallback and s.source != OFFLINE_SOURCE_LABEL
        ]
        fallback_items = [
            s for s in normalized if s.is_fallback or s.source == OFFLINE_SOURCE_LABEL
        ]
        live_count = len(live_items)
        fallback_count = len(fallback_items)
        mixed_sources = live_count > 0 and fallback_count > 0

        if mixed_sources:
            overall_source = "esco_mixed"
            version = f"{self._provider.dataset_version}+{OFFLINE_DATASET_VERSION}"
        elif live_count > 0:
            if any(s.source == ESCOProvider.LIVE_SOURCE_LABEL for s in live_items):
                overall_source = ESCOProvider.LIVE_SOURCE_LABEL
            else:
                overall_source = live_items[0].source
            version = self._provider.dataset_version
        elif fallback_count > 0:
            overall_source = OFFLINE_SOURCE_LABEL
            version = OFFLINE_DATASET_VERSION
        else:
            overall_source = getattr(self._provider, "last_source", OFFLINE_SOURCE_LABEL)
            version = self._provider.dataset_version

        provenance: dict[str, Any] = {
            "source": overall_source,
            "dataset_version": version,
            "provider": self._provider.provider_name,
            "live_count": live_count,
            "fallback_count": fallback_count,
            "mixed_sources": mixed_sources,
        }
        return normalized, provenance


class OccupationMappingService:
    """Maps normalized or raw skills to relevant ESCO-aligned occupations."""

    def __init__(
        self,
        provider: OpenDataProvider | None = None,
        cache_repo: OpenDataCacheRepository | None = None,
        validator: DataValidationService | None = None,
        provider_key: str | None = None,
        registry: OpenDataProviderRegistry | None = None,
        settings: Settings | None = None,
    ) -> None:
        if provider is not None:
            self._provider = provider
        else:
            resolved_registry = registry or OpenDataProviderRegistry()
            self._provider = resolved_registry.get_provider(name=provider_key, settings=settings)
        self._cache = cache_repo or OpenDataCacheRepository()
        self._validator = validator or DataValidationService()

    def map_skills_to_occupations(
        self,
        skills: Sequence[NormalizedSkill | str],
        top_k: int = 5,
    ) -> list[OccupationMatch]:
        skill_labels: list[str] = []
        for item in skills:
            if isinstance(item, NormalizedSkill):
                skill_labels.append(item.preferred_label.strip().lower())
            elif isinstance(item, str) and item.strip():
                skill_labels.append(item.strip().lower())

        skill_set = set(skill_labels)
        if not skill_set:
            return []

        now = datetime.now(UTC)
        matches: list[OccupationMatch] = []
        for occ in get_all_offline_occupations():
            essential_l = {s.lower(): s for s in occ.essential_skills}
            optional_l = {s.lower(): s for s in occ.optional_skills}

            matched_essential = [orig for low, orig in essential_l.items() if low in skill_set]
            matched_optional = [orig for low, orig in optional_l.items() if low in skill_set]
            matched_all = matched_essential + matched_optional

            if not matched_all:
                continue

            essential_ratio = len(matched_essential) / max(1, len(occ.essential_skills))
            optional_ratio = len(matched_optional) / max(1, len(occ.optional_skills))
            weighted_score = (0.75 * essential_ratio + 0.25 * optional_ratio) * 100.0

            candidate = OccupationMatch(
                internal_id=occ.uri,
                canonical_uri=None,
                uri=occ.uri,
                preferred_label=occ.preferred_label,
                description=occ.description,
                matched_skills=matched_all,
                match_score=round(min(100.0, weighted_score), 2),
                language="en",
                source=OFFLINE_SOURCE_LABEL,
                dataset_version=OFFLINE_DATASET_VERSION,
                retrieved_at=now,
                is_fallback=True,
            )
            if self._validator.validate_occupation(candidate):
                matches.append(candidate)

        matches.sort(key=lambda m: (-m.match_score, -len(m.matched_skills), m.preferred_label))
        top_matches = matches[:top_k]

        if not top_matches and skill_labels:
            fallback_query = " ".join(skill_labels[:3])
            cached = self._cache.get_occupations(fallback_query)
            if cached:
                return [m for m in cached if self._validator.validate_occupation(m)][:top_k]
            provider_matches = self._provider.search_occupation(fallback_query)
            valid = [m for m in provider_matches if self._validator.validate_occupation(m)][:top_k]
            if valid:
                self._cache.save_occupations(fallback_query, valid)
            return valid

        return top_matches
