from datetime import UTC, datetime, timedelta

import httpx
import pytest
from app.config.settings import Settings
from app.core.enums import CareerLevel
from app.infrastructure.database.models import Skill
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
    get_all_offline_skills,
)
from app.modules.open_data.registry import (
    OfflineOpenDataProvider,
    OpenDataProviderRegistry,
)
from app.modules.open_data.services import (
    OccupationMappingService,
    SkillNormalizationService,
)
from app.modules.parsing.parser import JobDescriptionParser, ResumeParserService
from app.modules.scoring.engine import AdaptiveScoringEngine
from sqlalchemy.orm import Session


# 1. Successful live ESCO mock response
def test_esco_live_mock_response_populates_canonical_metadata() -> None:
    esco_uuid = "aeecc4c1-271c-4248-a33c-3f5c01371a07"
    official_uri = f"http://data.europa.eu/esco/skill/{esco_uuid}"

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search") and request.url.params.get("type") == "skill":
            return httpx.Response(
                200,
                json={
                    "_embedded": {
                        "results": [
                            {
                                "uri": official_uri,
                                "preferredLabel": {"en": "Python (computer programming)"},
                                "alternativeLabel": {"en": ["Python programming", "py"]},
                                "hasSkillType": ["http://data.europa.eu/esco/skill-type/knowledge"],
                            }
                        ]
                    }
                },
            )
        if request.url.path.endswith("/resource/skill"):
            return httpx.Response(
                200,
                json={
                    "uri": official_uri,
                    "preferredLabel": {"en": "Python (computer programming)"},
                    "alternativeLabel": {"en": ["Python programming"]},
                    "hasSkillType": ["http://data.europa.eu/esco/skill-type/knowledge"],
                },
            )
        return httpx.Response(404, json={"message": "Not found"})

    client = httpx.Client(transport=httpx.MockTransport(_handler))
    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=1),
        client=client,
        retry_backoff_seconds=0.0,
    )
    service = SkillNormalizationService(provider=provider, cache_repo=OpenDataCacheRepository())

    skills, provenance = service.normalize_skills(["Python"])
    assert len(skills) == 1
    skill = skills[0]
    assert skill.canonical_uri == official_uri
    assert skill.uri == official_uri
    assert skill.external_id == esco_uuid
    assert skill.internal_id == "urn:resuvo:skill:python-computer-programming"
    assert skill.is_fallback is False
    assert skill.language == "en"
    assert skill.source == ESCOProvider.LIVE_SOURCE_LABEL
    assert skill.dataset_version == ESCOProvider.LIVE_DATASET_VERSION
    assert isinstance(skill.retrieved_at, datetime)
    assert skill.retrieved_at.tzinfo == UTC
    assert provenance["source"] == ESCOProvider.LIVE_SOURCE_LABEL
    assert provenance["live_count"] == 1
    assert provenance["fallback_count"] == 0
    assert provenance["mixed_sources"] is False

    details = provider.get_skill_details(official_uri)
    assert details is not None
    assert details.canonical_uri == official_uri
    assert details.external_id == esco_uuid
    assert details.is_fallback is False


# 2. Malformed ESCO JSON response -> graceful fallback
@pytest.mark.parametrize(
    "response_factory",
    [
        lambda _req: httpx.Response(200, content=b"{not-valid-json"),
        lambda _req: httpx.Response(200, json=["unexpected", "list"]),
        lambda _req: httpx.Response(200, json={"_embedded": "wrong-type"}),
        lambda _req: httpx.Response(200, json={"_embedded": {"results": "not-a-list"}}),
    ],
)
def test_esco_malformed_json_gracefully_falls_back(response_factory) -> None:
    calls = {"count": 0}

    def _handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return response_factory(request)

    client = httpx.Client(transport=httpx.MockTransport(_handler))
    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=2),
        client=client,
        retry_backoff_seconds=0.0,
    )
    service = SkillNormalizationService(provider=provider, cache_repo=OpenDataCacheRepository())

    skills, provenance = service.normalize_skills(["Python"])
    # Malformed JSON must not retry or crash; it falls back cleanly on 1 call
    assert calls["count"] == 1
    assert len(skills) == 1
    assert skills[0].preferred_label == "Python"
    assert skills[0].is_fallback is True
    assert skills[0].canonical_uri is None
    assert skills[0].uri == "urn:resuvo:skill:python"
    assert provenance["source"] == OFFLINE_SOURCE_LABEL


