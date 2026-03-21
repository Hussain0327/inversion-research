import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import ConsistencyStatus, ExtractionKind, ValidationStatus


class Extraction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "extractions"

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("document_chunks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    field_value: Mapped[dict] = mapped_column(sa.JSON, nullable=False)
    extraction_kind: Mapped[ExtractionKind] = mapped_column(
        sa.Enum(ExtractionKind, native_enum=True, name="extractionkind",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    extraction_method: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    validation_status: Mapped[ValidationStatus] = mapped_column(
        sa.Enum(ValidationStatus, native_enum=True, name="validationstatus",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=ValidationStatus.PENDING,
    )
    cross_source_consistency: Mapped[ConsistencyStatus] = mapped_column(
        sa.Enum(ConsistencyStatus, native_enum=True, name="consistencystatus",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=ConsistencyStatus.UNCHECKED,
    )
    confidence: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    review_required: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    model_used: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )

    # Relationships
    chunk = relationship("DocumentChunk", back_populates="extractions")
    company = relationship("Company", back_populates="extractions")

    __table_args__ = (
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="confidence_range",
        ),
        sa.UniqueConstraint(
            "chunk_id", "field_name", "extraction_kind",
            name="uq_extractions_chunk_field_kind",
        ),
        sa.Index("ix_extractions_company_id_extraction_kind", "company_id", "extraction_kind"),
        sa.Index("ix_extractions_company_id_field_name", "company_id", "field_name"),
        sa.Index("ix_extractions_validation_status", "validation_status"),
    )
