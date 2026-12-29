"""risk level by odds: team goals markets, no more risk score

Revision ID: a41d7c0e52b9
Revises: c86784d502bc
Create Date: 2026-12-29 20:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a41d7c0e52b9'
down_revision: Union[str, Sequence[str], None] = 'c86784d502bc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE marketcategory ADD VALUE IF NOT EXISTS 'TEAM_GOALS'")
    op.drop_column('risk_selections', 'risk_score_raw')
    # The levels of the analyses made so far mean something else: they stay in the
    # database but are no longer shown. AGGIORNA ANALISI makes the new ones.
    op.execute("UPDATE analysis_versions SET is_current = false WHERE is_current")


def downgrade() -> None:
    """Postgres cannot remove an enum value: TEAM_GOALS stays."""
    op.add_column(
        'risk_selections', sa.Column('risk_score_raw', sa.Float(), nullable=False, server_default='0')
    )
    op.alter_column('risk_selections', 'risk_score_raw', server_default=None)
