"""slip leg verified

Revision ID: a9d2e6f41b73
Revises: f3b8c1d7a4e6
Create Date: 2026-12-30 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a9d2e6f41b73'
down_revision: Union[str, Sequence[str], None] = 'f3b8c1d7a4e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The slips saved so far: every analysis is kept, so the one behind each selection is the last
# made before saving with exactly the probability of the slip. Where it isn't there, 1X2 and
# over/under 2.5 stay empty; for the other markets nobody publishes an average, so the answer is
# known. (model_probability is empty only in the analyses older than market_probability.)
RECOVER = """
UPDATE simulated_slip_legs SET verified = COALESCE((
    SELECT p.market_probability IS NOT NULL
    FROM predictions p
    JOIN analysis_versions v ON v.id = p.analysis_version_id
    JOIN simulated_slips s ON s.id = simulated_slip_legs.slip_id
    WHERE p.market_outcome_id = simulated_slip_legs.market_outcome_id
      AND p.probability = simulated_slip_legs.probability
      AND p.model_probability IS NOT NULL
      AND v.computed_at <= s.saved_at
    ORDER BY v.computed_at DESC, v.id DESC
    LIMIT 1
), (
    SELECT false
    FROM market_outcomes o
    JOIN markets m ON m.id = o.market_id
    WHERE o.id = simulated_slip_legs.market_outcome_id
      AND m.category <> 'MATCH_RESULT'
      AND NOT (m.category = 'TOTAL_GOALS' AND m.line = 2.5)
))
WHERE verified IS NULL
"""


def upgrade() -> None:
    op.add_column('simulated_slip_legs', sa.Column('verified', sa.Boolean(), nullable=True))
    op.execute(RECOVER)


def downgrade() -> None:
    op.drop_column('simulated_slip_legs', 'verified')
