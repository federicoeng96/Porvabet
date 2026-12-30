"""price imports

Revision ID: e5a17c93b4d8
Revises: d7b3f0c62e95
Create Date: 2026-12-30 19:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'e5a17c93b4d8'
down_revision: str | Sequence[str] | None = 'd7b3f0c62e95'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE marketcategory ADD VALUE IF NOT EXISTS 'CORNERS_RESULT'")
    op.create_table('price_imports',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('imported_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('saved', sa.Integer(), nullable=False),
    sa.Column('already_there', sa.Integer(), nullable=False),
    sa.Column('rejected', sa.Integer(), nullable=False),
    sa.Column('new_matches', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.add_column('typed_odds', sa.Column('import_id', sa.Integer(), nullable=True))
    op.create_foreign_key('typed_odds_import_id_fkey', 'typed_odds', 'price_imports', ['import_id'], ['id'])
    op.alter_column('typed_odds', 'final_probability', nullable=True)
    op.execute(
        "INSERT INTO bookmakers (name, active, created_at, updated_at) SELECT 'bet365', true, now(), now() "
        "WHERE NOT EXISTS (SELECT 1 FROM bookmakers WHERE lower(name) = 'bet365')"
    )


def downgrade() -> None:
    """The imported prices are lost. Postgres cannot remove an enum value: CORNERS_RESULT stays."""
    op.execute("DELETE FROM typed_odds WHERE import_id IS NOT NULL OR final_probability IS NULL")
    op.alter_column('typed_odds', 'final_probability', nullable=False)
    op.drop_constraint('typed_odds_import_id_fkey', 'typed_odds', type_='foreignkey')
    op.drop_column('typed_odds', 'import_id')
    op.drop_table('price_imports')
    op.execute(
        "DELETE FROM bookmakers WHERE name = 'bet365' "
        "AND NOT EXISTS (SELECT 1 FROM typed_odds WHERE bookmaker_id = bookmakers.id)"
    )
