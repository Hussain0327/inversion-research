import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ScorecardRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "scorecard_runs"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    overall_score: Mapped[float] = mapped_column(sa.Float, nullable=False)
    weights_used: Mapped[dict] = mapped_column(sa.JSON, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )

    # Relationships
    company = relationship("Company")
    results = relationship("ScorecardResult", back_populates="run", lazy="noload")


class ScorecardResult(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "scorecard_results"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("scorecard_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criterion: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    weight: Mapped[float] = mapped_column(sa.Float, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=sa.text("now()"),
    )

    # Relationships
    run = relationship("ScorecardRun", back_populates="results")
    evidence = relationship(
        "ScorecardEvidence",
        back_populates="scorecard_result",
        lazy="noload",
    )

    __table_args__ = (
        sa.UniqueConstraint(
            "run_id",
            "criterion",
            name="uq_scorecard_results_run_criterion",
        ),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 1)",
            name="score_range",
        ),
        sa.CheckConstraint("weight >= 0", name="weight_positive"),
    )
