import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import DocType, ProcessingStatus


class Document(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "documents"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    doc_type: Mapped[DocType] = mapped_column(
        sa.Enum(DocType, native_enum=True, name="doctype",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(sa.String(500), nullable=False)
    storage_uri: Mapped[str] = mapped_column(sa.String(1000), nullable=False)
    checksum: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    mime_type: Mapped[str] = mapped_column(
        sa.String(100), nullable=False, default="application/pdf"
    )
    document_version: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    page_count: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        sa.Enum(ProcessingStatus, native_enum=True, name="processingstatus",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=ProcessingStatus.PENDING,
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )

    # Relationships
    company = relationship("Company", back_populates="documents")
    chunks = relationship("DocumentChunk", back_populates="document", lazy="noload")

    __table_args__ = (
        sa.Index("ix_documents_processing_status", "processing_status"),
        sa.Index("ix_documents_company_id_uploaded_at", "company_id", "uploaded_at"),
        sa.Index(
            "ix_documents_active",
            "company_id",
            "uploaded_at",
            postgresql_where=sa.text("deleted_at IS NULL"),
        ),
    )
