"""slip bookmaker

Revision ID: d7b3f0c62e95
Revises: c4e8a1b97d20
Create Date: 2026-12-30 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd7b3f0c62e95'
down_revision: Union[str, Sequence[str], None] = 'c4e8a1b97d20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('simulated_slips', sa.Column('bookmaker', sa.String(length=40), nullable=True))
    # ePlay24 was the only site there was. A slip without any of its prices stays without one.
    op.execute(
        "UPDATE simulated_slips SET bookmaker = 'ePlay24' WHERE id IN "
        "(SELECT slip_id FROM simulated_slip_legs WHERE odds_source = 'ePlay24')"
    )


def downgrade() -> None:
    op.drop_column('simulated_slips', 'bookmaker')
