"""shots and shots on target markets

Revision ID: c3d85a1f6e27
Revises: b7e2f4a90c15
Create Date: 2026-12-29 23:10:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c3d85a1f6e27'
down_revision: Union[str, Sequence[str], None] = 'b7e2f4a90c15'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE marketcategory ADD VALUE IF NOT EXISTS 'SHOTS'")
        op.execute("ALTER TYPE marketcategory ADD VALUE IF NOT EXISTS 'SHOTS_ON_TARGET'")


def downgrade() -> None:
    """Postgres cannot remove an enum value: SHOTS and SHOTS_ON_TARGET stay."""
