from collections.abc import Sequence

from app.core.enums import CareerLevel, ScanType
from app.core.errors import ValidationError
from app.modules.open_data.interface import NormalizedSkill
from app.modules.parsing.schemas import ParsedJobDescription, ParsedResume
from app.modules.scoring.schemas import CriterionEvaluation, ScoringOutput
from app.modules.scoring.semantic import SemanticMatcher, TfidfSemanticMatcher
from app.modules.scoring.strategies import DeepScanStrategy, QuickScanStrategy

DEFAULT_QUICK_SCAN_WEIGHTS: dict[str, float] = {
    "ats_compatibility": 0.15,
    "resume_structure": 0.15,
    "information_completeness": 0.10,
    "readability": 0.10,
    "skills": 0.20,
    "experience": 0.15,
    "content_quality": 0.15,
}

DEFAULT_DEEP_SCAN_WEIGHTS: dict[str, float] = {
    "keyword_match": 0.35,
    "semantic_similarity": 0.20,
    "experience_match": 0.20,
    "education_qualifications": 0.10,
    "ats_readiness": 0.15,
}

WEIGHT_SUM_TOLERANCE = 1e-4


class AdaptiveScoringEngine:
    """Deterministic weighted scoring engine supporting Quick Scan and Deep Scan strategies."""

    def __init__(self, semantic_matcher: SemanticMatcher | None = None) -> None:
        self._semantic_matcher = semantic_matcher or TfidfSemanticMatcher()
        self._quick_strategy = QuickScanStrategy()
        self._deep_strategy = DeepScanStrategy(semantic_matcher=self._semantic_matcher)

    @staticmethod
    def validate_weights(
        weights: dict[str, float],
        expected_keys: Sequence[str] | None = None,
    ) -> dict[str, float]:
        """Validate that weights are non-negative, match required keys, and sum to 1.0."""
        if not weights:
            raise ValidationError("Scoring weights dictionary cannot be empty.")

        for key, value in weights.items():
            if value is None or value < 0.0 or value > 1.0:
                raise ValidationError(
                    f"Weight for criterion '{key}' must be between 0.0 and 1.0 (got {value})."
                )

        if expected_keys is not None:
            expected_set = set(expected_keys)
            provided_set = set(weights.keys())
            if expected_set != provided_set:
                missing = sorted(expected_set - provided_set)
                extra = sorted(provided_set - expected_set)
                raise ValidationError(
                    f"Scoring weights keys mismatch. Missing={missing}, Extra={extra}."
                )

        total = sum(float(v) for v in weights.values())
        if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE:
            raise ValidationError(
                f"Scoring weights must sum to 1.0 (tolerance {WEIGHT_SUM_TOLERANCE}); got {total:.6f}."
            )

        return {k: float(v) for k, v in weights.items()}

    def compute_weighted_output(
        self,
        evaluations: dict[str, CriterionEvaluation],
        weights: dict[str, float],
        profile_id: str | None = None,
        profile_version: str | None = None,
        matched_skills: list[str] | None = None,
        missing_skills: list[str] | None = None,
    ) -> ScoringOutput:
        """Aggregate criterion evaluations deterministically using validated weights."""
        validated_weights = self.validate_weights(weights, expected_keys=list(evaluations.keys()))

        criterion_scores: dict[str, float] = {}
        strengths: list[str] = []
        issues: list[str] = []
        contribution_terms: list[str] = []

        raw_total = 0.0
        for key in sorted(evaluations.keys()):
            ev = evaluations[key]
            bounded_score = round(max(0.0, min(100.0, float(ev.score))), 2)
            weight = validated_weights[key]
            criterion_scores[key] = bounded_score
            contribution = bounded_score * weight
            raw_total += contribution
            contribution_terms.append(f"{key}({bounded_score:.2f}*{weight:.4f}={contribution:.2f})")
            strengths.extend(ev.strengths)
            issues.extend(ev.issues)

        overall_score = round(max(0.0, min(100.0, raw_total)), 2)
        explanation = (
            f"overall_score = sum(criterion_score * weight) = "
            f"{' + '.join(contribution_terms)} = {overall_score:.2f}"
        )

        return ScoringOutput(
            overall_score=overall_score,
            criterion_scores=criterion_scores,
            applied_weights=validated_weights,
            keyword_match_score=criterion_scores.get("keyword_match"),
            semantic_similarity_score=criterion_scores.get("semantic_similarity"),
            experience_match_score=criterion_scores.get("experience_match") or criterion_scores.get("experience"),
            matched_skills=list(matched_skills or []),
            missing_skills=list(missing_skills or []),
            strengths=list(dict.fromkeys(strengths)),
            issues=list(dict.fromkeys(issues)),
            explanation=explanation,
            profile_id=profile_id,
            profile_version=profile_version,
            criterion_details=evaluations,
        )

    def score_quick_scan(
        self,
        parsed_resume: ParsedResume,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        weights: dict[str, float] | None = None,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        profile_id: str | None = None,
        profile_version: str | None = None,
    ) -> ScoringOutput:
        """Run deterministic Quick Scan scoring across 7 criteria."""
        applied_weights = weights if weights is not None else DEFAULT_QUICK_SCAN_WEIGHTS
        evaluations = self._quick_strategy.evaluate(
            parsed_resume=parsed_resume,
            career_level=career_level,
            normalized_cv_skills=normalized_cv_skills,
        )
        matched_skills = (
            list(dict.fromkeys(s.preferred_label for s in normalized_cv_skills))
            if normalized_cv_skills
            else list(parsed_resume.skills)
        )
        return self.compute_weighted_output(
            evaluations=evaluations,
            weights=applied_weights,
            profile_id=profile_id,
            profile_version=profile_version,
            matched_skills=matched_skills,
            missing_skills=[],
        )

    def score_deep_scan(
        self,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        weights: dict[str, float] | None = None,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        normalized_jd_required: Sequence[NormalizedSkill] | None = None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None = None,
        profile_id: str | None = None,
        profile_version: str | None = None,
    ) -> ScoringOutput:
        """Run deterministic Deep Scan scoring comparing Resume against JD."""
        applied_weights = weights if weights is not None else DEFAULT_DEEP_SCAN_WEIGHTS
        evaluations = self._deep_strategy.evaluate(
            parsed_resume=parsed_resume,
            career_level=career_level,
            parsed_jd=parsed_jd,
            normalized_cv_skills=normalized_cv_skills,
            normalized_jd_required=normalized_jd_required,
            normalized_jd_preferred=normalized_jd_preferred,
        )
        matched_req, missing_req, matched_pref, missing_pref = self._deep_strategy.compute_skill_gap(
            parsed_resume=parsed_resume,
            parsed_jd=parsed_jd,
            normalized_cv_skills=normalized_cv_skills,
            normalized_jd_required=normalized_jd_required,
            normalized_jd_preferred=normalized_jd_preferred,
        )
        matched_all = list(dict.fromkeys([*matched_req, *matched_pref]))
        missing_all = list(dict.fromkeys([*missing_req, *missing_pref]))

        return self.compute_weighted_output(
            evaluations=evaluations,
            weights=applied_weights,
            profile_id=profile_id,
            profile_version=profile_version,
            matched_skills=matched_all,
            missing_skills=missing_all,
        )

    def score(
        self,
        scan_type: ScanType,
        parsed_resume: ParsedResume,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        parsed_jd: ParsedJobDescription | None = None,
        weights: dict[str, float] | None = None,
        normalized_cv_skills: Sequence[NormalizedSkill] | None = None,
        normalized_jd_required: Sequence[NormalizedSkill] | None = None,
        normalized_jd_preferred: Sequence[NormalizedSkill] | None = None,
        profile_id: str | None = None,
        profile_version: str | None = None,
    ) -> ScoringOutput:
        """Dispatch to Quick Scan or Deep Scan based on ScanType."""
        if scan_type == ScanType.QUICK_SCAN:
            return self.score_quick_scan(
                parsed_resume=parsed_resume,
                career_level=career_level,
                weights=weights,
                normalized_cv_skills=normalized_cv_skills,
                profile_id=profile_id,
                profile_version=profile_version,
            )
        if parsed_jd is None:
            raise ValidationError("parsed_jd is required for DEEP_SCAN scoring.")
        return self.score_deep_scan(
            parsed_resume=parsed_resume,
            parsed_jd=parsed_jd,
            career_level=career_level,
            weights=weights,
            normalized_cv_skills=normalized_cv_skills,
            normalized_jd_required=normalized_jd_required,
            normalized_jd_preferred=normalized_jd_preferred,
            profile_id=profile_id,
            profile_version=profile_version,
        )
