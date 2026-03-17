from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import ContradictionReviewStatus, ContradictionSeverity


class ContradictionResponse(BaseModel):
    id: UUID = Field(description="Unique contradiction identifier")
    company_id: UUID = Field(description="Owning company identifier")
    claim_extraction_id: UUID | None = Field(description="Claim extraction linked to the contradiction")
    evidence_extraction_id: UUID | None = Field(description="Evidence extraction linked to the contradiction")
    contradiction_type: str = Field(description="Contradiction category")
    severity: ContradictionSeverity = Field(description="Contradiction severity")
    description: str = Field(description="Human-readable contradiction summary")
    review_status: ContradictionReviewStatus = Field(description="Current review status")
    reviewed_by: UUID | None = Field(description="User that reviewed the contradiction")
    review_notes: str | None = Field(description="Review notes")
    reviewed_at: datetime | None = Field(description="Review timestamp")
    detected_at: datetime = Field(description="Detection timestamp")

    model_config = {"from_attributes": True}


class ContradictionReviewCreate(BaseModel):
    review_status: ContradictionReviewStatus = Field(description="Updated contradiction review status")
    review_notes: str | None = Field(default=None, description="Review notes")
