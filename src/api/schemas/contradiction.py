from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import ContradictionReviewStatus, ContradictionSeverity


class ContradictionResponse(BaseModel):
    id: UUID
    company_id: UUID
    claim_extraction_id: UUID
    evidence_extraction_id: UUID
    contradiction_type: str
    severity: ContradictionSeverity
    description: str
    review_status: ContradictionReviewStatus
    reviewed_by: str | None
    review_notes: str | None
    reviewed_at: datetime | None
    detected_at: datetime

    model_config = {"from_attributes": True}


class ContradictionReviewCreate(BaseModel):
    review_status: ContradictionReviewStatus
    review_notes: str | None = None
