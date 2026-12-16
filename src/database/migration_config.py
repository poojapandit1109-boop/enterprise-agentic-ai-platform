from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class MigrationSettings(BaseSettings):
    """Load only the configuration required by Alembic migrations."""

    database_url: str = Field(min_length=1)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Reject empty or whitespace-only database URLs."""

        if not value.strip():
            raise ValueError("DATABASE_URL must not be empty.")

        return value.strip()

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


def get_migration_database_url() -> str:
    """Return the database URL without loading unrelated application settings."""

    return MigrationSettings().database_url