# 3. Network failure (httpx.ConnectError) -> retry + graceful fallback
def test_esco_connect_error_retries_and_falls_back() -> None:
    calls = {"count": 0}

    def _connect_error_handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        raise httpx.ConnectError("Network unreachable", request=request)

    client = httpx.Client(transport=httpx.MockTransport(_connect_error_handler))
    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=2),
        client=client,
        retry_backoff_seconds=0.0,
    )
    service = SkillNormalizationService(provider=provider, cache_repo=OpenDataCacheRepository())

    normalized, provenance = service.normalize_skills(["fastapi"])
    assert calls["count"] == 3  # 1 initial attempt + 2 retries
    assert len(normalized) == 1
    assert normalized[0].preferred_label == "FastAPI"
    assert normalized[0].uri == "urn:resuvo:skill:fastapi"
    assert normalized[0].canonical_uri is None
    assert normalized[0].is_fallback is True
    assert provenance["source"] == OFFLINE_SOURCE_LABEL


# 4. Timeout (httpx.ReadTimeout) -> bounded retries verified via call counter + fallback
def test_esco_read_timeout_bounded_retries_and_no_4xx_retry() -> None:
    timeout_calls = {"count": 0}

    def _timeout_handler(request: httpx.Request) -> httpx.Response:
        timeout_calls["count"] += 1
        raise httpx.ReadTimeout("Simulated ESCO timeout", request=request)

    timeout_client = httpx.Client(transport=httpx.MockTransport(_timeout_handler))
    timeout_provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=2),
        client=timeout_client,
        retry_backoff_seconds=0.0,
    )
    service = SkillNormalizationService(
        provider=timeout_provider,
        cache_repo=OpenDataCacheRepository(),
    )
    normalized, provenance = service.normalize_skills(["k8s"])

    assert timeout_calls["count"] == 3  # bounded: 1 + OPEN_DATA_MAX_RETRIES(2)
    assert [s.preferred_label for s in normalized] == ["Kubernetes"]
    assert provenance["source"] == OFFLINE_SOURCE_LABEL
    assert timeout_provider.provider_source == OFFLINE_SOURCE_LABEL

    # Verify HTTP 4xx is NOT retried while HTTP 5xx IS bounded-retried
    client_error_calls = {"count": 0}

    def _404_handler(_request: httpx.Request) -> httpx.Response:
        client_error_calls["count"] += 1
        return httpx.Response(404, json={"message": "Not found"})

    p404 = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=2),
        client=httpx.Client(transport=httpx.MockTransport(_404_handler)),
        retry_backoff_seconds=0.0,
    )
    assert p404.search_skill("postgres")[0].preferred_label == "PostgreSQL"
    assert client_error_calls["count"] == 1

    server_error_calls = {"count": 0}

    def _503_handler(_request: httpx.Request) -> httpx.Response:
        server_error_calls["count"] += 1
        return httpx.Response(503, json={"message": "Service Unavailable"})

    p503 = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=2),
        client=httpx.Client(transport=httpx.MockTransport(_503_handler)),
        retry_backoff_seconds=0.0,
    )
    occ_matches = p503.search_occupation("Backend")
    assert server_error_calls["count"] == 3
    assert len(occ_matches) >= 1
    assert all(m.source == OFFLINE_SOURCE_LABEL and m.is_fallback for m in occ_matches)


