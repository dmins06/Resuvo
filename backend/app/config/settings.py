from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Resuvo"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    @field_validator("DEBUG", mode="before")
    @classmethod
    def _coerce_debug(cls, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on", "debug", "dev", "development"}:
                return True
            if normalized in {"0", "false", "no", "off", "release", "prod", "production"}:
                return False
        return bool(value)

    ALLOWED_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            "http://localhost:5175",
            "http://127.0.0.1:5175",
            "http://localhost:5176",
            "http://127.0.0.1:5176",
            "http://localhost:5177",
            "http://127.0.0.1:5177",
            "http://localhost:3000",
        ]
    )

    # Database
    DATABASE_URL: str = "sqlite:///./resuvo_local.db"
    SEED_DEMO_DATA: bool = True

    # Authentication
    AUTH_PROVIDER: str = "local"  # "local" | "supabase"
    JWT_SECRET_KEY: str = "resuvo-dev-secret-key-change-in-production-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # Supabase (optional)
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""
    SUPABASE_STORAGE_BUCKET: str = "resumes"

    # Storage & Upload
    STORAGE_PROVIDER: str = "local"  # "local" | "supabase"
    STORAGE_DIR: str = "./storage/uploads"
    MAX_UPLOAD_SIZE: int = 5 * 1024 * 1024  # 5 MB

    # AI Provider
    AI_PROVIDER: str = "gemini"  # "gemini" | "rule_based"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    AI_TIMEOUT_SECONDS: float = 15.0

    # Open Data Provider
    OPEN_DATA_PROVIDER: str = "esco"  # "esco" | "offline"
    ESCO_API_BASE_URL: str = "https://ec.europa.eu/esco/api"
    OPEN_DATA_TIMEOUT_SECONDS: float = 5.0
    OPEN_DATA_MAX_RETRIES: int = 2
    OPEN_DATA_CACHE_TTL_SECONDS: int = 86400


@lru_cache
def get_settings() -> Settings:
    return Settings()
