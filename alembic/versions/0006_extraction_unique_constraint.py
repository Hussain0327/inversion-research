"""add_extraction_unique_constraint

Revision ID: 0006_extraction_unique_constraint
Revises: 7b33a65cea80
Create Date: 2026-03-21

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006_extraction_unique_constraint"
down_revision: Union[str, None] = "7b33a65cea80"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Deduplicate existing rows before adding constraint: keep the earliest per group
    op.execute("""
        DELETE FROM extractions
        WHERE id NOT IN (
            SELECT DISTINCT ON (chunk_id, field_name, extraction_kind) id
            FROM extractions
            ORDER BY chunk_id, field_name, extraction_kind, extracted_at ASC
        )
    """)
    op.create_unique_constraint(
        "uq_extractions_chunk_field_kind",
        "extractions",
        ["chunk_id", "field_name", "extraction_kind"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_extractions_chunk_field_kind", "extractions", type_="unique")
