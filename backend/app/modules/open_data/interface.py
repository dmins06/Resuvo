from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class NormalizedSkill(BaseModel):
    """Canonical ESCO-aligned skill representation."""

    raw_name: str
    uri: str
    preferred_label: str
    skill_type: str = "skill/competence"
    aliases: list[str] = Field(default_factory=list)
    source: str = "esco_offline_fallback"
    confidence: float = 1.0


class OccupationMatch(BaseModel):
    """Canonical ESCO-aligned occupation match with skill overlap metadata."""

    uri: str
    preferred_label: str
    description: str = ""
    matched_skills: list[str] = Field(default_factory=list)
    match_score: float = 0.0
    source: str = "esco_offline_fallback"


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
