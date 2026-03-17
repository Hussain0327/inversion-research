from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import CompanyStatus


class CompanyCreate(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=255,
        description="Company name",
    )
    sector: str | None = Field(default=None, max_length=255, description="Company sector")
    revenue_estimate: Decimal | None = Field(
        default=None,
        ge=0,
        description="Estimated annual revenue",
    )
    ebitda_estimate: Decimal | None = Field(
        default=None,
        description="Estimated EBITDA",
    )
    status: CompanyStatus = Field(
        default=CompanyStatus.SCREENING,
        description="Current company workflow status",
    )
    notes: str | None = Field(
        default=None,
        max_length=10000,
        description="Analyst notes",
    )


class CompanyUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Updated company name",
    )
    sector: str | None = Field(default=None, max_length=255, description="Updated sector")
    revenue_estimate: Decimal | None = Field(
        default=None,
        ge=0,
        description="Updated revenue estimate",
    )
    ebitda_estimate: Decimal | None = Field(
        default=None,
        description="Updated EBITDA estimate",
    )
    status: CompanyStatus | None = Field(
        default=None,
        description="Updated workflow status",
    )
    notes: str | None = Field(
        default=None,
        max_length=10000,
        description="Updated analyst notes",
    )


class CompanyResponse(BaseModel):
    id: UUID = Field(description="Unique company identifier")
    name: str = Field(description="Company name")
    sector: str | None = Field(description="Company sector")
    revenue_estimate: Decimal | None = Field(description="Estimated annual revenue")
    ebitda_estimate: Decimal | None = Field(description="Estimated EBITDA")
    status: CompanyStatus = Field(description="Current company workflow status")
    notes: str | None = Field(description="Analyst notes")
    created_at: datetime = Field(description="Record creation timestamp")
    updated_at: datetime = Field(description="Record update timestamp")

    model_config = {"from_attributes": True}
