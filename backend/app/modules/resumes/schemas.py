from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResumeVersionResponse(BaseModel):
    """Serialized representation of a single uploaded resume version."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    resume_id: str
    version_number: int
    original_filename: str
    mime_type: str
    file_size_bytes: int
    file_hash: str
    parse_warnings: list[str] = Field(default_factory=list)
    parsed_json: dict[str, Any] | None = None
    created_at: datetime

    @field_validator("parse_warnings", mode="before")
    @classmethod
    def _coerce_warnings(cls, value: Any) -> list[str]:
        if value is None:
            return []
        return [str(item) for item in value]


class ResumeResponse(BaseModel):
    """Serialized representation of a logical resume and optional version history."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    current_version_id: str | None = None
    latest_version_number: int | None = None
    original_filename: str | None = None
    created_at: datetime
    updated_at: datetime
    versions: list[ResumeVersionResponse] | None = None
