"""bookmakers

Revision ID: c4e8a1b97d20
Revises: a9d2e6f41b73
Create Date: 2026-12-30 17:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c4e8a1b97d20'
down_revision: str | Sequence[str] | None = 'a9d2e6f41b73'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('bookmakers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=40), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    for name in ('ePlay24', 'Sisal', 'Betsson'):
        op.execute(f"INSERT INTO bookmakers (name, active, created_at, updated_at) VALUES ('{name}', true, now(), now())")

    op.rename_table('eplay24_odds', 'typed_odds')
    op.execute('ALTER INDEX ix_eplay24_odds_market_outcome_id RENAME TO ix_typed_odds_market_outcome_id')
    op.add_column('typed_odds', sa.Column('bookmaker_id', sa.Integer(), nullable=True))
    op.add_column('typed_odds', sa.Column('offered', sa.Boolean(), nullable=True))
    # Every price typed in so far was ePlay24's.
    op.execute("UPDATE typed_odds SET offered = true, bookmaker_id = (SELECT id FROM bookmakers WHERE name = 'ePlay24')")
    op.alter_column('typed_odds', 'bookmaker_id', nullable=False)
    op.alter_column('typed_odds', 'offered', nullable=False)
    op.create_foreign_key('typed_odds_bookmaker_id_fkey', 'typed_odds', 'bookmakers', ['bookmaker_id'], ['id'])

    op.add_column('predictions', sa.Column('typical_odds', sa.Float(), nullable=True))
    op.add_column('predictions', sa.Column('typical_source', sa.String(length=64), nullable=True))
    # Where an ePlay24 price took its place the typical one was not kept: this is close to
    # it, until the next analysis.
    op.execute(
        "UPDATE predictions SET "
        "typical_odds = CASE WHEN bookmaker_name = 'ePlay24' "
        "THEN GREATEST(1.01, ROUND((fair_odds / 1.067)::numeric, 2)) ELSE bookmaker_odds END, "
        "typical_source = CASE WHEN bookmaker_name = 'ePlay24' THEN 'stimata' ELSE bookmaker_name END"
    )


def downgrade() -> None:
    """Only ePlay24's prices fit in the old table: the others are lost."""
    op.drop_column('predictions', 'typical_source')
    op.drop_column('predictions', 'typical_odds')
    op.execute(
        "DELETE FROM typed_odds WHERE NOT offered "
        "OR bookmaker_id <> (SELECT id FROM bookmakers WHERE name = 'ePlay24')"
    )
    op.drop_constraint('typed_odds_bookmaker_id_fkey', 'typed_odds', type_='foreignkey')
    op.drop_column('typed_odds', 'offered')
    op.drop_column('typed_odds', 'bookmaker_id')
    op.execute('ALTER INDEX ix_typed_odds_market_outcome_id RENAME TO ix_eplay24_odds_market_outcome_id')
    op.rename_table('typed_odds', 'eplay24_odds')
    op.drop_table('bookmakers')
