"""Document upload and listing endpoints."""

import hashlib
import re
import uuid as uuid_mod
from collections.abc import AsyncIterator
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user, get_db, get_storage
from src.api.pagination import load_cursor_or_400
from src.api.rate_limit import limiter
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.document import DocumentResponse, DocumentUploadResponse
from src.models.company import Company
from src.models.document import Document
from src.models.enums import DocType, JobStatus, JobType, ProcessingStatus
from src.models.job import Job
from src.models.user import User
from src.storage.base import BaseStorage
from src.utils.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["documents"])

UPLOAD_CHUNK_SIZE = 64 * 1024  # 64 KB
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB


async def _chunked_read(file: UploadFile) -> AsyncIterator[bytes]:
    """Yield file contents in chunks without buffering the entire file."""
    while True:
        chunk = await file.read(UPLOAD_CHUNK_SIZE)
        if not chunk:
            break
        yield chunk


def _sanitize_filename(name: str) -> str:
    """Sanitizes a filename by removing path components and unsafe characters.

    Args:
        name: Raw filename from the upload.

    Returns:
        A safe filename suitable for storage keys.
    """
    stripped = name.split("/")[-1].split("\\")[-1]
    sanitized = re.sub(r"[^\w.\-]", "_", stripped).lstrip(".")
    return sanitized or "unnamed.pdf"


@router.post(
    "/companies/{company_id}/documents",
    response_model=DocumentUploadResponse,
    status_code=201,
)
@limiter.limit("10/minute")
async def upload_document(
    request: Request,
    company_id: UUID,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    doc_type: DocType = Query(default=DocType.OTHER),
    db: AsyncSession = Depends(get_db),
    storage: BaseStorage = Depends(get_storage),
    user: User = Depends(get_current_user),
) -> dict:
    """Uploads a PDF document, computes checksum, and queues a parse job.

    Args:
        company_id: UUID of the owning company.
        file: The uploaded PDF file.
        background_tasks: FastAPI background task runner.
        doc_type: Classification of the document.
        db: Async database session.
        storage: Object storage backend.

    Returns:
        Dict with document_id, job_id, filename, and storage_uri.

    Raises:
        HTTPException: If company not found or file exceeds size limit.
    """
    # Verify company exists
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    # Compute checksum via chunked reads (Fix 5: no full-file buffering)
    hasher = hashlib.sha256()
    file_size = 0
    async for chunk in _chunked_read(file):
        hasher.update(chunk)
        file_size += len(chunk)
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File exceeds maximum upload size of 100 MB",
            )
    checksum = hasher.hexdigest()

    # Generate document ID upfront for deterministic storage key (Fix 6)
    document_id = uuid_mod.uuid4()
    filename = _sanitize_filename(file.filename or "unknown.pdf")
    storage_key = f"{company_id}/{document_id}/1/{filename}"
    storage_uri = f"s3://{storage._bucket}/{storage_key}"

    # Create document record with final storage_uri before flush (Fix 6)
    document = Document(
        id=document_id,
        company_id=company_id,
        doc_type=doc_type,
        filename=filename,
        storage_uri=storage_uri,
        checksum=checksum,
        file_size_bytes=file_size,
        mime_type=file.content_type or "application/pdf",
        processing_status=ProcessingStatus.PENDING,
    )
    db.add(document)
    await db.flush()

    # Upload to object storage with streaming (Fix 5)
    # Reset file position for re-read
    await file.seek(0)
    try:
        await storage.upload_stream(
            key=storage_key,
            stream=_chunked_read(file),
            content_type=file.content_type or "application/pdf",
            content_length=file_size,
        )
    except Exception:
        # Fix 2: Clean up orphaned S3 object on failure.
        # Note: inherent two-phase problem — if delete also fails, the object
        # is orphaned. A periodic GC job can reconcile S3 vs DB later.
        try:
            await storage.delete(storage_key)
        except Exception:
            logger.warning("Failed to clean up orphaned S3 object", key=storage_key)
        raise

    # Create parse job
    job = Job(
        job_type=JobType.PARSE_DOCUMENT,
        target_id=document.id,
        status=JobStatus.QUEUED,
    )
    db.add(job)
    await db.flush()

    # Fix 1: Dispatch Celery task after response (and DB commit) completes
    from src.jobs.parse_tasks import parse_document

    background_tasks.add_task(parse_document.delay, str(job.id), str(document.id))

    return {
        "document_id": document.id,
        "job_id": job.id,
        "filename": document.filename,
        "storage_uri": storage_uri,
    }


@router.get(
    "/companies/{company_id}/documents",
    response_model=PaginatedResponse[DocumentResponse],
)
async def list_documents(
    company_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists documents for a company with cursor-based pagination.

    Args:
        company_id: UUID of the company.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with document items, next cursor, and total count.
    """
    query = (
        select(Document)
        .where(Document.company_id == company_id, Document.deleted_at.is_(None))
        .order_by(Document.uploaded_at.desc(), Document.id.desc())
    )

    if cursor is not None:
        cursor_doc = await load_cursor_or_400(db, Document, cursor)
        query = query.where(
            sa.tuple_(Document.uploaded_at, Document.id)
            < sa.tuple_(cursor_doc.uploaded_at, cursor_doc.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    documents = list(result.scalars().all())

    next_cursor = None
    if len(documents) > limit:
        documents = documents[:limit]
        next_cursor = str(documents[-1].id)

    # Fix 17: Add total count
    count_query = (
        select(func.count())
        .select_from(Document)
        .where(Document.company_id == company_id, Document.deleted_at.is_(None))
    )
    total = (await db.execute(count_query)).scalar()

    return {"items": documents, "next_cursor": next_cursor, "total": total}
