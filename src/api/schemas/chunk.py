from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from src.models.enums import ChunkType


class ChunkResponse(BaseModel):
    id: UUID
    document_id: UUID
    page_number: int
    chunk_index: int
    chunk_text: str
    chunk_type: ChunkType
    char_start: int
    char_end: int
    table_json: Any | None
    created_at: datetime

    model_config = {"from_attributes": True}
