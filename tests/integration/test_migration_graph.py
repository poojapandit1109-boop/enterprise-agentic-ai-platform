from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_CONFIG = PROJECT_ROOT / "alembic.ini"

EXPECTED_BASELINE_REVISION = "759385511662"


def get_script_directory():
    """Load the project's Alembic migration graph."""

    config = Config(str(ALEMBIC_CONFIG))
    return ScriptDirectory.from_config(config)


def test_migration_graph_has_exactly_one_head():
    scripts = get_script_directory()

    assert len(scripts.get_heads()) == 1


def test_migration_graph_has_exactly_one_base():
    scripts = get_script_directory()

    assert scripts.get_bases() == [EXPECTED_BASELINE_REVISION]


def test_migration_revision_ids_are_unique():
    scripts = get_script_directory()

    revisions = [
        revision.revision
        for revision in scripts.walk_revisions()
    ]

    assert revisions
    assert len(revisions) == len(set(revisions))


def test_every_migration_parent_exists():
    scripts = get_script_directory()

    revision_ids = {
        revision.revision
        for revision in scripts.walk_revisions()
    }

    for revision in scripts.walk_revisions():
        parents = revision.down_revision

        if parents is None:
            continue

        if isinstance(parents, str):
            parents = (parents,)

        for parent in parents:
            assert parent in revision_ids, (
                f"Migration {revision.revision} references "
                f"missing parent {parent}."
            )


def test_baseline_migration_is_present():
    scripts = get_script_directory()

    revision = scripts.get_revision(
        EXPECTED_BASELINE_REVISION
    )

    assert revision is not None
    assert revision.down_revision is None
