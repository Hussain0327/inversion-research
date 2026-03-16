from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import JobStatus, JobType


class JobResponse(BaseModel):
    id: UUID
    job_type: JobType
    target_id: UUID
    status: JobStatus
    attempts: int
    error_message: str | None
    parent_job_id: UUID | None
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None

    model_config = {"from_attributes": True}
