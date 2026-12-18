import logging
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from app.config.settings import Settings, get_settings
from app.modules.open_data.interface import (
    NormalizedSkill,
    OccupationMatch,
    OpenDataProvider,
    _slugify_identifier,
)
from app.modules.open_data.offline_fixture import (
    OFFLINE_DATASET_VERSION,
    OFFLINE_SOURCE_LABEL,
    get_offline_skill_by_uri,
    search_offline_occupations,
    search_offline_skills,
)

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_UUID_RE = re.compile(
    r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)
_MAX_QUERY_TOKEN_LEN = 80
_MAX_QUERY_WORDS = 8


class ESCOProvider(OpenDataProvider):
    """ESCO Open Data provider with bounded retries, query sanitization, and offline fallback."""

    LIVE_SOURCE_LABEL = "esco_live"
    LIVE_DATASET_VERSION = "esco-api-v1"

    def __init__(
        self,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
        retry_backoff_seconds: float = 0.05,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._client = client
        self._retry_backoff_seconds = max(0.0, float(retry_backoff_seconds))
        self._sleep = sleep_fn or time.sleep
        self.last_source: str = OFFLINE_SOURCE_LABEL

    @property
    def provider_name(self) -> str:
        return "esco"

    @property
    def dataset_version(self) -> str:
        if self.last_source == self.LIVE_SOURCE_LABEL:
            return self.LIVE_DATASET_VERSION
        return OFFLINE_DATASET_VERSION

    @property
    def provider_source(self) -> str:
        return self.last_source

    def _is_offline_mode(self) -> bool:
        return (self._settings.OPEN_DATA_PROVIDER or "").strip().lower() == "offline"

    @staticmethod
    def _sanitize_query_token(query: str) -> str | None:
        """Validate and bound a search query so complete CV text or PII is never sent externally."""
        if not isinstance(query, str):
            return None
        if "\n" in query or "\r" in query:
            logger.warning("Rejected multiline query for external ESCO lookup.")
            return None
        if _EMAIL_RE.search(query):
            logger.warning("Rejected query containing email PII for external ESCO lookup.")
            return None

        collapsed = re.sub(r"\s+", " ", query).strip()
        if not collapsed:
            return None
        if len(collapsed.split()) > _MAX_QUERY_WORDS:
            logger.warning("Rejected multi-sentence query (%d words) for external ESCO lookup.", len(collapsed.split()))
            return None
        return collapsed[:_MAX_QUERY_TOKEN_LEN].strip()

    @staticmethod
    def _extract_external_id(uri: str) -> str | None:
        if not uri:
            return None
        uuid_match = _UUID_RE.search(uri)
        if uuid_match:
            return uuid_match.group(1).lower()
        parsed = urlparse(uri)
        if parsed.scheme in {"http", "https"} and parsed.path:
            segment = parsed.path.rstrip("/").rsplit("/", 1)[-1].strip()
            return segment or None
        return None

    def _perform_request(
        self,
        client: httpx.Client,
        url: str,
        params: dict[str, Any],
        timeout: float,
    ) -> httpx.Response:
        return client.get(url, params=params, timeout=timeout)

    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any] | None:
        timeout = float(self._settings.OPEN_DATA_TIMEOUT_SECONDS)
        max_retries = max(0, int(self._settings.OPEN_DATA_MAX_RETRIES))
        total_attempts = max_retries + 1

        def _run_attempts(client: httpx.Client) -> dict[str, Any] | None:
            for attempt in range(total_attempts):
                should_retry = False
                try:
                    response = self._perform_request(client, url, params, timeout)
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    logger.warning(
                        "ESCO API transient error on attempt %d/%d (%s).",
                        attempt + 1,
                        total_attempts,
                        type(exc).__name__,
                    )
                    should_retry = attempt < max_retries
                except httpx.HTTPError as exc:
                    logger.warning("ESCO API non-retryable HTTP client error (%s).", type(exc).__name__)
                    return None
                else:
                    if 500 <= response.status_code < 600:
                        logger.warning(
                            "ESCO API returned HTTP %s on attempt %d/%d.",
                            response.status_code,
                            attempt + 1,
                            total_attempts,
                        )
                        should_retry = attempt < max_retries
                    elif response.status_code >= 400:
                        logger.warning(
                            "ESCO API returned non-retryable HTTP %s; falling back to offline fixture.",
                            response.status_code,
                        )
                        return None
                    else:
                        try:
                            payload = response.json()
                        except (ValueError, TypeError) as exc:
                            logger.warning("ESCO API returned malformed JSON (%s).", type(exc).__name__)
                            return None
                        if not isinstance(payload, dict):
                            logger.warning("ESCO API returned unexpected JSON root type (%s).", type(payload).__name__)
                            return None
                        return payload

                if should_retry and self._retry_backoff_seconds > 0.0:
                    delay = min(self._retry_backoff_seconds * (2**attempt), 1.0)
                    self._sleep(delay)

            return None

        if self._client is not None:
            return _run_attempts(self._client)

        with httpx.Client(timeout=timeout) as client:
            return _run_attempts(client)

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
            if "knowledge" in has_type.lower():
                return "knowledge"
            if "transversal" in has_type.lower():
                return "transversal"
            return "skill/competence"
        return "skill/competence"

    @staticmethod
    def _extract_preferred_label(item: dict[str, Any]) -> str:
        pref = item.get("preferredLabel")
        if isinstance(pref, dict):
            en_val = pref.get("en")
            if isinstance(en_val, str) and en_val.strip():
                return en_val.strip()
        elif isinstance(pref, str) and pref.strip():
            return pref.strip()
        title = item.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
        return ""

    @staticmethod
    def _extract_alt_labels(item: dict[str, Any]) -> list[str]:
        alt_obj = item.get("alternativeLabel")
        raw_alts: list[Any] = []
        if isinstance(alt_obj, dict) and isinstance(alt_obj.get("en"), list):
            raw_alts = alt_obj["en"]
        elif isinstance(alt_obj, list):
            raw_alts = alt_obj
        return [str(a).strip().lower() for a in raw_alts if isinstance(a, str) and a.strip()]

    @staticmethod
    def _is_relevant_label(query: str, label: str, alt_labels: list[str] | None = None) -> bool:
        """Reject unrelated ESCO stem hits such as 'Redis' -> 'redistribute wagered money'."""
        q_low = query.strip().lower()
        if not q_low:
            return False

        candidates = [label, *(alt_labels or [])]
        for candidate in candidates:
            c_low = candidate.strip().lower()
            if not c_low:
                continue
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(q_low)}(?![A-Za-z0-9])", c_low):
                return True
            q_tokens = {t for t in re.findall(r"[a-z0-9+#.]+", q_low) if len(t) >= 2}
            c_tokens = set(re.findall(r"[a-z0-9+#.]+", c_low))
            if q_tokens and q_tokens.issubset(c_tokens):
                return True
        return False

    def search_skill(self, query: str) -> list[NormalizedSkill]:
        cleaned_query = self._sanitize_query_token(query or "")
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

        payload = self._get_json(url, params)
        if payload is not None:
            embedded = payload.get("_embedded")
            results = embedded.get("results") if isinstance(embedded, dict) else None
            if isinstance(results, list):
                now = datetime.now(UTC)
                parsed: list[NormalizedSkill] = []
                for idx, item in enumerate(results):
                    if not isinstance(item, dict):
                        continue
                    uri = str(item.get("uri") or "").strip()
                    label = self._extract_preferred_label(item)
                    alt_labels = self._extract_alt_labels(item)
                    if not uri or not label or not self._is_relevant_label(cleaned_query, label, alt_labels):
                        continue
                    canonical_uri = uri if uri.startswith(("http://", "https://")) else None
                    internal_id = f"urn:resuvo:skill:{_slugify_identifier(label)}"
                    aliases = list(dict.fromkeys([cleaned_query.lower(), *alt_labels]))
                    parsed.append(
                        NormalizedSkill(
                            internal_id=internal_id,
                            external_id=self._extract_external_id(uri),
                            canonical_uri=canonical_uri,
                            uri=canonical_uri or internal_id,
                            raw_name=cleaned_query,
                            preferred_label=label,
                            aliases=aliases,
                            language="en",
                            skill_type=self._extract_skill_type(item),
                            source=self.LIVE_SOURCE_LABEL,
                            dataset_version=self.LIVE_DATASET_VERSION,
                            retrieved_at=now,
                            confidence=round(max(0.5, 1.0 - idx * 0.1), 2),
                            is_fallback=False,
                        )
                    )
                if parsed:
                    self.last_source = self.LIVE_SOURCE_LABEL
                    return parsed

        self.last_source = OFFLINE_SOURCE_LABEL
        return search_offline_skills(cleaned_query, limit=5)

    def get_skill_details(self, uri: str) -> NormalizedSkill | None:
        cleaned_uri = (uri or "").strip()
        if not cleaned_uri or "\n" in cleaned_uri or "\r" in cleaned_uri or _EMAIL_RE.search(cleaned_uri):
            self.last_source = OFFLINE_SOURCE_LABEL
            return None

        if self._is_offline_mode() or cleaned_uri.startswith("urn:resuvo:"):
            self.last_source = OFFLINE_SOURCE_LABEL
            return get_offline_skill_by_uri(cleaned_uri)

        url = f"{self._settings.ESCO_API_BASE_URL.rstrip('/')}/resource/skill"
        params = {"uri": cleaned_uri, "language": "en"}

        payload = self._get_json(url, params)
        if payload is not None:
            label = self._extract_preferred_label(payload)
            resolved_uri = str(payload.get("uri") or cleaned_uri).strip()
            if label and resolved_uri:
                alt_labels = self._extract_alt_labels(payload)
                canonical_uri = resolved_uri if resolved_uri.startswith(("http://", "https://")) else None
                internal_id = f"urn:resuvo:skill:{_slugify_identifier(label)}"
                self.last_source = self.LIVE_SOURCE_LABEL
                return NormalizedSkill(
                    internal_id=internal_id,
                    external_id=self._extract_external_id(resolved_uri),
                    canonical_uri=canonical_uri,
                    uri=canonical_uri or internal_id,
                    raw_name=label,
                    preferred_label=label,
                    aliases=alt_labels,
                    language="en",
                    skill_type=self._extract_skill_type(payload),
                    source=self.LIVE_SOURCE_LABEL,
                    dataset_version=self.LIVE_DATASET_VERSION,
                    retrieved_at=datetime.now(UTC),
                    confidence=1.0,
                    is_fallback=False,
                )

        self.last_source = OFFLINE_SOURCE_LABEL
        return get_offline_skill_by_uri(cleaned_uri)

    def search_occupation(self, query: str) -> list[OccupationMatch]:
        cleaned_query = self._sanitize_query_token(query or "")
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

        payload = self._get_json(url, params)
        if payload is not None:
            embedded = payload.get("_embedded")
            results = embedded.get("results") if isinstance(embedded, dict) else None
            if isinstance(results, list):
                now = datetime.now(UTC)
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
                    if isinstance(desc_obj, dict):
                        en_desc = desc_obj.get("en")
                        if isinstance(en_desc, dict):
                            desc = str(en_desc.get("literal") or "").strip()
                        elif isinstance(en_desc, str):
                            desc = en_desc.strip()
                    elif isinstance(desc_obj, str):
                        desc = desc_obj.strip()
                    canonical_uri = uri if uri.startswith(("http://", "https://")) else None
                    internal_id = f"urn:resuvo:occupation:{_slugify_identifier(label)}"
                    parsed.append(
                        OccupationMatch(
                            internal_id=internal_id,
                            canonical_uri=canonical_uri,
                            uri=canonical_uri or internal_id,
                            preferred_label=label,
                            description=desc,
                            matched_skills=[],
                            match_score=round(max(50.0, 100.0 - idx * 10.0), 2),
                            language="en",
                            source=self.LIVE_SOURCE_LABEL,
                            dataset_version=self.LIVE_DATASET_VERSION,
                            retrieved_at=now,
                            is_fallback=False,
                        )
                    )
                if parsed:
                    self.last_source = self.LIVE_SOURCE_LABEL
                    return parsed

        self.last_source = OFFLINE_SOURCE_LABEL
        return search_offline_occupations(cleaned_query, limit=5)
