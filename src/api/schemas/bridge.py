from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import BridgeReviewStatus


class BridgeRunRequest(BaseModel):
    scenario_name: str = Field(
        default="base",
        pattern=r"^(base|downside|partial_adoption)$",
        description="Scenario variant to compute",
    )
    assumptions: dict = Field(description="Bridge model assumptions")


class BridgeScenarioResponse(BaseModel):
    id: UUID = Field(description="Unique bridge scenario identifier")
    company_id: UUID = Field(description="Owning company identifier")
    scenario_name: str = Field(description="Scenario variant name")
    assumptions: dict = Field(description="Stored scenario assumptions")
    fee_compression: Decimal = Field(description="Recurring EBITDA impact from fee compression")
    settlement_reduction: Decimal = Field(description="Recurring EBITDA impact from settlement changes")
    fx_spread_savings: Decimal = Field(description="Recurring EBITDA impact from FX spread savings")
    manual_close_reduction: Decimal = Field(description="Recurring EBITDA impact from manual close reduction")
    working_capital_release: Decimal = Field(description="One-time working capital release")
    recurring_ebitda_impact: Decimal = Field(description="Recurring EBITDA impact excluding working capital")
    total_ebitda_impact: Decimal = Field(description="Total impact including recurring and one-time items")
    review_status: BridgeReviewStatus = Field(description="Review state for the scenario")
    reviewed_by: UUID | None = Field(description="User that reviewed the scenario")
    review_notes: str | None = Field(description="Scenario review notes")
    reviewed_at: datetime | None = Field(description="Scenario review timestamp")
    computed_at: datetime = Field(description="Scenario computation timestamp")

    model_config = {"from_attributes": True}


class BridgeReviewCreate(BaseModel):
    review_status: BridgeReviewStatus = Field(description="Updated review status")
    review_notes: str | None = Field(default=None, description="Review notes")
