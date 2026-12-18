import pytest
from app.core.enums import CareerLevel, ScanType
from app.core.errors import ValidationError
from app.modules.parsing.parser import JobDescriptionParser, ResumeParserService
from app.modules.scoring.engine import (
    DEFAULT_DEEP_SCAN_WEIGHTS,
    DEFAULT_QUICK_SCAN_WEIGHTS,
    AdaptiveScoringEngine,
)
from app.modules.scoring.semantic import SemanticMatcher


def _build_sample_parsed_resume() -> tuple[ResumeParserService, object]:
    cv_text = """Jane Doe
jane.doe@example.com | +1-415-555-0123 | https://github.com/janedoe

Summary
Software engineer focused on Python backend systems and automated testing.

Education
B.Sc. in Computer Science, State University (2017 - 2021)

Experience
Backend Developer, CloudWorks (Jan 2021 - Present)
- Built Python and FastAPI APIs serving 10,000+ users with 99.9% uptime.
- Reduced PostgreSQL query latency by 40% via indexing and caching.
- Automated Docker deployments and CI/CD pipelines across 6 services.
- Implemented unit and integration test suites improving coverage by 30%.

Skills
Python, FastAPI, PostgreSQL, Docker, Git, Automated Testing, CI/CD, Linux

Projects
Telemetry Collector
- Designed event ingestion pipeline processing 2,000 requests per second.
- Scaled worker queues by 3x using asynchronous consumers.
"""
    parser = ResumeParserService()
    return parser, parser.parse_text(cv_text)


def _build_sample_parsed_jd():
    jd_text = """
Senior Backend Engineer

Required:
- 3+ years of backend development experience.
- Bachelor's degree in Computer Science.
- Python, FastAPI, PostgreSQL, Docker, Automated Testing.

Preferred:
- Kubernetes, Redis, CI/CD.
"""
    return JobDescriptionParser().parse(jd_text, title="Backend Engineer")


@pytest.mark.parametrize("career_level", list(CareerLevel))
def test_all_five_career_levels_produce_bounded_scores(career_level: CareerLevel) -> None:
    _, parsed_resume = _build_sample_parsed_resume()
    parsed_jd = _build_sample_parsed_jd()
    engine = AdaptiveScoringEngine()

    quick_out = engine.score(
        scan_type=ScanType.QUICK_SCAN,
        parsed_resume=parsed_resume,
        career_level=career_level,
    )
    assert 0.0 <= quick_out.overall_score <= 100.0
    assert len(quick_out.criterion_scores) == 7
    assert all(0.0 <= s <= 100.0 for s in quick_out.criterion_scores.values())
    assert "overall_score" in quick_out.explanation

    deep_out = engine.score(
        scan_type=ScanType.DEEP_SCAN,
        parsed_resume=parsed_resume,
        parsed_jd=parsed_jd,
        career_level=career_level,
    )
    assert 0.0 <= deep_out.overall_score <= 100.0
    assert len(deep_out.criterion_scores) == 5
    assert all(0.0 <= s <= 100.0 for s in deep_out.criterion_scores.values())
    assert "overall_score" in deep_out.explanation


def test_weight_validation_rejects_invalid_sums_negatives_and_missing_keys() -> None:
    # Empty weights
    with pytest.raises(ValidationError):
        AdaptiveScoringEngine.validate_weights({})

    # Sum != 1.0 (0.90)
    bad_sum = dict(DEFAULT_QUICK_SCAN_WEIGHTS)
    bad_sum["skills"] = 0.10
    with pytest.raises(ValidationError, match="sum to 1.0"):
        AdaptiveScoringEngine.validate_weights(bad_sum, expected_keys=list(DEFAULT_QUICK_SCAN_WEIGHTS.keys()))

    # Negative weight even if total sums to 1.0
    negative_weights = {
        "keyword_match": 0.50,
        "semantic_similarity": 0.25,
        "experience_match": 0.20,
        "education_qualifications": 0.15,
        "ats_readiness": -0.10,
    }
    with pytest.raises(ValidationError, match="between 0.0 and 1.0"):
        AdaptiveScoringEngine.validate_weights(
            negative_weights,
            expected_keys=list(DEFAULT_DEEP_SCAN_WEIGHTS.keys()),
        )

    # Missing key
    missing_key_weights = {
        "keyword_match": 0.40,
        "semantic_similarity": 0.25,
        "experience_match": 0.20,
        "education_qualifications": 0.15,
    }
    with pytest.raises(ValidationError, match="mismatch"):
        AdaptiveScoringEngine.validate_weights(
            missing_key_weights,
            expected_keys=list(DEFAULT_DEEP_SCAN_WEIGHTS.keys()),
        )