def test_esco_provider_never_sends_complete_cv_text_or_emails_externally() -> None:
    outbound_queries: list[str] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        outbound_queries.append(request.url.params.get("text", ""))
        return httpx.Response(200, json={"_embedded": {"results": []}})

    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=0),
        client=httpx.Client(transport=httpx.MockTransport(_handler)),
        retry_backoff_seconds=0.0,
    )

    assert provider.search_skill("John Doe\njohn.doe@example.com\nPython FastAPI SQL") == []
    assert provider.search_skill("Contact me at jane@example.com about Python") == []
    assert outbound_queries == []

    # Long single-line <=8-word token is truncated to max 80 chars
    long_token = "Kubernetes_" + ("x" * 100)
    provider.search_skill(long_token)
    assert len(outbound_queries) == 1
    assert len(outbound_queries[0]) <= 80


# 5. Cache hit (second call does NOT hit provider)
def test_cache_hit_avoids_duplicate_provider_calls() -> None:
    calls = {"count": 0}
    official_uri = "http://data.europa.eu/esco/skill/11111111-2222-3333-4444-555555555555"

    def _handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(
            200,
            json={
                "_embedded": {
                    "results": [
                        {
                            "uri": official_uri,
                            "preferredLabel": {"en": "Docker"},
                            "hasSkillType": ["http://data.europa.eu/esco/skill-type/knowledge"],
                        }
                    ]
                }
            },
        )

    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=0),
        client=httpx.Client(transport=httpx.MockTransport(_handler)),
        retry_backoff_seconds=0.0,
    )
    cache = OpenDataCacheRepository(ttl_seconds=3600)
    service = SkillNormalizationService(provider=provider, cache_repo=cache)

    first = service.normalize_skill("Docker")
    second = service.normalize_skill("docker")

    assert first is not None and second is not None
    assert first.canonical_uri == official_uri
    assert second.canonical_uri == official_uri
    assert calls["count"] == 1


# 6. Cache expiration (expired ttl_seconds=0 and backdated cached_at force fresh lookup)
def test_cache_expiration_forces_fresh_provider_lookup(db_session: Session) -> None:
    calls = {"count": 0}
    official_uri = "http://data.europa.eu/esco/skill/99999999-8888-7777-6666-555555555555"

    def _handler(_request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(
            200,
            json={
                "_embedded": {
                    "results": [
                        {
                            "uri": official_uri,
                            "preferredLabel": {"en": "FastAPI"},
                            "hasSkillType": ["http://data.europa.eu/esco/skill-type/knowledge"],
                        }
                    ]
                }
            },
        )

    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=0),
        client=httpx.Client(transport=httpx.MockTransport(_handler)),
        retry_backoff_seconds=0.0,
    )

    # Part A: ttl_seconds=0 immediately expires in-memory cache
    zero_ttl_service = SkillNormalizationService(
        provider=provider,
        cache_repo=OpenDataCacheRepository(ttl_seconds=0),
    )
    zero_ttl_service.normalize_skill("FastAPI")
    zero_ttl_service.normalize_skill("FastAPI")
    assert calls["count"] == 2

    # Part B: backdated DB cached_at forces fresh provider lookup
    db_cache = OpenDataCacheRepository(db=db_session, ttl_seconds=60)
    db_service = SkillNormalizationService(provider=provider, cache_repo=db_cache)
    db_service.normalize_skill("FastAPI")
    assert calls["count"] == 3

    row = db_session.query(Skill).filter(Skill.canonical_uri == official_uri).one()
    row.cached_at = datetime.now(UTC) - timedelta(seconds=3600)
    db_session.commit()

    # Fresh repository instance reads from DB and sees expired cached_at
    refreshed_cache = OpenDataCacheRepository(db=db_session, ttl_seconds=60)
    refreshed_service = SkillNormalizationService(provider=provider, cache_repo=refreshed_cache)
    refreshed = refreshed_service.normalize_skill("FastAPI")
    assert refreshed is not None
    assert refreshed.canonical_uri == official_uri
    assert calls["count"] == 4


