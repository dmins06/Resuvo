from app.infrastructure.ai.factory import get_ai_provider
from app.infrastructure.ai.gemini_provider import GeminiProvider
from app.infrastructure.ai.interface import AIProvider, RecommendationItem
from app.infrastructure.ai.rule_based_provider import RuleBasedRecommendationProvider

__all__ = [
    "AIProvider",
    "GeminiProvider",
    "RecommendationItem",
    "RuleBasedRecommendationProvider",
    "get_ai_provider",
]
