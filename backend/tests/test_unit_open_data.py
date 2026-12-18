import httpx
from app.config.settings import Settings
from app.modules.open_data.cache_repo import OpenDataCacheRepository
from app.modules.open_data.esco_provider import ESCOProvider
from app.modules.open_data.interface import (
    NormalizedSkill,
    OccupationMatch,
    OpenDataProvider,
)
from app.modules.open_data.offline_fixture import OFFLINE_SOURCE_LABEL
from app.modules.open_data.services import (
    OccupationMappingService,
    SkillNormalizationService,
)


def test_skill_normalization_aliases_offline() -> None:
    provider = ESCOProvider(settings=Settings(OPEN_DATA_PROVIDER="offline"))
    service = SkillNormalizationService(
        provider=provider,
        cache_repo=OpenDataCacheRepository(),
    )

    normalized, provenance = service.normalize_skills(["py", "js", "k8s", "postgres"])
    labels = [skill.preferred_label for skill in normalized]

    assert labels == ["Python", "JavaScript", "Kubernetes", "PostgreSQL"]
    assert provenance["source"] == OFFLINE_SOURCE_LABEL
    assert all(skill.source == OFFLINE_SOURCE_LABEL for skill in normalized)


def test_offline_mode_and_http_error_fallback_label_source() -> None:
    # 1. Explicit OPEN_DATA_PROVIDER=offline
    offline_provider = ESCOProvider(settings=Settings(OPEN_DATA_PROVIDER="offline"))
    offline_skills = offline_provider.search_skill("python")
    assert len(offline_skills) >= 1
    assert offline_skills[0].source == OFFLINE_SOURCE_LABEL
    assert offline_provider.provider_source == OFFLINE_SOURCE_LABEL

    # 2. Mocked HTTP timeout falls back transparently to esco_offline_fallback
    def _timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated ESCO timeout", request=request)

    timeout_client = httpx.Client(transport=httpx.MockTransport(_timeout_handler))
    timeout_provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco"),
        client=timeout_client,
    )
    service = SkillNormalizationService(
        provider=timeout_provider,
        cache_repo=OpenDataCacheRepository(),
    )
    normalized, provenance = service.normalize_skills(["k8s", "postgres"])

    assert [s.preferred_label for s in normalized] == ["Kubernetes", "PostgreSQL"]
    assert provenance["source"] == OFFLINE_SOURCE_LABEL
    assert timeout_provider.provider_source == OFFLINE_SOURCE_LABEL

    # 3. Mocked HTTP 503 error falls back transparently
    def _error_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "Service Unavailable"})

    error_client = httpx.Client(transport=httpx.MockTransport(_error_handler))
    error_provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco"),
        client=error_client,
    )
    occ_matches = error_provider.search_occupation("Backend")
    assert len(occ_matches) >= 1
    assert all(m.source == OFFLINE_SOURCE_LABEL for m in occ_matches)


class _CustomMockOpenDataProvider(OpenDataProvider):
    """Custom OpenDataProvider adapter verifying clean dependency injection."""

    @property
    def provider_name(self) -> str:
        return "custom_taxonomy"

    @property
    def dataset_version(self) -> str:
        return "custom-2026.1"

    def search_skill(self, query: str) -> list[NormalizedSkill]:
        if query.strip().lower() == "rustlang":
            return [
                NormalizedSkill(
                    raw_name=query,
                    uri="urn:custom:skill:rust",
                    preferred_label="Rust",
                    skill_type="knowledge",
                    aliases=["rust", "rustlang"],
                    source=ESCOProvider.LIVE_SOURCE_LABEL,
                    confidence=0.99,
                )
            ]
        return []

    def get_skill_details(self, uri: str) -> NormalizedSkill | None:
        if uri == "urn:custom:skill:rust":
            return NormalizedSkill(
                raw_name="Rust",
                uri=uri,
                preferred_label="Rust",
                skill_type="knowledge",
                aliases=["rust", "rustlang"],
                source=ESCOProvider.LIVE_SOURCE_LABEL,
                confidence=1.0,
            )
        return None

    def search_occupation(self, query: str) -> list[OccupationMatch]:
        return [
            OccupationMatch(
                uri="urn:custom:occupation:systems-dev",
                preferred_label="Systems Software Developer",
                description="Builds low-level systems software.",
                matched_skills=[query],
                match_score=91.5,
                source="custom_live",
            )
        ]


def test_mock_open_data_provider_extensibility() -> None:
    custom_provider = _CustomMockOpenDataProvider()
    cache = OpenDataCacheRepository()
    norm_service = SkillNormalizationService(provider=custom_provider, cache_repo=cache)
    occ_service = OccupationMappingService(provider=custom_provider, cache_repo=cache)

    skills, provenance = norm_service.normalize_skills(["rustlang"])
    assert len(skills) == 1
    assert skills[0].preferred_label == "Rust"
    assert skills[0].uri == "urn:custom:skill:rust"
    assert provenance["provider"] == "custom_taxonomy"
    assert provenance["dataset_version"] == "custom-2026.1"

    # Unmatched offline skill falls back to custom provider's search_occupation
    occ_matches = occ_service.map_skills_to_occupations(["QuantumAssembly"], top_k=3)
    assert len(occ_matches) == 1
    assert occ_matches[0].preferred_label == "Systems Software Developer"
    assert occ_matches[0].source == "custom_live"


def test_occupation_mapping_ranks_relevant_roles() -> None:
    provider = ESCOProvider(settings=Settings(OPEN_DATA_PROVIDER="offline"))
    occ_service = OccupationMappingService(
        provider=provider,
        cache_repo=OpenDataCacheRepository(),
    )

    matches = occ_service.map_skills_to_occupations(
        ["Python", "FastAPI", "PostgreSQL", "Docker", "SQL", "Git", "REST API"],
        top_k=5,
    )

    assert len(matches) >= 1
    assert len(matches) <= 5
    scores = [m.match_score for m in matches]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 <= s <= 100.0 for s in scores)
    top_labels = [m.preferred_label for m in matches]
    assert any("Backend" in label or "Software" in label for label in top_labels)
    assert all(len(m.matched_skills) >= 1 for m in matches)
