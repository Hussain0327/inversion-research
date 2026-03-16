from datetime import UTC, datetime

from src.database import get_sync_session
from src.jobs.celery_app import celery_app
from src.models.enums import JobStatus, ProcessingStatus
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="src.jobs.parse_tasks.parse_document", bind=True, max_retries=3)
def parse_document(self, job_id: str, document_id: str) -> dict:
    """Skeleton parse task. Updates job status but does no actual parsing.
    Real parsing logic (PyMuPDF + chunking) will be added in Week 2.
    """
    # Fix 3: Initialize job before try so except block can check it
    job = None
    with get_sync_session() as session:
        try:
            job = session.get(Job, job_id)
            if job is None:
                logger.error("Job not found", job_id=job_id)
                return {"status": "error", "message": "Job not found"}

            # Fix 13: Mark job as RUNNING (was staying PENDING)
            job.status = JobStatus.RUNNING
            job.started_at = datetime.now(UTC)
            job.attempts += 1
            session.commit()

            logger.info("Parsing document (skeleton)", document_id=document_id, job_id=job_id)

            # TODO: Week 2 — actual PDF parsing + chunking goes here

            # Mark job as completed
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            # Update document processing status
            from src.models.document import Document

            document = session.get(Document, document_id)
            if document:
                document.processing_status = ProcessingStatus.PARSED
                session.commit()

            logger.info(
                "Parse job completed (skeleton)", document_id=document_id, job_id=job_id
            )
            return {"status": "completed", "document_id": document_id}

        except Exception as exc:
            session.rollback()
            # Fix 3: Guard against NameError if job lookup failed
            if job is not None:
                # Fix 13: Use RETRYING if we'll retry, FAILED if max retries exceeded
                if self.request.retries < self.max_retries:
                    job.status = JobStatus.RETRYING
                else:
                    job.status = JobStatus.FAILED
                job.error_message = str(exc)
                session.commit()

                # Also mark the document as FAILED on final failure
                if job.status == JobStatus.FAILED:
                    from src.models.document import Document

                    document = session.get(Document, document_id)
                    if document:
                        document.processing_status = ProcessingStatus.FAILED
                        session.commit()

            logger.error("Parse job failed", document_id=document_id, error=str(exc))
            raise self.retry(exc=exc, countdown=60)
