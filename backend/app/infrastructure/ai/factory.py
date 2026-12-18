
from app.config.settings import Settings, get_settings
from app.infrastructure.ai.gemini_provider import GeminiProvider
from app.infrastructure.ai.interface import AIProvider
from app.infrastructure.ai.rule_based_provider import RuleBasedRecommendationProvider


def get_ai_provider(settings: Settings | None = None) -> AIProvider:
    """Factory returning the configured AI recommendation provider."""
    cfg = settings or get_settings()
    provider_name = (cfg.AI_PROVIDER or "gemini").strip().lower()
    if provider_name == "rule_based":
        return RuleBasedRecommendationProvider()
    return GeminiProvider(settings=cfg)
