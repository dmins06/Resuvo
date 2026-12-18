from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from app.core.enums import RecommendationPriority


class RecommendationItem(BaseModel):
    """Structured, evidence-based improvement recommendation."""

    issue: str
    criterion: str
    evidence: str
    explanation: str
    suggested_improvement: str
    priority: RecommendationPriority


class AIProvider(ABC):
    """Abstract provider for generating actionable resume improvement recommendations."""

    @abstractmethod
    def generate_recommendations(self, context: dict[str, Any]) -> tuple[list[RecommendationItem], str]:
        """Return (recommendations, provider_source_label)."""
