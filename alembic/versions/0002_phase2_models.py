"""phase2_models — scorecard, contradiction, bridge tables

Revision ID: 0002_phase2
Revises: 0001_initial_v2
Create Date: 2026-03-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_phase2"
down_revision: Union[str, None] = "0001_initial_v2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- new enum types ---
    contradictionseverity = sa.Enum(
        "low", "medium", "high", "critical", name="contradictionseverity"
    )
    contradictionseverity.create(op.get_bind(), checkfirst=True)

    contradictionreviewstatus = sa.Enum(
        "pending", "confirmed", "dismissed", "resolved", name="contradictionreviewstatus"
    )
    contradictionreviewstatus.create(op.get_bind(), checkfirst=True)

    bridgereviewstatus = sa.Enum("draft", "reviewed", "approved", name="bridgereviewstatus")
    bridgereviewstatus.create(op.get_bind(), checkfirst=True)

    # --- scorecard_runs ---
    op.create_table(
        "scorecard_runs",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("weights_used", sa.JSON(), nullable=False),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_scorecard_runs_company_id_companies"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scorecard_runs")),
    )
    op.create_index(
        op.f("ix_scorecard_runs_company_id"),
        "scorecard_runs",
        ["company_id"],
        unique=False,
    )

    # --- scorecard_results ---
    op.create_table(
        "scorecard_results",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("run_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("criterion", sa.String(length=255), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["scorecard_runs.id"],
            name=op.f("fk_scorecard_results_run_id_scorecard_runs"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_scorecard_results_company_id_companies"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scorecard_results")),
    )
    op.create_index(
        op.f("ix_scorecard_results_run_id"),
        "scorecard_results",
        ["run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scorecard_results_company_id"),
        "scorecard_results",
        ["company_id"],
        unique=False,
    )

    # --- scorecard_evidence ---
    op.create_table(
        "scorecard_evidence",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("scorecard_result_id", sa.UUID(), nullable=False),
        sa.Column("extraction_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(
            ["scorecard_result_id"],
            ["scorecard_results.id"],
            name=op.f("fk_scorecard_evidence_scorecard_result_id_scorecard_results"),
        ),
        sa.ForeignKeyConstraint(
            ["extraction_id"],
            ["extractions.id"],
            name=op.f("fk_scorecard_evidence_extraction_id_extractions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scorecard_evidence")),
    )
    op.create_index(
        op.f("ix_scorecard_evidence_scorecard_result_id"),
        "scorecard_evidence",
        ["scorecard_result_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scorecard_evidence_extraction_id"),
        "scorecard_evidence",
        ["extraction_id"],
        unique=False,
    )

    # --- contradictions ---
    op.create_table(
        "contradictions",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("claim_extraction_id", sa.UUID(), nullable=False),
        sa.Column("evidence_extraction_id", sa.UUID(), nullable=False),
        sa.Column("contradiction_type", sa.String(length=255), nullable=False),
        sa.Column(
            "severity",
            sa.Enum(
                "low", "medium", "high", "critical",
                name="contradictionseverity", create_constraint=False,
            ),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "review_status",
            sa.Enum(
                "pending", "confirmed", "dismissed", "resolved",
                name="contradictionreviewstatus", create_constraint=False,
            ),
            nullable=False,
        ),
        sa.Column("reviewed_by", sa.String(length=255), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_contradictions_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["claim_extraction_id"],
            ["extractions.id"],
            name=op.f("fk_contradictions_claim_extraction_id_extractions"),
        ),
        sa.ForeignKeyConstraint(
            ["evidence_extraction_id"],
            ["extractions.id"],
            name=op.f("fk_contradictions_evidence_extraction_id_extractions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contradictions")),
    )
    op.create_index(
        op.f("ix_contradictions_company_id"),
        "contradictions",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        "ix_contradictions_company_id_severity",
        "contradictions",
        ["company_id", "severity"],
        unique=False,
    )

    # --- bridge_scenarios ---
    op.create_table(
        "bridge_scenarios",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("scenario_name", sa.String(length=255), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column(
            "fee_compression",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "settlement_reduction",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "fx_spread_savings",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "manual_close_reduction",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "working_capital_release",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "total_ebitda_impact",
            sa.Numeric(precision=18, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "review_status",
            sa.Enum(
                "draft", "reviewed", "approved",
                name="bridgereviewstatus", create_constraint=False,
            ),
            nullable=False,
        ),
        sa.Column("reviewed_by", sa.String(length=255), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_bridge_scenarios_company_id_companies"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bridge_scenarios")),
    )
    op.create_index(
        op.f("ix_bridge_scenarios_company_id"),
        "bridge_scenarios",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        "ix_bridge_scenarios_company_id_scenario",
        "bridge_scenarios",
        ["company_id", "scenario_name"],
        unique=False,
    )

    # --- bridge_scenario_evidence ---
    op.create_table(
        "bridge_scenario_evidence",
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column("bridge_scenario_id", sa.UUID(), nullable=False),
        sa.Column("extraction_id", sa.UUID(), nullable=False),
        sa.Column("assumption_field", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(
            ["bridge_scenario_id"],
            ["bridge_scenarios.id"],
            name=op.f("fk_bridge_scenario_evidence_bridge_scenario_id_bridge_scenarios"),
        ),
        sa.ForeignKeyConstraint(
            ["extraction_id"],
            ["extractions.id"],
            name=op.f("fk_bridge_scenario_evidence_extraction_id_extractions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bridge_scenario_evidence")),
    )
    op.create_index(
        op.f("ix_bridge_scenario_evidence_bridge_scenario_id"),
        "bridge_scenario_evidence",
        ["bridge_scenario_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_bridge_scenario_evidence_extraction_id"),
        "bridge_scenario_evidence",
        ["extraction_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_bridge_scenario_evidence_extraction_id"),
        table_name="bridge_scenario_evidence",
    )
    op.drop_index(
        op.f("ix_bridge_scenario_evidence_bridge_scenario_id"),
        table_name="bridge_scenario_evidence",
    )
    op.drop_table("bridge_scenario_evidence")

    op.drop_index(
        "ix_bridge_scenarios_company_id_scenario", table_name="bridge_scenarios"
    )
    op.drop_index(op.f("ix_bridge_scenarios_company_id"), table_name="bridge_scenarios")
    op.drop_table("bridge_scenarios")

    op.drop_index(
        "ix_contradictions_company_id_severity", table_name="contradictions"
    )
    op.drop_index(op.f("ix_contradictions_company_id"), table_name="contradictions")
    op.drop_table("contradictions")

    op.drop_index(
        op.f("ix_scorecard_evidence_extraction_id"), table_name="scorecard_evidence"
    )
    op.drop_index(
        op.f("ix_scorecard_evidence_scorecard_result_id"),
        table_name="scorecard_evidence",
    )
    op.drop_table("scorecard_evidence")

    op.drop_index(op.f("ix_scorecard_results_company_id"), table_name="scorecard_results")
    op.drop_index(op.f("ix_scorecard_results_run_id"), table_name="scorecard_results")
    op.drop_table("scorecard_results")

    op.drop_index(op.f("ix_scorecard_runs_company_id"), table_name="scorecard_runs")
    op.drop_table("scorecard_runs")

    sa.Enum(name="bridgereviewstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="contradictionreviewstatus").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="contradictionseverity").drop(op.get_bind(), checkfirst=True)
