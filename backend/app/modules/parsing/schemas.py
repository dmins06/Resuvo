
from pydantic import BaseModel, Field


class ContactInfo(BaseModel):
    """Extracted candidate contact signals without fabrication."""

    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    location: str | None = None

    @property
    def has_email(self) -> bool:
        return bool(self.email)

    @property
    def has_phone(self) -> bool:
        return bool(self.phone)

    @property
    def has_links(self) -> bool:
        return bool(self.linkedin_url or self.github_url or self.portfolio_url)


class ParsedResume(BaseModel):
    """Structured representation of an extracted and sanitized resume."""

    contact: ContactInfo = Field(default_factory=ContactInfo)
    summary: str = ""
    education: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    sections_detected: list[str] = Field(default_factory=list)
    word_count: int = 0
    bullet_count: int = 0
    line_count: int = 0
    estimated_years_experience: float = 0.0
    parse_warnings: list[str] = Field(default_factory=list)
    prompt_injection_flags: list[str] = Field(default_factory=list)
    is_scanned_suspect: bool = False
    raw_text: str = ""


class ParsedJobDescription(BaseModel):
    """Structured representation of a sanitized job description."""

    title: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    all_skills: list[str] = Field(default_factory=list)
    experience_years_required: float | None = None
    education_requirements: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    prompt_injection_flags: list[str] = Field(default_factory=list)
    raw_text: str = ""
