"""Extraction and chunk browsing endpoints."""

from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user, get_db
from src.api.pagination import load_cursor_or_400
from src.api.schemas.chunk import ChunkResponse
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.extraction import (
    ExtractionResponse,
    ExtractionReviewCreate,
    ExtractionReviewResponse,
)
from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.enums import ExtractionKind, ValidationStatus
from src.models.extraction import Extraction
from src.models.extraction_review import ExtractionReview
from src.models.user import User

router = APIRouter(prefix="/api/v1", tags=["extractions"])


@router.get(
    "/documents/{document_id}/chunks",
    response_model=PaginatedResponse[ChunkResponse],
)
async def list_chunks(
    document_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists document chunks with cursor-based pagination.

    Args:
        document_id: UUID of the parent document.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with chunk items, next cursor, and total count.
    """
    query = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index, DocumentChunk.id)
    )

    if cursor is not None:
        cursor_chunk = await load_cursor_or_400(db, DocumentChunk, cursor)
        query = query.where(
            sa.tuple_(
                DocumentChunk.page_number,
                DocumentChunk.chunk_index,
                DocumentChunk.id,
            )
            > sa.tuple_(
                cursor_chunk.page_number,
                cursor_chunk.chunk_index,
                cursor_chunk.id,
            )
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    chunks = list(result.scalars().all())

    next_cursor = None
    if len(chunks) > limit:
        chunks = chunks[:limit]
        next_cursor = str(chunks[-1].id)

    count_query = (
        select(func.count())
        .select_from(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
    )
    total = (await db.execute(count_query)).scalar()

    return {"items": chunks, "next_cursor": next_cursor, "total": total}


@router.get(
    "/companies/{company_id}/extractions",
    response_model=PaginatedResponse[ExtractionResponse],
)
async def list_extractions(
    company_id: UUID,
    kind: ExtractionKind | None = None,
    field_name: str | None = None,
    validation_status: ValidationStatus | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists extractions for a company with optional filters.

    Args:
        company_id: UUID of the company.
        kind: Optional extraction kind filter.
        field_name: Optional field name filter.
        validation_status: Optional validation status filter.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with extraction items, next cursor, and total count.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    query = (
        select(Extraction)
        .where(Extraction.company_id == company_id)
        .order_by(Extraction.extracted_at.desc(), Extraction.id.desc())
    )

    if kind is not None:
        query = query.where(Extraction.extraction_kind == kind)
    if field_name is not None:
        query = query.where(Extraction.field_name == field_name)
    if validation_status is not None:
        query = query.where(Extraction.validation_status == validation_status)

    if cursor is not None:
        cursor_ext = await load_cursor_or_400(db, Extraction, cursor)
        query = query.where(
            sa.tuple_(Extraction.extracted_at, Extraction.id)
            < sa.tuple_(cursor_ext.extracted_at, cursor_ext.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    extractions = list(result.scalars().all())

    next_cursor = None
    if len(extractions) > limit:
        extractions = extractions[:limit]
        next_cursor = str(extractions[-1].id)

    count_query = select(func.count()).select_from(Extraction).where(
        Extraction.company_id == company_id
    )
    if kind is not None:
        count_query = count_query.where(Extraction.extraction_kind == kind)
    if field_name is not None:
        count_query = count_query.where(Extraction.field_name == field_name)
    if validation_status is not None:
        count_query = count_query.where(Extraction.validation_status == validation_status)
    total = (await db.execute(count_query)).scalar()

    return {"items": extractions, "next_cursor": next_cursor, "total": total}


@router.get(
    "/chunks/{chunk_id}",
    response_model=ChunkResponse,
)
async def get_chunk(
    chunk_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> DocumentChunk:
    """Retrieves a single document chunk by ID.

    Args:
        chunk_id: UUID of the chunk.
        db: Async database session.

    Returns:
        The requested chunk.

    Raises:
        HTTPException: If chunk not found.
    """
    chunk = await db.get(DocumentChunk, chunk_id)
    if chunk is None:
        raise HTTPException(status_code=404, detail="Chunk not found")
    return chunk


@router.post(
    "/extractions/{extraction_id}/review",
    response_model=ExtractionReviewResponse,
    status_code=201,
)
async def review_extraction(
    extraction_id: UUID,
    body: ExtractionReviewCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ExtractionReview:
    """Submits a human review for an extraction.

    Updates the extraction's validation status and creates a review record.

    Args:
        extraction_id: UUID of the extraction to review.
        body: Review details including status and optional notes.
        db: Async database session.
        user: The authenticated reviewer.

    Returns:
        The created review record.

    Raises:
        HTTPException: If extraction not found.
    """
    extraction = await db.get(Extraction, extraction_id)
    if extraction is None:
        raise HTTPException(status_code=404, detail="Extraction not found")

    # Map review status to validation status
    validation_map = {
        "approved": ValidationStatus.VALIDATED,
        "overridden": ValidationStatus.VALIDATED,
        "rejected": ValidationStatus.REJECTED,
    }
    extraction.validation_status = validation_map.get(
        body.review_status.value, ValidationStatus.PENDING
    )

    review = ExtractionReview(
        extraction_id=extraction_id,
        review_status=body.review_status,
        approved_value=body.approved_value,
        reviewed_by=user.id,
        review_notes=body.review_notes,
    )
    db.add(review)
    await db.flush()
    await db.refresh(review)

    return review
