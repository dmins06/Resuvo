
from pydantic import BaseModel, Field


class CriterionEvaluation(BaseModel):
    """Evaluation result for a single scoring criterion (0..100)."""

    name: str
    score: float = Field(ge=0.0, le=100.0)
    evidence: str
    issues: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)


class ScoringOutput(BaseModel):
    """Deterministic weighted scoring output produced by AdaptiveScoringEngine."""

    overall_score: float = Field(ge=0.0, le=100.0)
    criterion_scores: dict[str, float] = Field(default_factory=dict)
    applied_weights: dict[str, float] = Field(default_factory=dict)
    keyword_match_score: float | None = None
    semantic_similarity_score: float | None = None
    experience_match_score: float | None = None
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    explanation: str = ""
    profile_id: str | None = None
    profile_version: str | None = None
    criterion_details: dict[str, CriterionEvaluation] = Field(default_factory=dict)
