import pytest
from pydantic import ValidationError

from src.config import Settings


def make_settings(**overrides):
    """Build isolated settings without reading the local .env file."""

    values = {
        "database_url": "postgresql+psycopg://user:password@localhost/testdb",
        "redis_url": "redis://localhost:6379/0",
        "_env_file": None,
    }
    values.update(overrides)

    return Settings(**values)


def test_debug_defaults_to_false():
    settings = make_settings()

    assert settings.debug is False


def test_mock_is_the_default_llm_provider():
    settings = make_settings()

    assert settings.llm_provider == "mock"


def test_development_exposes_api_documentation_by_default():
    settings = make_settings(app_env="development")

    assert settings.expose_api_docs is True


def test_production_disables_api_documentation_by_default():
    settings = make_settings(app_env="production")

    assert settings.expose_api_docs is False


def test_staging_exposes_api_documentation_by_default():
    settings = make_settings(app_env="staging")

    assert settings.expose_api_docs is True


@pytest.mark.parametrize("app_env", ["PRODUCTION", " Production "])
def test_environment_name_is_normalized(app_env):
    settings = make_settings(app_env=app_env)

    assert settings.app_env == "production"
    assert settings.expose_api_docs is False


def test_api_documentation_can_be_explicitly_enabled_in_production():
    settings = make_settings(
        app_env="production",
        api_docs_enabled=True,
    )

    assert settings.expose_api_docs is True


def test_api_documentation_can_be_explicitly_disabled_in_development():
    settings = make_settings(
        app_env="development",
        api_docs_enabled=False,
    )

    assert settings.expose_api_docs is False


@pytest.mark.parametrize(
    ("provider", "expected"),
    [
        ("mock", "mock"),
        ("MOCK", "mock"),
        ("openai", "openai"),
        (" OpenAI ", "openai"),
    ],
)
def test_llm_provider_is_normalized(provider, expected):
    settings = make_settings(llm_provider=provider)

    assert settings.llm_provider == expected


@pytest.mark.parametrize(
    "provider",
    ["unknown", "anthropic", "", "   "],
)
def test_unsupported_llm_provider_is_rejected(provider):
    with pytest.raises(ValidationError):
        make_settings(llm_provider=provider)


def test_non_string_llm_provider_is_rejected():
    with pytest.raises(TypeError):
        make_settings(llm_provider=123)


def test_empty_environment_name_is_rejected():
    with pytest.raises(ValidationError):
        make_settings(app_env="   ")


def test_empty_openai_api_key_is_allowed_in_mock_mode():
    settings = make_settings(
        llm_provider="mock",
        openai_api_key="",
    )

    assert settings.llm_provider == "mock"
    assert settings.openai_api_key == ""

