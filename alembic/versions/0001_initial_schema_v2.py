"""initial_schema_v2

Revision ID: 0001_initial_v2
Revises:
Create Date: 2026-03-16

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_v2"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- companies ---
    op.create_table(
        "companies",
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("sector", sa.String(length=255), nullable=True),
        sa.Column("revenue_estimate", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("ebitda_estimate", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "screening", "diligence", "passed", "rejected",
                name="companystatus",
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_companies")),
    )
    op.create_index("ix_companies_status", "companies", ["status"], unique=False)
    op.create_index(
        "ix_companies_created_at_id", "companies", ["created_at", "id"], unique=False
    )

    # --- users ---
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("admin", "analyst", "viewer", name="userrole"),
            nullable=False,
        ),
        sa.Column("hashed_password", sa.String(length=255), nullable=True),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )

    # --- documents ---
    op.create_table(
        "documents",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column(
            "doc_type",
            sa.Enum(
                "cim", "financial_statement", "bank_statement", "processor_report",
                "contract", "call_notes", "other",
                name="doctype",
            ),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=500), nullable=False),
        sa.Column("storage_uri", sa.String(length=1000), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("document_version", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column(
            "processing_status",
            sa.Enum(
                "pending", "parsing", "parsed", "extracting", "extracted", "failed",
                name="processingstatus",
            ),
            nullable=False,
        ),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_documents_company_id_companies"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
    )
    op.create_index(
        op.f("ix_documents_company_id"), "documents", ["company_id"], unique=False
    )
    op.create_index(
        "ix_documents_processing_status", "documents", ["processing_status"], unique=False
    )
    op.create_index(
        "ix_documents_company_id_uploaded_at",
        "documents",
        ["company_id", "uploaded_at"],
        unique=False,
    )

    # --- jobs ---
    op.create_table(
        "jobs",
        sa.Column(
            "job_type",
            sa.Enum(
                "parse_document", "extract_document", "recompute_scorecard",
                "run_contradictions", "run_bridge",
                name="jobtype",
            ),
            nullable=False,
        ),
        sa.Column("target_id", sa.UUID(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "queued", "running", "completed", "failed", "retrying",
                name="jobstatus",
            ),
            nullable=False,
        ),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("parent_job_id", sa.UUID(), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column(
            "queued_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_jobs_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["parent_job_id"], ["jobs.id"], name=op.f("fk_jobs_parent_job_id_jobs")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jobs")),
    )
    op.create_index("ix_jobs_type_target", "jobs", ["job_type", "target_id"], unique=False)
    op.create_index("ix_jobs_status", "jobs", ["status"], unique=False)

    # --- document_chunks ---
    op.create_table(
        "document_chunks",
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column(
            "chunk_type",
            sa.Enum("text", "table", "header", "ocr", "footnote", name="chunktype"),
            nullable=False,
        ),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("table_json", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name=op.f("fk_document_chunks_document_id_documents"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_chunks")),
    )
    op.create_index(
        op.f("ix_document_chunks_document_id"),
        "document_chunks",
        ["document_id"],
        unique=False,
    )

    # --- extractions ---
    op.create_table(
        "extractions",
        sa.Column("chunk_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("field_name", sa.String(length=255), nullable=False),
        sa.Column("field_value", sa.JSON(), nullable=False),
        sa.Column(
            "extraction_kind",
            sa.Enum("fact", "claim", "derived", "assumption", name="extractionkind"),
            nullable=False,
        ),
        sa.Column("extraction_method", sa.String(length=255), nullable=False),
        sa.Column(
            "validation_status",
            sa.Enum(
                "pending", "validated", "flagged", "rejected",
                name="validationstatus",
            ),
            nullable=False,
        ),
        sa.Column(
            "cross_source_consistency",
            sa.Enum(
                "unchecked", "consistent", "inconsistent",
                name="consistencystatus",
            ),
            nullable=False,
        ),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("review_required", sa.Boolean(), nullable=False),
        sa.Column("model_used", sa.String(length=255), nullable=False),
        sa.Column(
            "extracted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["document_chunks.id"],
            name=op.f("fk_extractions_chunk_id_document_chunks"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_extractions_company_id_companies"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extractions")),
    )
    op.create_index(
        op.f("ix_extractions_chunk_id"), "extractions", ["chunk_id"], unique=False
    )
    op.create_index(
        op.f("ix_extractions_company_id"), "extractions", ["company_id"], unique=False
    )
    op.create_index(
        "ix_extractions_company_id_extraction_kind",
        "extractions",
        ["company_id", "extraction_kind"],
        unique=False,
    )
    op.create_index(
        "ix_extractions_company_id_field_name",
        "extractions",
        ["company_id", "field_name"],
        unique=False,
    )
    op.create_index(
        "ix_extractions_validation_status",
        "extractions",
        ["validation_status"],
        unique=False,
    )

    # --- extraction_reviews ---
    op.create_table(
        "extraction_reviews",
        sa.Column("extraction_id", sa.UUID(), nullable=False),
        sa.Column(
            "review_status",
            sa.Enum("approved", "overridden", "rejected", name="reviewstatus"),
            nullable=False,
        ),
        sa.Column("approved_value", sa.JSON(), nullable=True),
        sa.Column("reviewed_by", sa.UUID(), nullable=False),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["extraction_id"],
            ["extractions.id"],
            name=op.f("fk_extraction_reviews_extraction_id_extractions"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_extraction_reviews_reviewed_by_users"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extraction_reviews")),
    )
    op.create_index(
        op.f("ix_extraction_reviews_extraction_id"),
        "extraction_reviews",
        ["extraction_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_extraction_reviews_extraction_id"), table_name="extraction_reviews"
    )
    op.drop_table("extraction_reviews")
    op.drop_index("ix_extractions_validation_status", table_name="extractions")
    op.drop_index("ix_extractions_company_id_field_name", table_name="extractions")
    op.drop_index("ix_extractions_company_id_extraction_kind", table_name="extractions")
    op.drop_index(op.f("ix_extractions_company_id"), table_name="extractions")
    op.drop_index(op.f("ix_extractions_chunk_id"), table_name="extractions")
    op.drop_table("extractions")
    op.drop_index(
        op.f("ix_document_chunks_document_id"), table_name="document_chunks"
    )
    op.drop_table("document_chunks")
    op.drop_index("ix_jobs_status", table_name="jobs")
    op.drop_index("ix_jobs_type_target", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("ix_documents_company_id_uploaded_at", table_name="documents")
    op.drop_index("ix_documents_processing_status", table_name="documents")
    op.drop_index(op.f("ix_documents_company_id"), table_name="documents")
    op.drop_table("documents")
    op.drop_table("users")
    op.drop_index("ix_companies_created_at_id", table_name="companies")
    op.drop_index("ix_companies_status", table_name="companies")
    op.drop_table("companies")
