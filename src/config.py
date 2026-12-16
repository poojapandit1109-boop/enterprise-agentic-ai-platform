from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application configuration."""

    app_name: str = "Enterprise Agentic AI Platform"
    app_env: str = "development"
    debug: bool = False

    # LLM provider: mock or openai
    llm_provider: Literal["mock", "openai"] = "mock"

    # OpenAI configuration
    openai_api_key: str = Field(default="")

    # Application database configuration
    database_url: str
    redis_url: str

    # Dedicated least-privilege SQL execution database
    sql_readonly_database_url: str = Field(default="")

    # API documentation exposure.
    # None means automatically disable documentation in production.
    api_docs_enabled: bool | None = None

    # Observability configuration
    langfuse_secret_key: str = ""
    langfuse_public_key: str = ""
    langfuse_host: str = ""

    @field_validator("app_env", mode="before")
    @classmethod
    def normalize_app_env(cls, value: str) -> str:
        """Normalize the deployment environment name."""

        if not isinstance(value, str) or not value.strip():
            raise ValueError("APP_ENV must be a non-empty string.")

        return value.strip().lower()

    @field_validator("llm_provider", mode="before")
    @classmethod
    def normalize_llm_provider(cls, value: str) -> str:
        """Accept supported LLM providers case-insensitively."""

        if not isinstance(value, str):
            raise TypeError("LLM_PROVIDER must be a string.")

        return value.strip().lower()

    @property
    def expose_api_docs(self) -> bool:
        """Determine whether API documentation endpoints are exposed."""

        if self.api_docs_enabled is not None:
            return self.api_docs_enabled

        return self.app_env != "production"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()
