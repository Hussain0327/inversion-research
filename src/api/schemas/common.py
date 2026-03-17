from typing import TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorResponse(BaseModel):
    detail: str = Field(description="Human-readable error message")


class CursorParams(BaseModel):
    cursor: str | None = Field(default=None, description="Pagination cursor")
    limit: int = Field(default=50, description="Maximum number of items to return")


class PaginatedResponse[T](BaseModel):
    items: list[T] = Field(description="Items in the current page")
    next_cursor: str | None = Field(default=None, description="Cursor for the next page")
    total: int | None = Field(default=None, description="Total number of matching items")
