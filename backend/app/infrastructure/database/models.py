import uuid
from datetime import UTC, datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AnalysisStatus, CareerLevel, UserRole
from app.infrastructure.database.session import Base


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    """Registered platform user (candidate or administrator)."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    role: Mapped[str] = mapped_column(
        String(50), nullable=False, default=UserRole.CANDIDATE.value, index=True
    )
    target_career_level: Mapped[str] = mapped_column(
        String(50), nullable=False, default=CareerLevel.JUNIOR.value
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    resumes: Mapped[list["Resume"]] = relationship(
        "Resume", back_populates="user", cascade="all, delete-orphan"
    )
    job_descriptions: Mapped[list["JobDescription"]] = relationship(
        "JobDescription", back_populates="user", cascade="all, delete-orphan"
    )
    analysis_sessions: Mapped[list["AnalysisSession"]] = relationship(
        "AnalysisSession", back_populates="user", cascade="all, delete-orphan"
    )
    created_scoring_profiles: Mapped[list["ScoringProfile"]] = relationship(
        "ScoringProfile", back_populates="creator"
    )


class Resume(Base):
    """Logical resume entity owned by a candidate, supporting multiple versions."""

    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    current_version_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    user: Mapped["User"] = relationship("User", back_populates="resumes")
    versions: Mapped[list["ResumeVersion"]] = relationship(
        "ResumeVersion",
        back_populates="resume",
        cascade="all, delete-orphan",
        order_by="ResumeVersion.version_number",
    )
    analysis_sessions: Mapped[list["AnalysisSession"]] = relationship(
        "AnalysisSession", back_populates="resume", cascade="all, delete-orphan"
    )


class ResumeVersion(Base):
    """Immutable snapshot of an uploaded resume file and its parsed structure."""

    __tablename__ = "resume_versions"
    __table_args__ = (
        UniqueConstraint("resume_id", "version_number", name="uq_resume_versions_resume_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    resume_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parsed_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    parse_warnings: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    resume: Mapped["Resume"] = relationship("Resume", back_populates="versions")
    analysis_sessions: Mapped[list["AnalysisSession"]] = relationship(
        "AnalysisSession", back_populates="resume_version", cascade="all, delete-orphan"
    )


class JobDescription(Base):
    """Job description provided by a user for Deep Scan matching."""

    __tablename__ = "job_descriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    career_level: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    parsed_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    user: Mapped["User"] = relationship("User", back_populates="job_descriptions")
    analysis_sessions: Mapped[list["AnalysisSession"]] = relationship(
        "AnalysisSession", back_populates="job_description", passive_deletes=True
    )


class ScoringProfile(Base):
    """Versioned scoring configuration per scan type and career level."""

    __tablename__ = "scoring_profiles"
    __table_args__ = (
        UniqueConstraint(
            "scan_type",
            "career_level",
            "version",
            name="uq_scoring_profiles_scan_level_version",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    scan_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    career_level: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    is_provisional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    creator: Mapped[Optional["User"]] = relationship(
        "User", back_populates="created_scoring_profiles"
    )
    weights: Mapped[list["ScoringWeight"]] = relationship(
        "ScoringWeight", back_populates="profile", cascade="all, delete-orphan"
    )
    analysis_sessions: Mapped[list["AnalysisSession"]] = relationship(
        "AnalysisSession", back_populates="scoring_profile"
    )


class ScoringWeight(Base):
    """Individual criterion weight within a ScoringProfile."""

    __tablename__ = "scoring_weights"
    __table_args__ = (
        UniqueConstraint("profile_id", "criterion_key", name="uq_scoring_weights_profile_criterion"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    profile_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("scoring_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion_key: Mapped[str] = mapped_column(String(100), nullable=False)
    criterion_label: Mapped[str] = mapped_column(String(255), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    profile: Mapped["ScoringProfile"] = relationship("ScoringProfile", back_populates="weights")


class AnalysisSession(Base):
    """Execution lifecycle record for a Quick Scan or Deep Scan analysis."""

    __tablename__ = "analysis_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("resume_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_description_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("job_descriptions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scoring_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scoring_profiles.id"), nullable=False, index=True
    )
    scan_type: Mapped[str] = mapped_column(String(50), nullable=False)
    career_level: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=AnalysisStatus.PENDING.value, index=True
    )
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )

    user: Mapped["User"] = relationship("User", back_populates="analysis_sessions")
    resume: Mapped["Resume"] = relationship("Resume", back_populates="analysis_sessions")
    resume_version: Mapped["ResumeVersion"] = relationship(
        "ResumeVersion", back_populates="analysis_sessions"
    )
    job_description: Mapped[Optional["JobDescription"]] = relationship(
        "JobDescription", back_populates="analysis_sessions"
    )
    scoring_profile: Mapped["ScoringProfile"] = relationship(
        "ScoringProfile", back_populates="analysis_sessions"
    )
    result: Mapped[Optional["AnalysisResult"]] = relationship(
        "AnalysisResult",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )


class AnalysisResult(Base):
    """Structured scoring, skill gaps, and explanation produced for an AnalysisSession."""

    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("analysis_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    keyword_match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    semantic_similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    criterion_scores_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    matched_skills_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    missing_skills_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    strengths_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    issues_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    open_data_source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    open_data_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ai_provider_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    session: Mapped["AnalysisSession"] = relationship("AnalysisSession", back_populates="result")
    recommendations: Mapped[list["Recommendation"]] = relationship(
        "Recommendation", back_populates="analysis_result", cascade="all, delete-orphan"
    )


class Recommendation(Base):
    """Actionable improvement item linked to an AnalysisResult."""

    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    analysis_result_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("analysis_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    issue: Mapped[str] = mapped_column(Text, nullable=False)
    criterion: Mapped[str] = mapped_column(String(100), nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_improvement: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    analysis_result: Mapped["AnalysisResult"] = relationship(
        "AnalysisResult", back_populates="recommendations"
    )


class Skill(Base):
    """Cached canonical skill taxonomy entry (e.g., from ESCO)."""

    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    canonical_uri: Mapped[str] = mapped_column(String(512), unique=True, nullable=False, index=True)
    preferred_label: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    alt_labels_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    skill_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_source: Mapped[str] = mapped_column(String(100), nullable=False, default="ESCO")
    dataset_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cached_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    occupation_links: Mapped[list["OccupationSkill"]] = relationship(
        "OccupationSkill", back_populates="skill", cascade="all, delete-orphan"
    )


class Occupation(Base):
    """Cached canonical occupation taxonomy entry (e.g., from ESCO)."""

    __tablename__ = "occupations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    canonical_uri: Mapped[str] = mapped_column(String(512), unique=True, nullable=False, index=True)
    preferred_label: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    isco_group: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_source: Mapped[str] = mapped_column(String(100), nullable=False, default="ESCO")
    dataset_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cached_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    skill_links: Mapped[list["OccupationSkill"]] = relationship(
        "OccupationSkill", back_populates="occupation", cascade="all, delete-orphan"
    )


class OccupationSkill(Base):
    """Many-to-many mapping between Occupation and Skill with relation type."""

    __tablename__ = "occupation_skills"
    __table_args__ = (
        UniqueConstraint("occupation_id", "skill_id", name="uq_occupation_skills_occ_skill"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    occupation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("occupations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relation_type: Mapped[str] = mapped_column(String(50), nullable=False)

    occupation: Mapped["Occupation"] = relationship("Occupation", back_populates="skill_links")
    skill: Mapped["Skill"] = relationship("Skill", back_populates="occupation_links")


class DataSource(Base):
    """Configured external open-data taxonomy provider (e.g., ESCO)."""

    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    provider_type: Mapped[str] = mapped_column(String(50), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="ACTIVE")
    dataset_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    attribution_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    config_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
