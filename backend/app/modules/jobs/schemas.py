from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import CareerLevel


class JobCreateRequest(BaseModel):
    """Payload for creating and parsing a target job description."""

    title: str = Field(..., min_length=1, max_length=255)
    company: str | None = Field(default=None, max_length=255)
    raw_text: str = Field(..., min_length=1)
    career_level: CareerLevel = CareerLevel.JUNIOR

    @field_validator("title", "raw_text")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped

    @field_validator("company")
    @classmethod
    def _clean_company(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class JobDescriptionResponse(BaseModel):
    """Serialized representation of a stored job description."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    company: str | None = None
    raw_text: str
    career_level: CareerLevel
    parsed_json: dict[str, Any] | None = None
    created_at: datetime
