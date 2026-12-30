"""price signals

Revision ID: f2d86b1c70a3
Revises: e5a17c93b4d8
Create Date: 2026-12-30 20:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'f2d86b1c70a3'
down_revision: str | Sequence[str] | None = 'e5a17c93b4d8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('price_signals',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('market_outcome_id', sa.Integer(), nullable=False),
    sa.Column('bookmaker_id', sa.Integer(), nullable=False),
    sa.Column('grade', sa.String(length=20), nullable=False),
    sa.Column('found_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('compared_until', sa.DateTime(timezone=True), nullable=False),
    sa.Column('decimal_odds', sa.Float(), nullable=False),
    sa.Column('above_average', sa.Float(), nullable=False),
    sa.Column('proportional_probability', sa.Float(), nullable=True),
    sa.Column('power_probability', sa.Float(), nullable=True),
    sa.Column('our_probability', sa.Float(), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['bookmaker_id'], ['bookmakers.id'], ),
    sa.ForeignKeyConstraint(['market_outcome_id'], ['market_outcomes.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_price_signals_market_outcome_id'), 'price_signals', ['market_outcome_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_price_signals_market_outcome_id'), table_name='price_signals')
    op.drop_table('price_signals')
