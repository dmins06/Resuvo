from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import CareerLevel, ScanType, UserRole


class AdminUserUpdateRequest(BaseModel):
    """Payload for updating a user's active status or role."""

    is_active: bool | None = None
    role: UserRole | None = None


class ScoringWeightInput(BaseModel):
    """Input criterion weight for creating or versioning a scoring profile."""

    id: str | None = None
    criterion_key: str = Field(..., min_length=1, max_length=100)
    criterion_label: str = Field(..., min_length=1, max_length=255)
    weight: float = Field(..., ge=0.0, le=1.0)
    description: str | None = None

    @field_validator("criterion_key", "criterion_label")
    @classmethod
    def _strip_required(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped


class ScoringWeightResponse(BaseModel):
    """Serialized criterion weight attached to a scoring profile."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    criterion_key: str
    criterion_label: str
    weight: float
    description: str | None = None


class ScoringProfileCreateRequest(BaseModel):
    """Payload to create a new scoring profile version for a (scan_type, career_level)."""

    name: str = Field(..., min_length=1, max_length=255)
    scan_type: ScanType
    career_level: CareerLevel
    description: str | None = None
    is_provisional: bool = False
    weights: list[ScoringWeightInput] = Field(..., min_length=1)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("name must not be blank.")
        return stripped


class ScoringProfileUpdateRequest(BaseModel):
    """Payload to publish a new immutable scoring profile version based on an existing profile."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    is_provisional: bool | None = None
    weights: list[ScoringWeightInput] = Field(..., min_length=1)

    @field_validator("name")
    @classmethod
    def _strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("name must not be blank.")
        return stripped


class ScoringProfileResponse(BaseModel):
    """Serialized scoring profile with its nested criterion weights."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    scan_type: ScanType
    career_level: CareerLevel
    version: int
    is_active: bool
    is_provisional: bool
    description: str | None = None
    created_at: datetime
    weights: list[ScoringWeightResponse]


class DataSourceUpdateRequest(BaseModel):
    """Payload to enable/disable or update metadata for an open-data source."""

    is_enabled: bool | None = None
    status: str | None = Field(default=None, max_length=50)
    dataset_version: str | None = Field(default=None, max_length=100)
    base_url: str | None = Field(default=None, max_length=512)


class DataSourceResponse(BaseModel):
    """Serialized representation of a configured open-data provider."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    provider_type: str
    base_url: str
    is_enabled: bool
    status: str
    dataset_version: str = ""
    attribution_text: str = ""
    last_checked_at: datetime | None = None

    @field_validator("dataset_version", "attribution_text", mode="before")
    @classmethod
    def _coerce_none_str(cls, value: Any) -> str:
        return "" if value is None else str(value)


class SystemHealthResponse(BaseModel):
    """Platform-wide health diagnostics and aggregate counts."""

    status: str
    app: str
    version: str
    database: str
    ai_provider: str
    open_data_provider: str
    total_users: int
    total_resumes: int
    total_analyses: int
    active_scoring_profiles: int
