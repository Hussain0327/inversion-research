from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import BridgeReviewStatus


class BridgeRunRequest(BaseModel):
    scenario_name: str = "base"
    assumptions: dict


class BridgeScenarioResponse(BaseModel):
    id: UUID
    company_id: UUID
    scenario_name: str
    assumptions: dict
    fee_compression: Decimal
    settlement_reduction: Decimal
    fx_spread_savings: Decimal
    manual_close_reduction: Decimal
    working_capital_release: Decimal
    total_ebitda_impact: Decimal
    review_status: BridgeReviewStatus
    reviewed_by: str | None
    review_notes: str | None
    reviewed_at: datetime | None
    computed_at: datetime

    model_config = {"from_attributes": True}


class BridgeReviewCreate(BaseModel):
    review_status: BridgeReviewStatus
    review_notes: str | None = None
