"""selections by family of markets

Revision ID: b7e2f4a90c15
Revises: a41d7c0e52b9
Create Date: 2026-12-29 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7e2f4a90c15'
down_revision: Union[str, Sequence[str], None] = 'a41d7c0e52b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FAMILY = sa.Enum('RESULT', 'GOALS', 'CORNERS', 'CARDS', 'FOULS', 'SHOTS', name='marketfamily')


def upgrade() -> None:
    FAMILY.create(op.get_bind())
    op.add_column('risk_selections', sa.Column('family', FAMILY, nullable=True))
    op.add_column('predictions', sa.Column('usual_probability', sa.Float(), nullable=True))
    # The analyses made so far have no selections by family: they stay in the database
    # but are no longer shown. AGGIORNA ANALISI makes the new ones.
    op.execute("UPDATE analysis_versions SET is_current = false WHERE is_current")


def downgrade() -> None:
    op.execute("DELETE FROM risk_selections WHERE family IS NOT NULL")
    op.drop_column('predictions', 'usual_probability')
    op.drop_column('risk_selections', 'family')
    FAMILY.drop(op.get_bind())
