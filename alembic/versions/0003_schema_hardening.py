"""schema_hardening_cascades_constraints

Revision ID: 0003_schema_hardening
Revises: 0002_phase2
Create Date: 2026-03-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_schema_hardening"
down_revision: Union[str, None] = "0002_phase2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _replace_fk(
    table_name: str,
    constraint_name: str,
    referred_table: str,
    local_cols: list[str],
    remote_cols: list[str],
    *,
    ondelete: str,
) -> None:
    op.drop_constraint(constraint_name, table_name, type_="foreignkey")
    op.create_foreign_key(
        constraint_name,
        table_name,
        referred_table,
        local_cols,
        remote_cols,
        ondelete=ondelete,
    )


def upgrade() -> None:
    # Timestamp columns
    op.add_column(
        "document_chunks",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    for table_name in (
        "scorecard_runs",
        "scorecard_results",
        "scorecard_evidence",
        "contradictions",
        "bridge_scenarios",
        "bridge_scenario_evidence",
    ):
        op.add_column(
            table_name,
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )
        op.add_column(
            table_name,
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        )

    # Unique and check constraints
    op.create_unique_constraint(
        "uq_chunks_doc_page_idx",
        "document_chunks",
        ["document_id", "page_number", "chunk_index"],
    )
    op.create_check_constraint(
        "ck_extractions_confidence_range",
        "extractions",
        "confidence >= 0 AND confidence <= 1",
    )
    op.create_unique_constraint(
        "uq_scorecard_results_run_criterion",
        "scorecard_results",
        ["run_id", "criterion"],
    )
    op.create_check_constraint(
        "ck_scorecard_results_score_range",
        "scorecard_results",
        "score IS NULL OR (score >= 0 AND score <= 1)",
    )
    op.create_check_constraint(
        "ck_scorecard_results_weight_positive",
        "scorecard_results",
        "weight >= 0",
    )

    # Nullable transitions before recreating FKs.
    op.alter_column(
        "contradictions",
        "claim_extraction_id",
        existing_type=sa.UUID(),
        nullable=True,
    )
    op.alter_column(
        "contradictions",
        "evidence_extraction_id",
        existing_type=sa.UUID(),
        nullable=True,
    )

    # reviewed_by String -> UUID on contradiction / bridge tables.
    op.alter_column(
        "contradictions",
        "reviewed_by",
        existing_type=sa.String(length=255),
        type_=sa.UUID(),
        existing_nullable=True,
        postgresql_using="NULLIF(reviewed_by, '')::uuid",
    )
    op.alter_column(
        "bridge_scenarios",
        "reviewed_by",
        existing_type=sa.String(length=255),
        type_=sa.UUID(),
        existing_nullable=True,
        postgresql_using="NULLIF(reviewed_by, '')::uuid",
    )

    # Foreign keys with ON DELETE behavior.
    _replace_fk(
        "documents",
        "fk_documents_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "document_chunks",
        "fk_document_chunks_document_id_documents",
        "documents",
        ["document_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "extractions",
        "fk_extractions_chunk_id_document_chunks",
        "document_chunks",
        ["chunk_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "extractions",
        "fk_extractions_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "extraction_reviews",
        "fk_extraction_reviews_extraction_id_extractions",
        "extractions",
        ["extraction_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "scorecard_runs",
        "fk_scorecard_runs_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "scorecard_results",
        "fk_scorecard_results_run_id_scorecard_runs",
        "scorecard_runs",
        ["run_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "scorecard_results",
        "fk_scorecard_results_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "scorecard_evidence",
        "fk_scorecard_evidence_scorecard_result_id_scorecard_results",
        "scorecard_results",
        ["scorecard_result_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "scorecard_evidence",
        "fk_scorecard_evidence_extraction_id_extractions",
        "extractions",
        ["extraction_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "contradictions",
        "fk_contradictions_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "contradictions",
        "fk_contradictions_claim_extraction_id_extractions",
        "extractions",
        ["claim_extraction_id"],
        ["id"],
        ondelete="SET NULL",
    )
    _replace_fk(
        "contradictions",
        "fk_contradictions_evidence_extraction_id_extractions",
        "extractions",
        ["evidence_extraction_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_contradictions_reviewed_by_users",
        "contradictions",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )
    _replace_fk(
        "bridge_scenarios",
        "fk_bridge_scenarios_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_bridge_scenarios_reviewed_by_users",
        "bridge_scenarios",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )
    _replace_fk(
        "bridge_scenario_evidence",
        "fk_bridge_scenario_evidence_bridge_scenario_id_bridge_scenarios",
        "bridge_scenarios",
        ["bridge_scenario_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "bridge_scenario_evidence",
        "fk_bridge_scenario_evidence_extraction_id_extractions",
        "extractions",
        ["extraction_id"],
        ["id"],
        ondelete="CASCADE",
    )
    _replace_fk(
        "jobs",
        "fk_jobs_parent_job_id_jobs",
        "jobs",
        ["parent_job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    _replace_fk(
        "jobs",
        "fk_jobs_created_by_users",
        "users",
        ["created_by"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_bridge_scenarios_reviewed_by_users",
        "bridge_scenarios",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_contradictions_reviewed_by_users",
        "contradictions",
        type_="foreignkey",
    )

    _replace_fk(
        "jobs",
        "fk_jobs_created_by_users",
        "users",
        ["created_by"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "jobs",
        "fk_jobs_parent_job_id_jobs",
        "jobs",
        ["parent_job_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "bridge_scenario_evidence",
        "fk_bridge_scenario_evidence_extraction_id_extractions",
        "extractions",
        ["extraction_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "bridge_scenario_evidence",
        "fk_bridge_scenario_evidence_bridge_scenario_id_bridge_scenarios",
        "bridge_scenarios",
        ["bridge_scenario_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "bridge_scenarios",
        "fk_bridge_scenarios_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "contradictions",
        "fk_contradictions_evidence_extraction_id_extractions",
        "extractions",
        ["evidence_extraction_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "contradictions",
        "fk_contradictions_claim_extraction_id_extractions",
        "extractions",
        ["claim_extraction_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "contradictions",
        "fk_contradictions_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "scorecard_evidence",
        "fk_scorecard_evidence_extraction_id_extractions",
        "extractions",
        ["extraction_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "scorecard_evidence",
        "fk_scorecard_evidence_scorecard_result_id_scorecard_results",
        "scorecard_results",
        ["scorecard_result_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "scorecard_results",
        "fk_scorecard_results_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "scorecard_results",
        "fk_scorecard_results_run_id_scorecard_runs",
        "scorecard_runs",
        ["run_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "scorecard_runs",
        "fk_scorecard_runs_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "extraction_reviews",
        "fk_extraction_reviews_extraction_id_extractions",
        "extractions",
        ["extraction_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "extractions",
        "fk_extractions_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "extractions",
        "fk_extractions_chunk_id_document_chunks",
        "document_chunks",
        ["chunk_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "document_chunks",
        "fk_document_chunks_document_id_documents",
        "documents",
        ["document_id"],
        ["id"],
        ondelete="NO ACTION",
    )
    _replace_fk(
        "documents",
        "fk_documents_company_id_companies",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="NO ACTION",
    )

    op.alter_column(
        "bridge_scenarios",
        "reviewed_by",
        existing_type=sa.UUID(),
        type_=sa.String(length=255),
        existing_nullable=True,
        postgresql_using="reviewed_by::text",
    )
    op.alter_column(
        "contradictions",
        "reviewed_by",
        existing_type=sa.UUID(),
        type_=sa.String(length=255),
        existing_nullable=True,
        postgresql_using="reviewed_by::text",
    )

    op.execute(
        sa.text(
            "DELETE FROM contradictions "
            "WHERE claim_extraction_id IS NULL OR evidence_extraction_id IS NULL"
        )
    )
    op.alter_column(
        "contradictions",
        "evidence_extraction_id",
        existing_type=sa.UUID(),
        nullable=False,
    )
    op.alter_column(
        "contradictions",
        "claim_extraction_id",
        existing_type=sa.UUID(),
        nullable=False,
    )

    op.drop_constraint(
        "ck_scorecard_results_weight_positive",
        "scorecard_results",
        type_="check",
    )
    op.drop_constraint(
        "ck_scorecard_results_score_range",
        "scorecard_results",
        type_="check",
    )
    op.drop_constraint(
        "uq_scorecard_results_run_criterion",
        "scorecard_results",
        type_="unique",
    )
    op.drop_constraint(
        "ck_extractions_confidence_range",
        "extractions",
        type_="check",
    )
    op.drop_constraint(
        "uq_chunks_doc_page_idx",
        "document_chunks",
        type_="unique",
    )

    for table_name in (
        "bridge_scenario_evidence",
        "bridge_scenarios",
        "contradictions",
        "scorecard_evidence",
        "scorecard_results",
        "scorecard_runs",
    ):
        op.drop_column(table_name, "updated_at")
        op.drop_column(table_name, "created_at")
    op.drop_column("document_chunks", "updated_at")
