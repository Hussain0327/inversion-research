"""Authentication request/response schemas."""

from uuid import UUID

from pydantic import BaseModel, Field

from src.models.enums import UserRole


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.ANALYST


class UserResponse(BaseModel):
    id: UUID
    email: str
    role: UserRole

    model_config = {"from_attributes": True}
