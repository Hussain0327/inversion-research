from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import JobStatus, JobType


class JobResponse(BaseModel):
    id: UUID = Field(description="Unique job identifier")
    job_type: JobType = Field(description="Job type")
    target_id: UUID = Field(description="Resource identifier targeted by the job")
    status: JobStatus = Field(description="Current job status")
    attempts: int = Field(description="Attempt count")
    error_message: str | None = Field(description="Last error message")
    parent_job_id: UUID | None = Field(description="Parent job identifier when chained")
    queued_at: datetime = Field(description="Queue timestamp")
    started_at: datetime | None = Field(description="Task start timestamp")
    completed_at: datetime | None = Field(description="Task completion timestamp")

    model_config = {"from_attributes": True}
