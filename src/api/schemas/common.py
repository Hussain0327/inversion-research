from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ErrorResponse(BaseModel):
    detail: str


class CursorParams(BaseModel):
    cursor: str | None = None
    limit: int = 50


class PaginatedResponse[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None
    total: int | None = None
