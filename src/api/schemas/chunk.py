from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import ChunkType


class ChunkResponse(BaseModel):
    id: UUID = Field(description="Unique chunk identifier")
    document_id: UUID = Field(description="Parent document identifier")
    page_number: int = Field(description="Source page number")
    chunk_index: int = Field(description="Chunk order within the page")
    chunk_text: str = Field(description="Chunk text content")
    chunk_type: ChunkType = Field(description="Chunk classification")
    char_start: int = Field(description="Start character offset")
    char_end: int = Field(description="End character offset")
    table_json: Any | None = Field(description="Structured table payload when applicable")
    created_at: datetime = Field(description="Chunk creation timestamp")

    model_config = {"from_attributes": True}
