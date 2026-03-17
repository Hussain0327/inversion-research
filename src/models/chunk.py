import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import ChunkType


class DocumentChunk(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "document_chunks"

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    chunk_index: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    chunk_text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    chunk_type: Mapped[ChunkType] = mapped_column(
        sa.Enum(ChunkType, native_enum=True, name="chunktype",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    char_start: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    table_json: Mapped[dict | None] = mapped_column(sa.JSON, nullable=True)
    document = relationship("Document", back_populates="chunks")
    extractions = relationship("Extraction", back_populates="chunk", lazy="noload")

    __table_args__ = (
        sa.UniqueConstraint(
            "document_id",
            "page_number",
            "chunk_index",
            name="uq_chunks_doc_page_idx",
        ),
    )
