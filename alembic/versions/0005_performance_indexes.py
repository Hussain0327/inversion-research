"""add_performance_indexes

Revision ID: 0005_performance_indexes
Revises: 0004_bridge_recurring_impact
Create Date: 2026-03-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_performance_indexes"
down_revision: Union[str, None] = "0004_bridge_recurring_impact"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_jobs_pending",
        "jobs",
        ["status", "job_type"],
        unique=False,
        postgresql_where=sa.text("status IN ('queued', 'running', 'retrying')"),
    )
    op.create_index(
        "ix_contradictions_pending",
        "contradictions",
        ["company_id", "review_status"],
        unique=False,
        postgresql_where=sa.text("review_status = 'pending'"),
    )
    op.create_index(
        "ix_documents_active",
        "documents",
        ["company_id", "uploaded_at"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_documents_active", table_name="documents")
    op.drop_index("ix_contradictions_pending", table_name="contradictions")
    op.drop_index("ix_jobs_pending", table_name="jobs")
