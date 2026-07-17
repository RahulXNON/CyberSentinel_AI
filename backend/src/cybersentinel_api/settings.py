"""Typed environment-backed application settings."""

from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Validate configuration once at application startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Environment = "development"
    log_level: LogLevel = "INFO"
    database_url: str | None = None
    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_ttl_seconds: int = Field(default=3600, ge=60, le=86400)

    @model_validator(mode="after")
    def require_database_in_production(self) -> "Settings":
        """Prevent a deployed production API from starting without PostgreSQL."""
        if self.environment == "production" and self.database_url is None:
            raise ValueError("DATABASE_URL is required when ENVIRONMENT is production")
        return self

    @model_validator(mode="after")
    def require_strong_jwt_secret(self) -> "Settings":
        """Reject missing or weak signing secrets outside local development."""
        if self.jwt_secret_key is not None:
            if len(self.jwt_secret_key.get_secret_value()) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
        elif self.environment == "production":
            raise ValueError(
                "JWT_SECRET_KEY is required when ENVIRONMENT is production"
            )
        return self
