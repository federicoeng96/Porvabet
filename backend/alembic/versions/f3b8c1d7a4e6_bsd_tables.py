"""bsd tables

Revision ID: f3b8c1d7a4e6
Revises: e7a2c95d1b40
Create Date: 2026-12-30 13:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'f3b8c1d7a4e6'
down_revision: Union[str, Sequence[str], None] = 'e7a2c95d1b40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('bsd_events',
    sa.Column('id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('competition', sa.String(length=16), nullable=False),
    sa.Column('season', sa.String(length=16), nullable=False),
    sa.Column('kickoff_utc', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('home_team_id', sa.Integer(), nullable=False),
    sa.Column('away_team_id', sa.Integer(), nullable=False),
    sa.Column('home_team', sa.String(length=128), nullable=False),
    sa.Column('away_team', sa.String(length=128), nullable=False),
    sa.Column('home_goals', sa.Integer(), nullable=True),
    sa.Column('away_goals', sa.Integer(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('bsd_answers',
    sa.Column('event_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('content', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['event_id'], ['bsd_events.id'], ),
    sa.PrimaryKeyConstraint('event_id', 'kind')
    )


def downgrade() -> None:
    op.drop_table('bsd_answers')
    op.drop_table('bsd_events')
