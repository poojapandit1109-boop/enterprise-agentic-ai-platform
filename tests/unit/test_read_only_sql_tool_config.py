
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.tools import read_only_sql_tool


def test_missing_read_only_database_url_fails_closed(monkeypatch):
    monkeypatch.setattr(
        read_only_sql_tool,
        "get_settings",
        lambda: SimpleNamespace(sql_readonly_database_url=""),
    )

    create_engine_mock = MagicMock()
    monkeypatch.setattr(
        read_only_sql_tool,
        "create_engine",
        create_engine_mock,
    )

    with pytest.raises(RuntimeError, match="SQL_READONLY_DATABASE_URL"):
        read_only_sql_tool.ReadOnlySQLTool(
            allowed_tables={"tasks"},
        )

    create_engine_mock.assert_not_called()


def test_configured_read_only_database_url_creates_dedicated_engine(
    monkeypatch,
):
    monkeypatch.setattr(
        read_only_sql_tool,
        "get_settings",
        lambda: SimpleNamespace(
            sql_readonly_database_url=(
                "postgresql+psycopg://reader:fake-password@localhost/testdb"
            )
        ),
    )

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"

    create_engine_mock = MagicMock(return_value=mock_engine)
    monkeypatch.setattr(
        read_only_sql_tool,
        "create_engine",
        create_engine_mock,
    )

    tool = read_only_sql_tool.ReadOnlySQLTool(
        allowed_tables={"tasks"},
    )

    create_engine_mock.assert_called_once_with(
        "postgresql+psycopg://reader:fake-password@localhost/testdb",
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        pool_timeout=5,
        pool_recycle=300,
    )

    assert tool.engine is mock_engine
    tool.close()
    mock_engine.dispose.assert_called_once()


def test_injected_engine_does_not_load_database_settings(monkeypatch):
    def unexpected_settings_access():
        raise AssertionError(
            "Injected database engine should not load application settings."
        )

    monkeypatch.setattr(
        read_only_sql_tool,
        "get_settings",
        unexpected_settings_access,
    )

    mock_engine = MagicMock()
    mock_engine.dialect.name = "postgresql"

    tool = read_only_sql_tool.ReadOnlySQLTool(
        allowed_tables={"tasks"},
        database_engine=mock_engine,
    )

    assert tool.engine is mock_engine
    assert tool._owns_engine is False

    tool.close()
    mock_engine.dispose.assert_not_called()
