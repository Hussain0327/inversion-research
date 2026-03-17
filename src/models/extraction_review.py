import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import ReviewStatus


class ExtractionReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "extraction_reviews"

    extraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("extractions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    review_status: Mapped[ReviewStatus] = mapped_column(
        sa.Enum(ReviewStatus, native_enum=True, name="reviewstatus",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    approved_value: Mapped[dict | None] = mapped_column(sa.JSON, nullable=True)
    reviewed_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False
    )
    review_notes: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )
