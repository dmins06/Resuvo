import logging
import re
from typing import Any

import httpx

from app.config.settings import Settings, get_settings
from app.modules.open_data.interface import (
    NormalizedSkill,
    OccupationMatch,
    OpenDataProvider,
)
from app.modules.open_data.offline_fixture import (
    OFFLINE_DATASET_VERSION,
    OFFLINE_SOURCE_LABEL,
    get_offline_skill_by_uri,
    search_offline_occupations,
    search_offline_skills,
)

logger = logging.getLogger(__name__)


class ESCOProvider(OpenDataProvider):
    """ESCO Open Data provider with transparent live-API lookup and offline fallback."""

    LIVE_SOURCE_LABEL = "esco_live"

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client
        self.last_source: str = OFFLINE_SOURCE_LABEL

    @property
    def provider_name(self) -> str:
        return "esco"

    @property
    def dataset_version(self) -> str:
        if self.last_source == self.LIVE_SOURCE_LABEL:
            return "esco-api-v1"
        return OFFLINE_DATASET_VERSION

    @property
    def provider_source(self) -> str:
        return self.last_source

    def _is_offline_mode(self) -> bool:
        return (self._settings.OPEN_DATA_PROVIDER or "").strip().lower() == "offline"

    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any] | None:
        timeout = float(self._settings.OPEN_DATA_TIMEOUT_SECONDS)
        if self._client is not None:
            response = self._client.get(url, params=params, timeout=timeout)
        else:
            with httpx.Client(timeout=timeout) as client:
                response = client.get(url, params=params)

        if response.status_code >= 400:
            logger.warning("ESCO API returned HTTP %s; falling back to offline fixture.", response.status_code)
            return None
        payload = response.json()
        return payload if isinstance(payload, dict) else None

    @staticmethod
    def _extract_skill_type(item: dict[str, Any]) -> str:
        has_type = item.get("hasSkillType")
        if isinstance(has_type, list) and has_type:
            first = str(has_type[0])
            if "knowledge" in first.lower():
                return "knowledge"
            if "transversal" in first.lower():
                return "transversal"
            return "skill/competence"
        if isinstance(has_type, str) and has_type:
            return "knowledge" if "knowledge" in has_type.lower() else "skill/competence"
        return "skill/competence"

    @staticmethod
    def _extract_preferred_label(item: dict[str, Any]) -> str:
        pref = item.get("preferredLabel")
        if isinstance(pref, dict):
            en_val = pref.get("en")
            if isinstance(en_val, str) and en_val.strip():
                return en_val.strip()
        title = item.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
        return ""

    @staticmethod
    def _is_relevant_label(query: str, label: str) -> bool:
        """Reject unrelated ESCO stem hits such as 'Redis' -> 'redistribute wagered money'."""
        q_low = query.strip().lower()
        l_low = label.strip().lower()
        if not q_low or not l_low:
            return False
        if re.search(rf"(?<![A-Za-z0-9]){re.escape(q_low)}(?![A-Za-z0-9])", l_low):
            return True
        q_tokens = {t for t in re.findall(r"[a-z0-9+#.]+", q_low) if len(t) >= 2}
        l_tokens = set(re.findall(r"[a-z0-9+#.]+", l_low))
        return bool(q_tokens and q_tokens.issubset(l_tokens))

    def search_skill(self, query: str) -> list[NormalizedSkill]:
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            self.last_source = OFFLINE_SOURCE_LABEL
            return []

        if self._is_offline_mode():
            self.last_source = OFFLINE_SOURCE_LABEL
            return search_offline_skills(cleaned_query, limit=5)

        url = f"{self._settings.ESCO_API_BASE_URL.rstrip('/')}/search"
        params = {
            "text": cleaned_query,
            "type": "skill",
            "language": "en",
            "limit": 5,
        }

        try:
            payload = self._get_json(url, params)
            if payload is not None:
                embedded = payload.get("_embedded") or {}
                results = embedded.get("results") or []
                parsed: list[NormalizedSkill] = []
                for idx, item in enumerate(results):
                    if not isinstance(item, dict):
                        continue
                    uri = str(item.get("uri") or "").strip()
                    label = self._extract_preferred_label(item)
                    if not uri or not label or not self._is_relevant_label(cleaned_query, label):
                        continue
                    skill_type = self._extract_skill_type(item)
                    parsed.append(
                        NormalizedSkill(
                            raw_name=cleaned_query,
                            uri=uri,
                            preferred_label=label,
                            skill_type=skill_type,
                            aliases=[cleaned_query.lower()],
                            source=self.LIVE_SOURCE_LABEL,
                            confidence=round(max(0.5, 1.0 - idx * 0.1), 2),
                        )
                    )
                if parsed:
                    self.last_source = self.LIVE_SOURCE_LABEL
                    return parsed
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("ESCO API skill search failed (%s); falling back to offline fixture.", type(exc).__name__)

        self.last_source = OFFLINE_SOURCE_LABEL
        return search_offline_skills(cleaned_query, limit=5)

    def get_skill_details(self, uri: str) -> NormalizedSkill | None:
        cleaned_uri = (uri or "").strip()
        if not cleaned_uri:
            self.last_source = OFFLINE_SOURCE_LABEL
            return None

        if self._is_offline_mode():
            self.last_source = OFFLINE_SOURCE_LABEL
            return get_offline_skill_by_uri(cleaned_uri)

        url = f"{self._settings.ESCO_API_BASE_URL.rstrip('/')}/resource/skill"
        params = {"uri": cleaned_uri, "language": "en"}

        try:
            payload = self._get_json(url, params)
            if payload is not None:
                label = self._extract_preferred_label(payload)
                resolved_uri = str(payload.get("uri") or cleaned_uri).strip()
                if label and resolved_uri:
                    alt_labels: list[str] = []
                    alt_obj = payload.get("alternativeLabel")
                    if isinstance(alt_obj, dict) and isinstance(alt_obj.get("en"), list):
                        alt_labels = [str(a).strip().lower() for a in alt_obj["en"] if str(a).strip()]
                    self.last_source = self.LIVE_SOURCE_LABEL
                    return NormalizedSkill(
                        raw_name=label,
                        uri=resolved_uri,
                        preferred_label=label,
                        skill_type=self._extract_skill_type(payload),
                        aliases=alt_labels,
                        source=self.LIVE_SOURCE_LABEL,
                        confidence=1.0,
                    )
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("ESCO API skill detail lookup failed (%s); falling back to offline fixture.", type(exc).__name__)

        self.last_source = OFFLINE_SOURCE_LABEL
        return get_offline_skill_by_uri(cleaned_uri)

    def search_occupation(self, query: str) -> list[OccupationMatch]:
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            self.last_source = OFFLINE_SOURCE_LABEL
            return []

        if self._is_offline_mode():
            self.last_source = OFFLINE_SOURCE_LABEL
            return search_offline_occupations(cleaned_query, limit=5)

        url = f"{self._settings.ESCO_API_BASE_URL.rstrip('/')}/search"
        params = {
            "text": cleaned_query,
            "type": "occupation",
            "language": "en",
            "limit": 5,
        }

        try:
            payload = self._get_json(url, params)
            if payload is not None:
                embedded = payload.get("_embedded") or {}
                results = embedded.get("results") or []
                parsed: list[OccupationMatch] = []
                for idx, item in enumerate(results):
                    if not isinstance(item, dict):
                        continue
                    uri = str(item.get("uri") or "").strip()
                    label = self._extract_preferred_label(item)
                    if not uri or not label:
                        continue
                    desc_obj = item.get("description")
                    desc = ""
                    if isinstance(desc_obj, dict) and isinstance(desc_obj.get("en"), dict):
                        desc = str(desc_obj["en"].get("literal") or "").strip()
                    parsed.append(
                        OccupationMatch(
                            uri=uri,
                            preferred_label=label,
                            description=desc,
                            matched_skills=[],
                            match_score=round(max(50.0, 100.0 - idx * 10.0), 2),
                            source=self.LIVE_SOURCE_LABEL,
                        )
                    )
                if parsed:
                    self.last_source = self.LIVE_SOURCE_LABEL
                    return parsed
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("ESCO API occupation search failed (%s); falling back to offline fixture.", type(exc).__name__)

        self.last_source = OFFLINE_SOURCE_LABEL
        return search_offline_occupations(cleaned_query, limit=5)
