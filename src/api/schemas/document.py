from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import DocType, ProcessingStatus


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    job_id: UUID
    filename: str
    storage_uri: str


class DocumentResponse(BaseModel):
    id: UUID
    company_id: UUID
    doc_type: DocType
    filename: str
    storage_uri: str
    checksum: str
    file_size_bytes: int
    mime_type: str
    document_version: int
    page_count: int | None
    processing_status: ProcessingStatus
    uploaded_at: datetime

    model_config = {"from_attributes": True}
