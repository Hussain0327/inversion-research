import uuid
from datetime import UTC, datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import BridgeReviewStatus


class BridgeScenario(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "bridge_scenarios"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scenario_name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    assumptions: Mapped[dict] = mapped_column(sa.JSON, nullable=False)
    fee_compression: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    settlement_reduction: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    fx_spread_savings: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    manual_close_reduction: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    working_capital_release: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    recurring_ebitda_impact: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    total_ebitda_impact: Mapped[Decimal] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=False, default=Decimal("0")
    )
    review_status: Mapped[BridgeReviewStatus] = mapped_column(
        sa.Enum(
            BridgeReviewStatus,
            native_enum=True,
            name="bridgereviewstatus",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=BridgeReviewStatus.DRAFT,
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
    computed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )

    # Relationships
    company = relationship("Company")
    evidence = relationship(
        "BridgeScenarioEvidence", back_populates="bridge_scenario", lazy="noload"
    )

    __table_args__ = (
        sa.Index("ix_bridge_scenarios_company_id_scenario", "company_id", "scenario_name"),
    )
