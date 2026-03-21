from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import BridgeReviewStatus


class BridgeAssumptions(BaseModel):
    current_fee_rate: float = Field(default=0, ge=0, le=1)
    target_fee_rate: float = Field(default=0, ge=0, le=1)
    monthly_volume: float = Field(default=0, ge=0)
    daily_settlement_float: float = Field(default=0, ge=0)
    settlement_days_saved: float = Field(default=0, ge=0)
    capital_rate: float = Field(default=0.05, ge=0, le=1)
    current_fx_spread: float = Field(default=0, ge=0, le=1)
    target_fx_spread: float = Field(default=0, ge=0, le=1)
    monthly_cross_border_volume: float = Field(default=0, ge=0)
    reconciliation_fte: float = Field(default=0, ge=0)
    fte_annual_cost: float = Field(default=75000, ge=0)
    automation_percentage: float = Field(default=0, ge=0, le=1)


class BridgeRunRequest(BaseModel):
    scenario_name: str = Field(
        default="base",
        pattern=r"^(base|downside|partial_adoption)$",
        description="Scenario variant to compute",
    )
    assumptions: BridgeAssumptions = Field(description="Bridge model assumptions")


class BridgeScenarioResponse(BaseModel):
    id: UUID = Field(description="Unique bridge scenario identifier")
    company_id: UUID = Field(description="Owning company identifier")
    scenario_name: str = Field(description="Scenario variant name")
    assumptions: dict = Field(description="Stored scenario assumptions")
    fee_compression: Decimal = Field(description="Fee compression savings")
    settlement_reduction: Decimal = Field(description="Settlement reduction savings")
    fx_spread_savings: Decimal = Field(description="FX spread savings")
    manual_close_reduction: Decimal = Field(description="Manual close reduction savings")
    working_capital_release: Decimal = Field(description="One-time working capital release")
    recurring_ebitda_impact: Decimal = Field(description="Recurring EBITDA impact")
    total_ebitda_impact: Decimal = Field(description="Total EBITDA impact")
    review_status: BridgeReviewStatus = Field(description="Review state for the scenario")
    reviewed_by: UUID | None = Field(description="User that reviewed the scenario")
    review_notes: str | None = Field(description="Scenario review notes")
    reviewed_at: datetime | None = Field(description="Scenario review timestamp")
    computed_at: datetime = Field(description="Scenario computation timestamp")

    model_config = {"from_attributes": True}


class BridgeReviewCreate(BaseModel):
    review_status: BridgeReviewStatus = Field(description="Updated review status")
    review_notes: str | None = Field(default=None, description="Review notes")
