import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import CompanyStatus


class Company(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    sector: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    revenue_estimate: Mapped[sa.Numeric | None] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=True
    )
    ebitda_estimate: Mapped[sa.Numeric | None] = mapped_column(
        sa.Numeric(precision=18, scale=2), nullable=True
    )
    status: Mapped[CompanyStatus] = mapped_column(
        sa.Enum(CompanyStatus, native_enum=True, name="companystatus",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=CompanyStatus.SCREENING,
    )
    notes: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

    # Relationships
    documents = relationship("Document", back_populates="company", lazy="select")
    extractions = relationship("Extraction", back_populates="company", lazy="select")

    __table_args__ = (
        sa.Index("ix_companies_status", "status"),
        sa.Index("ix_companies_created_at_id", "created_at", "id"),
    )
