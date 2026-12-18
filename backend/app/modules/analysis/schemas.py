from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.enums import (
    AnalysisStatus,
    CareerLevel,
    RecommendationPriority,
    ScanType,
)


class QuickScanRequest(BaseModel):
    """Payload to trigger a Quick Scan evaluation against a resume version."""

    resume_id: str
    resume_version_id: str | None = None
    career_level: CareerLevel | None = None


class DeepScanRequest(BaseModel):
    """Payload to trigger a Deep Scan evaluation comparing a resume against a JD."""

    resume_id: str
    resume_version_id: str | None = None
    job_description_id: str | None = None
    jd_text: str | None = None
    jd_title: str | None = None
    jd_company: str | None = None
    career_level: CareerLevel | None = None

    @model_validator(mode="after")
    def _validate_jd_source(self) -> "DeepScanRequest":
        has_id = bool(self.job_description_id and self.job_description_id.strip())
        has_text = bool(self.jd_text and self.jd_text.strip())
        if not has_id and not has_text:
            raise ValueError("Either 'job_description_id' or non-empty 'jd_text' must be provided.")
        return self


class CriterionScoreItem(BaseModel):
    """Single scored criterion item with weight and evidence."""

    key: str
    label: str
    score: float
    weight: float
    weighted_contribution: float
    evidence: str = ""


class RecommendationResponse(BaseModel):
    """Actionable improvement recommendation linked to an analysis."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    issue: str
    criterion: str
    evidence: str = ""
    explanation: str
    suggested_improvement: str
    priority: RecommendationPriority
    source: str


class AnalysisSummaryResponse(BaseModel):
    """Summary representation of an analysis session for list views."""

    id: str
    scan_type: ScanType
    career_level: CareerLevel
    status: AnalysisStatus
    resume_id: str
    resume_title: str | None = None
    resume_version_id: str
    job_description_id: str | None = None
    scoring_profile_id: str
    scoring_profile_version: int | None = None
    overall_score: float | None = None
    keyword_match_score: float | None = None
    semantic_similarity_score: float | None = None
    created_at: datetime
    completed_at: datetime | None = None


class AnalysisDetailResponse(AnalysisSummaryResponse):
    """Full analysis report including criterion breakdown, gaps, and recommendations."""

    experience_match_score: float | None = None
    criterion_scores: list[CriterionScoreItem] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    explanation: str | None = None
    open_data_source: str | None = None
    open_data_version: str | None = None
    ai_provider_used: str | None = None
    error_message: str | None = None
    recommendations: list[RecommendationResponse] = Field(default_factory=list)
