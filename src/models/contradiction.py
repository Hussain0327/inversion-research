import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import ContradictionReviewStatus, ContradictionSeverity


class Contradiction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "contradictions"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    claim_extraction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("extractions.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_extraction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("extractions.id", ondelete="SET NULL"),
        nullable=True,
    )
    contradiction_type: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    severity: Mapped[ContradictionSeverity] = mapped_column(
        sa.Enum(
            ContradictionSeverity,
            native_enum=True,
            name="contradictionseverity",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(sa.Text, nullable=False)
    review_status: Mapped[ContradictionReviewStatus] = mapped_column(
        sa.Enum(
            ContradictionReviewStatus,
            native_enum=True,
            name="contradictionreviewstatus",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=ContradictionReviewStatus.PENDING,
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_notes: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    detected_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )

    # Relationships
    company = relationship("Company")
    claim_extraction = relationship("Extraction", foreign_keys=[claim_extraction_id])
    evidence_extraction = relationship("Extraction", foreign_keys=[evidence_extraction_id])

    __table_args__ = (
        sa.Index("ix_contradictions_company_id_severity", "company_id", "severity"),
        sa.Index(
            "ix_contradictions_pending",
            "company_id",
            "review_status",
            postgresql_where=sa.text("review_status = 'pending'"),
        ),
    )
