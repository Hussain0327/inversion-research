from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import (
    ConsistencyStatus,
    ExtractionKind,
    ReviewStatus,
    ValidationStatus,
)


class ExtractionResponse(BaseModel):
    id: UUID = Field(description="Unique extraction identifier")
    chunk_id: UUID = Field(description="Source chunk identifier")
    company_id: UUID = Field(description="Owning company identifier")
    field_name: str = Field(description="Extracted field name")
    field_value: Any = Field(description="Extracted field payload")
    extraction_kind: ExtractionKind = Field(description="Extraction category")
    extraction_method: str = Field(description="Extraction method descriptor")
    validation_status: ValidationStatus = Field(description="Validation state")
    cross_source_consistency: ConsistencyStatus = Field(description="Cross-source consistency state")
    confidence: float | None = Field(description="Model-reported confidence score")
    review_required: bool = Field(description="Whether analyst review is required")
    model_used: str = Field(description="Model identifier used for extraction")
    extracted_at: datetime = Field(description="Extraction timestamp")

    model_config = {"from_attributes": True}


class ExtractionReviewCreate(BaseModel):
    review_status: ReviewStatus = Field(description="Review outcome")
    approved_value: Any | None = Field(default=None, description="Override value when applicable")
    review_notes: str | None = Field(default=None, description="Review notes")


class ExtractionReviewResponse(BaseModel):
    id: UUID = Field(description="Unique extraction review identifier")
    extraction_id: UUID = Field(description="Reviewed extraction identifier")
    review_status: ReviewStatus = Field(description="Review outcome")
    approved_value: Any | None = Field(description="Approved or overridden value")
    reviewed_by: UUID = Field(description="Reviewer identifier")
    review_notes: str | None = Field(description="Review notes")
    reviewed_at: datetime = Field(description="Review timestamp")

    model_config = {"from_attributes": True}
