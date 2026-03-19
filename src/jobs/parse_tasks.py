"""Celery task for PDF document parsing."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from src.database import get_sync_session
from src.jobs.celery_app import celery_app
from src.models.enums import JobStatus, ProcessingStatus
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="src.jobs.parse_tasks.parse_document", bind=True, max_retries=3)
def parse_document(self, job_id: str, document_id: str) -> dict:
    """Parses a PDF document: downloads from S3, extracts text and tables, creates chunks.

    On success, chains to the extract_document task. On failure, retries
    with exponential backoff up to max_retries times.

    Args:
        job_id: UUID string of the tracking job.
        document_id: UUID string of the document to parse.

    Returns:
        Dict with status, document_id, and chunk_count.
    """
    job = None
    document_uuid = UUID(document_id)
    with get_sync_session() as session:
        try:
            job = session.get(Job, job_id)
            if job is None:
                logger.error("Job not found", job_id=job_id)
                return {"status": "error", "message": "Job not found"}

            job.status = JobStatus.RUNNING
            job.started_at = datetime.now(UTC)
            job.attempts += 1
            session.commit()

            # Set document to PARSING
            from src.models.document import Document

            document = session.get(Document, document_uuid)
            if document:
                document.processing_status = ProcessingStatus.PARSING
                session.commit()

            logger.info("Parsing document", document_id=document_id, job_id=job_id)

            # Run the actual PDF processing pipeline
            from src.ingestion.document_processor import process_document

            chunk_count = process_document(session, document_uuid)
            session.commit()

            # Mark job as completed
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            # Update document processing status
            document = session.get(Document, document_uuid)
            if document:
                document.processing_status = ProcessingStatus.PARSED
                session.commit()

            # Chain: dispatch extract_document job
            from src.jobs.extraction_tasks import extract_document
            from src.models.enums import JobType

            extract_job = (
                session.execute(
                    select(Job).where(
                        Job.job_type == JobType.EXTRACT_DOCUMENT,
                        Job.target_id == document_uuid,
                        Job.parent_job_id == job.id,
                    )
                )
                .scalars()
                .first()
            )
            if extract_job is None:
                extract_job = Job(
                    job_type=JobType.EXTRACT_DOCUMENT,
                    target_id=document_uuid,
                    status=JobStatus.QUEUED,
                    parent_job_id=job.id,
                )
                session.add(extract_job)
                session.commit()
                extract_document.delay(str(extract_job.id), str(document_uuid))

            logger.info(
                "Parse job completed",
                document_id=document_id,
                job_id=job_id,
                chunk_count=chunk_count,
            )
            return {"status": "completed", "document_id": document_id, "chunk_count": chunk_count}

        except Exception as exc:
            session.rollback()
            if job is not None:
                if self.request.retries < self.max_retries:
                    job.status = JobStatus.RETRYING
                else:
                    job.status = JobStatus.FAILED
                job.error_message = str(exc)
                session.commit()

                if job.status == JobStatus.FAILED:
                    from src.models.document import Document

                    document = session.get(Document, document_uuid)
                    if document:
                        document.processing_status = ProcessingStatus.FAILED
                        session.commit()

            logger.error("Parse job failed", document_id=document_id, error=str(exc))
            if self.request.retries < self.max_retries:
                raise self.retry(
                    exc=exc,
                    countdown=60 * (2 ** self.request.retries),
                )
            raise
