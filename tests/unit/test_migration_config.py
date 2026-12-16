import pytest
from pydantic import ValidationError

from src.database.migration_config import (
    MigrationSettings,
    get_migration_database_url,
)

TEST_DATABASE_URL = (
    "postgresql+psycopg://user:password@localhost/testdb"
)


def test_migration_settings_load_database_url_without_redis():
    settings = MigrationSettings(
        database_url=TEST_DATABASE_URL,
        _env_file=None,
    )

    assert settings.database_url == TEST_DATABASE_URL


def test_migration_settings_ignore_unrelated_settings():
    settings = MigrationSettings(
        database_url=TEST_DATABASE_URL,
        redis_url="redis://localhost:6379/0",
        openai_api_key="",
        _env_file=None,
    )

    assert settings.database_url == TEST_DATABASE_URL


def test_migration_settings_reject_missing_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        MigrationSettings(_env_file=None)


@pytest.mark.parametrize("database_url", ["", "   ", "\t"])
def test_migration_settings_reject_blank_database_url(database_url):
    with pytest.raises(ValidationError):
        MigrationSettings(
            database_url=database_url,
            _env_file=None,
        )


def test_migration_settings_trim_database_url():
    settings = MigrationSettings(
        database_url=f"  {TEST_DATABASE_URL}  ",
        _env_file=None,
    )

    assert settings.database_url == TEST_DATABASE_URL


def test_environment_variable_overrides_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DATABASE_URL=postgresql://file-user:file-password@localhost/filedb\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)

    settings = MigrationSettings(_env_file=env_file)

    assert settings.database_url == TEST_DATABASE_URL


def test_get_migration_database_url_uses_environment(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)

    assert get_migration_database_url() == TEST_DATABASE_URL
