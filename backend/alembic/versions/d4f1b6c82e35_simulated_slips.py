"""simulated slips

Revision ID: d4f1b6c82e35
Revises: c3d85a1f6e27
Create Date: 2026-12-30 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4f1b6c82e35'
down_revision: Union[str, Sequence[str], None] = 'c3d85a1f6e27'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('simulated_slips',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('saved_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('stake', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('simulated_slip_legs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slip_id', sa.Integer(), nullable=False),
    sa.Column('market_outcome_id', sa.Integer(), nullable=False),
    sa.Column('odds', sa.Float(), nullable=False),
    sa.Column('odds_source', sa.String(length=64), nullable=False),
    sa.Column('min_odds', sa.Float(), nullable=False),
    sa.Column('probability', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['market_outcome_id'], ['market_outcomes.id'], ),
    sa.ForeignKeyConstraint(['slip_id'], ['simulated_slips.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_simulated_slip_legs_slip_id'), 'simulated_slip_legs', ['slip_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_simulated_slip_legs_slip_id'), table_name='simulated_slip_legs')
    op.drop_table('simulated_slip_legs')
    op.drop_table('simulated_slips')
