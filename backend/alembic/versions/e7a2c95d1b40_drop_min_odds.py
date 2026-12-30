"""drop the minimum odds of saved slips, replaced by the average cost

Revision ID: e7a2c95d1b40
Revises: d4f1b6c82e35
Create Date: 2026-12-30 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e7a2c95d1b40'
down_revision: Union[str, Sequence[str], None] = 'd4f1b6c82e35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column('simulated_slip_legs', 'min_odds')


def downgrade() -> None:
    # The old minimum was 3% or 8% above the fair odds; the fair odds are the nearest
    # thing that can be worked out from what is left.
    op.add_column('simulated_slip_legs', sa.Column('min_odds', sa.Float(), nullable=True))
    op.execute('UPDATE simulated_slip_legs SET min_odds = 1 / probability')
    op.alter_column('simulated_slip_legs', 'min_odds', nullable=False)
