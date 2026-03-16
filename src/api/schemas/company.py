from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import CompanyStatus


class CompanyCreate(BaseModel):
    name: str
    sector: str | None = None
    revenue_estimate: Decimal | None = None
    ebitda_estimate: Decimal | None = None
    status: CompanyStatus = CompanyStatus.SCREENING
    notes: str | None = None


class CompanyUpdate(BaseModel):
    name: str | None = None
    sector: str | None = None
    revenue_estimate: Decimal | None = None
    ebitda_estimate: Decimal | None = None
    status: CompanyStatus | None = None
    notes: str | None = None


class CompanyResponse(BaseModel):
    id: UUID
    name: str
    sector: str | None
    revenue_estimate: Decimal | None
    ebitda_estimate: Decimal | None
    status: CompanyStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
