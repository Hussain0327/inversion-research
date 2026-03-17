from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import DocType, ProcessingStatus


class DocumentUploadResponse(BaseModel):
    document_id: UUID = Field(description="Created document identifier")
    job_id: UUID = Field(description="Parse job identifier")
    filename: str = Field(description="Stored filename")
    storage_uri: str = Field(description="Object storage URI")


class DocumentResponse(BaseModel):
    id: UUID = Field(description="Unique document identifier")
    company_id: UUID = Field(description="Owning company identifier")
    doc_type: DocType = Field(description="Document type")
    filename: str = Field(description="Sanitized filename")
    storage_uri: str = Field(description="Object storage URI")
    checksum: str = Field(description="SHA-256 checksum")
    file_size_bytes: int = Field(description="Document size in bytes")
    mime_type: str = Field(description="MIME type")
    document_version: int = Field(description="Document version number")
    page_count: int | None = Field(description="Parsed page count")
    processing_status: ProcessingStatus = Field(description="Document processing status")
    uploaded_at: datetime = Field(description="Upload timestamp")

    model_config = {"from_attributes": True}
