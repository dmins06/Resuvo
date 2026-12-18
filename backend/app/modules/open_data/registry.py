import inspect
from collections.abc import Callable

from app.config.settings import Settings, get_settings
from app.modules.open_data.esco_provider import ESCOProvider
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

ProviderEntry = OpenDataProvider | Callable[..., OpenDataProvider]


class OfflineOpenDataProvider(OpenDataProvider):
    """Explicit offline open-data provider backed by curated local fallback fixtures."""

    def __init__(self) -> None:
        self.last_source: str = OFFLINE_SOURCE_LABEL

    @property
    def provider_name(self) -> str:
        return "offline"

    @property
    def dataset_version(self) -> str:
        return OFFLINE_DATASET_VERSION

    @property
    def provider_source(self) -> str:
        return OFFLINE_SOURCE_LABEL

    def search_skill(self, query: str) -> list[NormalizedSkill]:
        cleaned = (query or "").strip()
        if not cleaned or "\n" in cleaned or "\r" in cleaned:
            return []
        return search_offline_skills(cleaned, limit=5)

    def get_skill_details(self, uri: str) -> NormalizedSkill | None:
        cleaned = (uri or "").strip()
        if not cleaned:
            return None
        return get_offline_skill_by_uri(cleaned)

    def search_occupation(self, query: str) -> list[OccupationMatch]:
        cleaned = (query or "").strip()
        if not cleaned or "\n" in cleaned or "\r" in cleaned:
            return []
        return search_offline_occupations(cleaned, limit=5)


def _instantiate_provider(entry: ProviderEntry, settings: Settings) -> OpenDataProvider:
    if isinstance(entry, OpenDataProvider):
        return entry

    try:
        sig = inspect.signature(entry)
    except (TypeError, ValueError):
        return entry()

    params = sig.parameters
    accepts_settings = "settings" in params or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
    )
    if accepts_settings:
        return entry(settings=settings)
    return entry()


class OpenDataProviderRegistry:
    """Registry for resolving open-data providers by key or application settings."""

    def __init__(self, register_defaults: bool = True) -> None:
        self._entries: dict[str, ProviderEntry] = {}
        if register_defaults:
            self.register("esco", lambda settings: ESCOProvider(settings=settings))
            self.register("offline", lambda _settings=None: OfflineOpenDataProvider())

    def register(
        self,
        key: str,
        provider_or_factory: ProviderEntry,
        *,
        overwrite: bool = True,
    ) -> None:
        normalized_key = (key or "").strip().lower()
        if not normalized_key:
            raise ValueError("Provider key must be a non-empty string.")
        if not overwrite and normalized_key in self._entries:
            raise ValueError(f"Provider '{normalized_key}' is already registered.")
        self._entries[normalized_key] = provider_or_factory

    def unregister(self, key: str) -> None:
        normalized_key = (key or "").strip().lower()
        self._entries.pop(normalized_key, None)

    def has_provider(self, key: str) -> bool:
        return (key or "").strip().lower() in self._entries

    def list_providers(self) -> list[str]:
        return sorted(self._entries.keys())

    def get_provider(
        self,
        name: str | None = None,
        settings: Settings | None = None,
    ) -> OpenDataProvider:
        resolved_settings = settings or get_settings()
        raw_name = name if name is not None else resolved_settings.OPEN_DATA_PROVIDER
        normalized_key = (raw_name or "esco").strip().lower()
        if normalized_key not in self._entries:
            available = ", ".join(self.list_providers()) or "none"
            raise ValueError(
                f"Unknown open-data provider '{normalized_key}'. Available providers: {available}."
            )
        return _instantiate_provider(self._entries[normalized_key], resolved_settings)
