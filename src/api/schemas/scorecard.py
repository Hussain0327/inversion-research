from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ScorecardResultResponse(BaseModel):
    id: UUID
    criterion: str
    score: float | None
    weight: float
    computed_at: datetime

    model_config = {"from_attributes": True}


class ScorecardResponse(BaseModel):
    id: UUID
    company_id: UUID
    overall_score: float
    weights_used: dict
    computed_at: datetime
    results: list[ScorecardResultResponse] = []

    model_config = {"from_attributes": True}


class RankingEntry(BaseModel):
    company_id: UUID
    company_name: str
    overall_score: float
    computed_at: datetime
