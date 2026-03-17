import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ScorecardEvidence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "scorecard_evidence"

    scorecard_result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("scorecard_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("extractions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Relationships
    scorecard_result = relationship("ScorecardResult", back_populates="evidence")
    extraction = relationship("Extraction")