def test_scoring_determinism() -> None:
    _, parsed_resume = _build_sample_parsed_resume()
    parsed_jd = _build_sample_parsed_jd()
    engine = AdaptiveScoringEngine()

    q1 = engine.score_quick_scan(parsed_resume, career_level=CareerLevel.JUNIOR, weights=DEFAULT_QUICK_SCAN_WEIGHTS)
    q2 = engine.score_quick_scan(parsed_resume, career_level=CareerLevel.JUNIOR, weights=DEFAULT_QUICK_SCAN_WEIGHTS)
    assert q1.overall_score == q2.overall_score
    assert q1.criterion_scores == q2.criterion_scores
    assert q1.explanation == q2.explanation

    d1 = engine.score_deep_scan(
        parsed_resume,
        parsed_jd,
        career_level=CareerLevel.MIDDLE,
        weights=DEFAULT_DEEP_SCAN_WEIGHTS,
    )
    d2 = engine.score_deep_scan(
        parsed_resume,
        parsed_jd,
        career_level=CareerLevel.MIDDLE,
        weights=DEFAULT_DEEP_SCAN_WEIGHTS,
    )
    assert d1.overall_score == d2.overall_score
    assert d1.criterion_scores == d2.criterion_scores
    assert d1.explanation == d2.explanation


def test_senior_profile_does_not_penalize_strong_individual_contributor() -> None:
    ic_senior_cv = """Alex Rivera
alex.rivera@example.com | +1-650-555-0188 | https://github.com/alexrivera | https://linkedin.com/in/alexrivera

Summary
Principal Individual Contributor Systems Engineer specializing in distributed backends and reliability.

Education
M.Sc. in Computer Science, Tech Institute (2013 - 2015)

Experience
Staff Software Engineer (IC), ScaleGrid (Jan 2019 - Present)
- Architected distributed Python and Go services processing 50,000+ requests per second.
- Scaled PostgreSQL and Redis clusters, cutting p99 latency by 55% and saving $120k annually.
- Automated Kubernetes multi-region deployments and Terraform infrastructure pipelines.
- Delivered end-to-end observability, automated testing, and zero-downtime migrations.

Senior Software Engineer (IC), CoreData (Jun 2016 - Dec 2018)
- Engineered FastAPI and Docker microservices handling 10,000+ concurrent clients.
- Refactored legacy SQL pipelines improving throughput by 4x.

Skills
Python, Go, FastAPI, PostgreSQL, Redis, Docker, Kubernetes, AWS, Terraform, Linux, Git, CI/CD, Automated Testing, System Design

Projects
OpenTelemetry Exporter
- Built open-source exporter adopted across 25+ internal services.
"""
    senior_ic_jd = """
Staff Backend Engineer (Individual Contributor)

Required:
- 5+ years of distributed backend engineering experience.
- Master's or Bachelor's degree in Computer Science.
- Python, Go, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, Terraform, CI/CD.

Preferred:
- Redis, Linux, Automated Testing.
"""
    parser = ResumeParserService()
    parsed_resume = parser.parse_text(ic_senior_cv)
    parsed_jd = JobDescriptionParser().parse(senior_ic_jd, title="Staff Backend Engineer")
    engine = AdaptiveScoringEngine()

    quick_senior = engine.score_quick_scan(parsed_resume, career_level=CareerLevel.SENIOR)
    deep_senior = engine.score_deep_scan(parsed_resume, parsed_jd, career_level=CareerLevel.SENIOR)

    assert quick_senior.criterion_scores["experience"] >= 90.0
    assert quick_senior.overall_score >= 80.0
    assert deep_senior.criterion_scores["experience_match"] >= 90.0
    assert deep_senior.overall_score >= 75.0
    combined_issues = " ".join([*quick_senior.issues, *deep_senior.issues]).lower()
    assert "manager" not in combined_issues


class _FixedSemanticMatcher(SemanticMatcher):
    """Custom SemanticMatcher implementation to verify engine extensibility."""

    def __init__(self, fixed_score: float) -> None:
        self._fixed_score = fixed_score

    def compute_similarity(self, text_a: str, text_b: str) -> float:
        return self._fixed_score


def test_custom_weights_and_custom_semantic_matcher_extensibility() -> None:
    _, parsed_resume = _build_sample_parsed_resume()
    parsed_jd = _build_sample_parsed_jd()

    custom_matcher = _FixedSemanticMatcher(fixed_score=88.5)
    engine = AdaptiveScoringEngine(semantic_matcher=custom_matcher)

    custom_deep_weights = {
        "keyword_match": 0.25,
        "semantic_similarity": 0.40,
        "experience_match": 0.15,
        "education_qualifications": 0.10,
        "ats_readiness": 0.10,
    }
    output = engine.score_deep_scan(
        parsed_resume=parsed_resume,
        parsed_jd=parsed_jd,
        career_level=CareerLevel.JUNIOR,
        weights=custom_deep_weights,
        profile_id="custom-profile-v2",
        profile_version="2",
    )

    assert output.criterion_scores["semantic_similarity"] == 88.5
    assert output.applied_weights == custom_deep_weights
    assert output.profile_id == "custom-profile-v2"
    assert output.profile_version == "2"

    expected_total = round(
        sum(output.criterion_scores[k] * custom_deep_weights[k] for k in custom_deep_weights),
        2,
    )
    assert output.overall_score == expected_total
