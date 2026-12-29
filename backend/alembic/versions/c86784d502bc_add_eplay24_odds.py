"""add eplay24 odds

Revision ID: c86784d502bc
Revises: c905659f1790
Create Date: 2026-12-29 17:05:51.263937

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c86784d502bc'
down_revision: Union[str, Sequence[str], None] = 'c905659f1790'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('eplay24_odds',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('market_outcome_id', sa.Integer(), nullable=False),
    sa.Column('decimal_odds', sa.Float(), nullable=True),
    sa.Column('entered_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('final_probability', sa.Float(), nullable=False),
    sa.Column('market_probability', sa.Float(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['market_outcome_id'], ['market_outcomes.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_eplay24_odds_market_outcome_id'), 'eplay24_odds', ['market_outcome_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_eplay24_odds_market_outcome_id'), table_name='eplay24_odds')
    op.drop_table('eplay24_odds')
