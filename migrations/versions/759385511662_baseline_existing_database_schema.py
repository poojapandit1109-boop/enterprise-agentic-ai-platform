"""baseline existing database schema

Revision ID: 759385511662
Revises: 
Create Date: 2026-10-31 18:48:55.221778

"""
from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = '759385511662'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""


def downgrade() -> None:
    """Downgrade schema."""