# 7. Offline fallback (urn:resuvo:skill:*, canonical_uri is None, is_fallback is True, no fabricated ESCO URIs)
def test_offline_fixtures_use_local_urn_namespace_and_never_fabricate_esco_uris() -> None:
    all_skills = get_all_offline_skills()
    all_occupations = get_all_offline_occupations()

    assert len(all_skills) > 0
    assert len(all_occupations) > 0
    assert all(rec.uri.startswith("urn:resuvo:skill:") for rec in all_skills)
    assert all("data.europa.eu" not in rec.uri for rec in all_skills)
    assert all(occ.uri.startswith("urn:resuvo:occupation:") for occ in all_occupations)
    assert all("data.europa.eu" not in occ.uri for occ in all_occupations)

    provider = OfflineOpenDataProvider()
    service = SkillNormalizationService(provider=provider, cache_repo=OpenDataCacheRepository())
    normalized, provenance = service.normalize_skills(["Python", "FastAPI"])

    assert [s.uri for s in normalized] == ["urn:resuvo:skill:python", "urn:resuvo:skill:fastapi"]
    assert all(s.internal_id == s.uri for s in normalized)
    assert all(s.canonical_uri is None for s in normalized)
    assert all(s.external_id is None for s in normalized)
    assert all(s.is_fallback is True for s in normalized)
    assert all(s.source == OFFLINE_SOURCE_LABEL for s in normalized)
    assert provenance["source"] == OFFLINE_SOURCE_LABEL
    assert provenance["dataset_version"] == OFFLINE_DATASET_VERSION


# 8. Unknown skill -> returns None cleanly
def test_unknown_skill_returns_none_cleanly() -> None:
    def _empty_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"_embedded": {"results": []}})

    provider = ESCOProvider(
        settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_MAX_RETRIES=0),
        client=httpx.Client(transport=httpx.MockTransport(_empty_handler)),
        retry_backoff_seconds=0.0,
    )
    service = SkillNormalizationService(provider=provider, cache_repo=OpenDataCacheRepository())

    assert service.normalize_skill("quantum_unicorn_framework_xyz") is None
    skills, provenance = service.normalize_skills(["quantum_unicorn_framework_xyz"])
    assert skills == []
    assert provenance["live_count"] == 0
    assert provenance["fallback_count"] == 0


# 9. Skill aliases (py, js, k8s, postgres)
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
    assert all(skill.is_fallback is True and skill.canonical_uri is None for skill in normalized)


# 10. Provider substitution via OpenDataProviderRegistry
class _CustomMockOpenDataProvider(OpenDataProvider):
    """Custom OpenDataProvider adapter verifying clean dependency injection via registry."""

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
                    source="custom_live",
                    dataset_version=self.dataset_version,
                    confidence=0.99,
                    is_fallback=False,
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
                source="custom_live",
                dataset_version=self.dataset_version,
                confidence=1.0,
                is_fallback=False,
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
                dataset_version=self.dataset_version,
                is_fallback=False,
            )
        ]


def test_provider_registry_and_custom_provider_substitution() -> None:
    registry = OpenDataProviderRegistry()
    assert isinstance(registry.get_provider(settings=Settings(OPEN_DATA_PROVIDER="esco")), ESCOProvider)
    assert isinstance(
        registry.get_provider(settings=Settings(OPEN_DATA_PROVIDER="offline")),
        OfflineOpenDataProvider,
    )

    registry.register("custom_taxonomy", _CustomMockOpenDataProvider)
    cache = OpenDataCacheRepository()
    norm_service = SkillNormalizationService(
        provider_key="custom_taxonomy",
        registry=registry,
        cache_repo=cache,
    )
    occ_service = OccupationMappingService(
        provider_key="custom_taxonomy",
        registry=registry,
        cache_repo=cache,
    )

    # Mixed sources: "rustlang" comes from custom provider, "py" falls back to offline fixture
    skills, provenance = norm_service.normalize_skills(["rustlang", "py"])
    assert [s.preferred_label for s in skills] == ["Rust", "Python"]
    assert skills[0].uri == "urn:custom:skill:rust"
    assert provenance["provider"] == "custom_taxonomy"
    assert provenance["source"] == "esco_mixed"
    assert provenance["mixed_sources"] is True
    assert provenance["live_count"] == 1
    assert provenance["fallback_count"] == 1

    occ_matches = occ_service.map_skills_to_occupations(["QuantumAssembly"], top_k=3)
    assert len(occ_matches) == 1
    assert occ_matches[0].preferred_label == "Systems Software Developer"
    assert occ_matches[0].source == "custom_live"


