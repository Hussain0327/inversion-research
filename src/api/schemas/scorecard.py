from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ScorecardResultResponse(BaseModel):
    id: UUID = Field(description="Unique scorecard result identifier")
    criterion: str = Field(description="Criterion name")
    score: float | None = Field(description="Criterion score")
    weight: float = Field(description="Effective criterion weight")
    computed_at: datetime = Field(description="Computation timestamp")

    model_config = {"from_attributes": True}


class ScorecardResponse(BaseModel):
    id: UUID = Field(description="Unique scorecard run identifier")
    company_id: UUID = Field(description="Owning company identifier")
    overall_score: float = Field(description="Overall scorecard score")
    weights_used: dict = Field(description="Original and effective weights")
    computed_at: datetime = Field(description="Computation timestamp")
    results: list[ScorecardResultResponse] = Field(
        default_factory=list,
        description="Per-criterion score results",
    )

    model_config = {"from_attributes": True}


class RankingEntry(BaseModel):
    company_id: UUID = Field(description="Company identifier")
    company_name: str = Field(description="Company name")
    overall_score: float = Field(description="Latest overall score")
    computed_at: datetime = Field(description="Score computation timestamp")
