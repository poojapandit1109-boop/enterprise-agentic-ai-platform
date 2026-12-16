import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_CONFIG = PROJECT_ROOT / "alembic.ini"

TEST_DATABASE_URL = (
    "postgresql+psycopg://user:password@localhost/testdb"
)


def run_alembic_offline(environment):
    """Execute the actual Alembic offline migration command."""

    return subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(ALEMBIC_CONFIG),
            "upgrade",
            "head",
            "--sql",
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_alembic_generates_offline_sql_without_redis():
    environment = os.environ.copy()
    environment["DATABASE_URL"] = TEST_DATABASE_URL
    environment.pop("REDIS_URL", None)

    result = run_alembic_offline(environment)

    output = result.stdout + result.stderr

    assert result.returncode == 0, output
    assert "759385511662" in output
    assert "alembic_version" in output


def test_alembic_fails_safely_when_database_url_is_empty():
    environment = os.environ.copy()
    environment["DATABASE_URL"] = ""
    environment.pop("REDIS_URL", None)

    result = run_alembic_offline(environment)

    output = result.stdout + result.stderr

    assert result.returncode != 0
    assert "database_url" in output.lower()
    assert "REDIS_URL" not in output
