import re
from abc import ABC, abstractmethod
from datetime import UTC, datetime

from pydantic import BaseModel, Field, model_validator


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _slugify_identifier(value: str) -> str:
    normalized = (value or "").strip().lower()
    normalized = normalized.replace("#", "sharp").replace("+", "plus")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    return slug or "unknown"


class NormalizedSkill(BaseModel):
    """Canonical ESCO-aligned skill representation with explicit provenance."""

    internal_id: str = ""
    external_id: str | None = None
    canonical_uri: str | None = None
    uri: str = ""
    raw_name: str
    preferred_label: str
    aliases: list[str] = Field(default_factory=list)
    language: str = "en"
    skill_type: str = "skill/competence"
    source: str = "esco_offline_fallback"
    dataset_version: str = ""
    retrieved_at: datetime = Field(default_factory=_utcnow)
    confidence: float = 1.0
    is_fallback: bool = False

    @model_validator(mode="after")
    def _ensure_identifiers_and_utc(self) -> "NormalizedSkill":
        if not self.internal_id:
            if self.uri.startswith("urn:"):
                self.internal_id = self.uri
            else:
                slug = _slugify_identifier(self.preferred_label or self.raw_name)
                self.internal_id = f"urn:resuvo:skill:{slug}"

        if not self.uri:
            self.uri = self.canonical_uri or self.internal_id

        if self.retrieved_at.tzinfo is None:
            self.retrieved_at = self.retrieved_at.replace(tzinfo=UTC)

        return self


class OccupationMatch(BaseModel):
    """Canonical ESCO-aligned occupation match with skill overlap metadata."""

    internal_id: str = ""
    canonical_uri: str | None = None
    uri: str = ""
    preferred_label: str
    description: str = ""
    matched_skills: list[str] = Field(default_factory=list)
    match_score: float = 0.0
    language: str = "en"
    source: str = "esco_offline_fallback"
    dataset_version: str = ""
    retrieved_at: datetime = Field(default_factory=_utcnow)
    is_fallback: bool = False

    @model_validator(mode="after")
    def _ensure_identifiers_and_utc(self) -> "OccupationMatch":
        if not self.internal_id:
            if self.uri.startswith("urn:"):
                self.internal_id = self.uri
            else:
                slug = _slugify_identifier(self.preferred_label)
                self.internal_id = f"urn:resuvo:occupation:{slug}"

        if not self.uri:
            self.uri = self.canonical_uri or self.internal_id

        if self.retrieved_at.tzinfo is None:
            self.retrieved_at = self.retrieved_at.replace(tzinfo=UTC)

        return self


class OpenDataProvider(ABC):
    """Abstract interface for external or offline open-data skill/occupation providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier of the provider (e.g., 'esco')."""

    @property
    @abstractmethod
    def dataset_version(self) -> str:
        """Version tag of the underlying dataset or API."""

    @abstractmethod
    def search_skill(self, query: str) -> list[NormalizedSkill]:
        """Search canonical skills matching the given query text."""

    @abstractmethod
    def get_skill_details(self, uri: str) -> NormalizedSkill | None:
        """Retrieve canonical skill details by URI."""

    @abstractmethod
    def search_occupation(self, query: str) -> list[OccupationMatch]:
        """Search canonical occupations matching the given query text."""
