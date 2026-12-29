"""add data_updates, and store kickoff times of played matches in real UTC

Revision ID: 92eea07916b4
Revises: 47e8dcc15c1c
Create Date: 2026-12-29 16:50:07.572304

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '92eea07916b4'
down_revision: Union[str, Sequence[str], None] = '47e8dcc15c1c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('data_updates',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('dataset', sa.String(length=32), nullable=False),
    sa.Column('last_attempt_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_error', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('dataset')
    )
    # football-data.co.uk gives UK local time, which used to be saved as if it were
    # UTC: one hour late from the end of March to the end of October. Every finished
    # match comes from there; upcoming ones came from football-data.org, already UTC.
    op.execute(
        "UPDATE matches SET kickoff_utc = (kickoff_utc AT TIME ZONE 'UTC') AT TIME ZONE 'Europe/London' "
        "WHERE status = 'FINISHED'"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE matches SET kickoff_utc = (kickoff_utc AT TIME ZONE 'Europe/London') AT TIME ZONE 'UTC' "
        "WHERE status = 'FINISHED'"
    )
    op.drop_table('data_updates')
