from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import ChatRole


class ChatSessionCreate(BaseModel):
    title: str = Field(
        default="New Chat",
        min_length=1,
        max_length=500,
        description="Session title",
    )


class ChatSessionResponse(BaseModel):
    id: UUID = Field(description="Unique session identifier")
    company_id: UUID = Field(description="Owning company identifier")
    title: str = Field(description="Session title")
    created_at: datetime = Field(description="Session creation timestamp")
    updated_at: datetime = Field(description="Session update timestamp")

    model_config = {"from_attributes": True}


class ChatMessageCreate(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=50000,
        description="Message content",
    )


class ChatMessageResponse(BaseModel):
    id: UUID = Field(description="Unique message identifier")
    session_id: UUID = Field(description="Owning session identifier")
    role: ChatRole = Field(description="Message role")
    content: str = Field(description="Message content")
    created_at: datetime = Field(description="Message creation timestamp")

    model_config = {"from_attributes": True}
