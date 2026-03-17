from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import (
    ConsistencyStatus,
    ExtractionKind,
    ReviewStatus,
    ValidationStatus,
)


class ExtractionResponse(BaseModel):
    id: UUID
    chunk_id: UUID
    company_id: UUID
    field_name: str
    field_value: Any
    extraction_kind: ExtractionKind
    extraction_method: str
    validation_status: ValidationStatus
    cross_source_consistency: ConsistencyStatus
    confidence: float | None
    review_required: bool
    model_used: str
    extracted_at: datetime

    model_config = {"from_attributes": True}


class ExtractionReviewCreate(BaseModel):
    review_status: ReviewStatus
    approved_value: Any | None = None
    review_notes: str | None = None


class ExtractionReviewResponse(BaseModel):
    id: UUID
    extraction_id: UUID
    review_status: ReviewStatus
    approved_value: Any | None
    reviewed_by: UUID
    review_notes: str | None
    reviewed_at: datetime

    model_config = {"from_attributes": True}
