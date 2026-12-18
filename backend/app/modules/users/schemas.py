
from pydantic import BaseModel, Field, field_validator

from app.core.enums import CareerLevel


class UserUpdateRequest(BaseModel):
    """Payload for updating the authenticated user's profile."""

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    target_career_level: CareerLevel | None = None

    @field_validator("full_name")
    @classmethod
    def _validate_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("full_name must not be blank.")
        return stripped