def test_occupation_mapping_ranks_relevant_roles() -> None:
    provider = OfflineOpenDataProvider()
    occ_service = OccupationMappingService(
        provider=provider,
        cache_repo=OpenDataCacheRepository(),
    )

    matches = occ_service.map_skills_to_occupations(
        ["Python", "FastAPI", "PostgreSQL", "Docker", "SQL", "Git", "REST API"],
        top_k=5,
    )

    assert 1 <= len(matches) <= 5
    scores = [m.match_score for m in matches]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 <= s <= 100.0 for s in scores)
    assert all(m.uri.startswith("urn:resuvo:occupation:") and m.canonical_uri is None and m.is_fallback for m in matches)
    top_labels = [m.preferred_label for m in matches]
    assert any("Backend" in label or "Software" in label for label in top_labels)
    assert all(len(m.matched_skills) >= 1 for m in matches)


# 11. Quick Scan & Deep Scan integration check with SkillNormalizationService
def test_quick_scan_and_deep_scan_integration_with_skill_normalization() -> None:
    cv_text = """
    Summary
    Backend engineer experienced with Python, FastAPI, PostgreSQL, Docker, and Git.
    Experience
    Backend Developer, Acme Corp (Jan 2022 - Present)
    - Built REST APIs with FastAPI serving 20,000 daily requests.
    Skills
    py, fastapi, postgres, docker, git
    """
    jd_text = """
    Required:
    - 1+ years of experience with Python, FastAPI, PostgreSQL, Docker, and Kubernetes.
    Preferred:
    - Redis
    """

    parsed_resume = ResumeParserService().parse_text(cv_text)
    parsed_jd = JobDescriptionParser().parse(jd_text, title="Backend Engineer")

    registry = OpenDataProviderRegistry()
    normalizer = SkillNormalizationService(
        provider_key="offline",
        registry=registry,
        cache_repo=OpenDataCacheRepository(),
    )

    norm_cv, cv_prov = normalizer.normalize_skills(parsed_resume.skills)
    norm_req, _ = normalizer.normalize_skills(parsed_jd.required_skills)
    norm_pref, _ = normalizer.normalize_skills(parsed_jd.preferred_skills)

    assert cv_prov["source"] == OFFLINE_SOURCE_LABEL
    assert all(s.uri.startswith("urn:resuvo:skill:") for s in norm_cv)

    engine = AdaptiveScoringEngine()
    quick_out = engine.score_quick_scan(
        parsed_resume=parsed_resume,
        career_level=CareerLevel.JUNIOR,
        normalized_cv_skills=norm_cv,
    )
    assert 0.0 <= quick_out.overall_score <= 100.0
    assert "Python" in quick_out.matched_skills
    assert quick_out.missing_skills == []

    deep_out = engine.score_deep_scan(
        parsed_resume=parsed_resume,
        parsed_jd=parsed_jd,
        career_level=CareerLevel.JUNIOR,
        normalized_cv_skills=norm_cv,
        normalized_jd_required=norm_req,
        normalized_jd_preferred=norm_pref,
    )
    assert 0.0 <= deep_out.overall_score <= 100.0
    assert "Python" in deep_out.matched_skills
    assert "Kubernetes" in deep_out.missing_skills


# 12. Optional live ESCO API smoke test (excluded in offline CI via -m "not live_esco")
@pytest.mark.live_esco
def test_live_esco_api_search_smoke() -> None:
    provider = ESCOProvider(settings=Settings(OPEN_DATA_PROVIDER="esco", OPEN_DATA_TIMEOUT_SECONDS=10.0))
    results = provider.search_skill("Python")
    assert len(results) >= 1
    first = results[0]
    assert first.preferred_label
    assert first.uri.startswith("http")
    if first.source == ESCOProvider.LIVE_SOURCE_LABEL:
        assert first.canonical_uri == first.uri
        assert first.external_id is not None
        assert first.is_fallback is False
