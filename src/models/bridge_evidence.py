import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class BridgeScenarioEvidence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bridge_scenario_evidence"

    bridge_scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("bridge_scenarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    extraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("extractions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assumption_field: Mapped[str] = mapped_column(sa.String(255), nullable=False)

    # Relationships
    bridge_scenario = relationship("BridgeScenario", back_populates="evidence")
    extraction = relationship("Extraction")
