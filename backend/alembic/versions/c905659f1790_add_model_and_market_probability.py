"""add model and market probability

Revision ID: c905659f1790
Revises: 92eea07916b4
Create Date: 2026-12-29 17:01:48.482195

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c905659f1790'
down_revision: Union[str, Sequence[str], None] = '92eea07916b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('predictions', sa.Column('model_probability', sa.Float(), nullable=True))
    op.add_column('predictions', sa.Column('market_probability', sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column('predictions', 'market_probability')
    op.drop_column('predictions', 'model_probability')
