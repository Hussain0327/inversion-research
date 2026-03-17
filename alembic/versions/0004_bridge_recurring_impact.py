"""add_bridge_recurring_impact

Revision ID: 0004_bridge_recurring_impact
Revises: 0003_schema_hardening
Create Date: 2026-03-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004_bridge_recurring_impact"
down_revision: Union[str, None] = "0003_schema_hardening"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "bridge_scenarios",
        sa.Column(
            "recurring_ebitda_impact",
            sa.Numeric(precision=18, scale=2),
            server_default="0",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("bridge_scenarios", "recurring_ebitda_impact")
