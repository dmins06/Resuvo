import logging
from typing import Any

import httpx
from pydantic import ValidationError as PydanticValidationError

from app.core.enums import CareerLevel, ScanType
from app.core.security import redact_pii
from app.infrastructure.ai.factory import get_ai_provider
from app.infrastructure.ai.interface import AIProvider, RecommendationItem
from app.infrastructure.ai.rule_based_provider import RuleBasedRecommendationProvider
from app.modules.parsing.schemas import ParsedJobDescription, ParsedResume
from app.modules.scoring.schemas import ScoringOutput

logger = logging.getLogger(__name__)


class RecommendationService:
    """Orchestrates AI recommendation generation with deterministic rule-based fallback."""

    def __init__(
        self,
        ai_provider: AIProvider | None = None,
        fallback_provider: RuleBasedRecommendationProvider | None = None,
    ) -> None:
        self._provider = ai_provider or get_ai_provider()
        self._fallback = fallback_provider or RuleBasedRecommendationProvider()

    @staticmethod
    def build_context(
        scoring_output: ScoringOutput,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription | None = None,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        scan_type: ScanType = ScanType.QUICK_SCAN,
    ) -> dict[str, Any]:
        """Build a PII-redacted context dictionary for recommendation generation."""
        criterion_details_serialized = {
            name: {
                "score": detail.score,
                "evidence": detail.evidence,
                "issues": detail.issues,
                "strengths": detail.strengths,
            }
            for name, detail in scoring_output.criterion_details.items()
        }

        return {
            "scan_type": scan_type.value,
            "career_level": career_level.value,
            "overall_score": scoring_output.overall_score,
            "criterion_scores": dict(scoring_output.criterion_scores),
            "criterion_details": criterion_details_serialized,
            "matched_skills": list(scoring_output.matched_skills),
            "missing_skills": list(scoring_output.missing_skills),
            "issues": list(scoring_output.issues),
            "strengths": list(scoring_output.strengths),
            "parse_warnings": list(parsed_resume.parse_warnings),
            "is_scanned_suspect": parsed_resume.is_scanned_suspect,
            "resume_excerpt": redact_pii(parsed_resume.raw_text)[:2500],
            "jd_excerpt": redact_pii(parsed_jd.raw_text)[:2000] if parsed_jd else "",
        }

    def generate_from_context(self, context: dict[str, Any]) -> tuple[list[RecommendationItem], str]:
        """Generate recommendations from a raw context dict with safe fallback."""
        try:
            items, source = self._provider.generate_recommendations(context)
            if items:
                return items, source
        except (
            httpx.HTTPError,
            PydanticValidationError,
            OSError,
            RuntimeError,
            ValueError,
            TypeError,
            KeyError,
            LookupError,
        ) as exc:
            logger.warning(
                "AI provider failed unexpectedly (%s); falling back to rule-based recommendations.",
                type(exc).__name__,
            )
        return self._fallback.generate_recommendations(context)

    def generate(
        self,
        scoring_output: ScoringOutput,
        parsed_resume: ParsedResume,
        parsed_jd: ParsedJobDescription | None = None,
        career_level: CareerLevel = CareerLevel.JUNIOR,
        scan_type: ScanType = ScanType.QUICK_SCAN,
    ) -> tuple[list[RecommendationItem], str]:
        """Build context from structured domain objects and return (recommendations, source)."""
        context = self.build_context(
            scoring_output=scoring_output,
            parsed_resume=parsed_resume,
            parsed_jd=parsed_jd,
            career_level=career_level,
            scan_type=scan_type,
        )
        return self.generate_from_context(context)
