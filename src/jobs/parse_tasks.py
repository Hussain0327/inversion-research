from datetime import UTC, datetime

from src.database import get_sync_session
from src.jobs.celery_app import celery_app
from src.models.enums import JobStatus, ProcessingStatus
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="src.jobs.parse_tasks.parse_document", bind=True, max_retries=3)
def parse_document(self, job_id: str, document_id: str) -> dict:
    """Parse a PDF document: download from S3, extract text/tables, create chunks."""
    job = None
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

            document = session.get(Document, document_id)
            if document:
                document.processing_status = ProcessingStatus.PARSING
                session.commit()

            logger.info("Parsing document", document_id=document_id, job_id=job_id)

            # Run the actual PDF processing pipeline
            from src.ingestion.document_processor import process_document

            chunk_count = process_document(session, document_id)
            session.commit()

            # Mark job as completed
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            # Update document processing status
            document = session.get(Document, document_id)
            if document:
                document.processing_status = ProcessingStatus.PARSED
                session.commit()

            # Chain: dispatch extract_document job
            from src.jobs.extraction_tasks import extract_document
            from src.models.enums import JobType

            extract_job = Job(
                job_type=JobType.EXTRACT_DOCUMENT,
                target_id=document_id,
                status=JobStatus.QUEUED,
                parent_job_id=job_id,
            )
            session.add(extract_job)
            session.commit()

            extract_document.delay(str(extract_job.id), document_id)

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

                    document = session.get(Document, document_id)
                    if document:
                        document.processing_status = ProcessingStatus.FAILED
                        session.commit()

            logger.error("Parse job failed", document_id=document_id, error=str(exc))
            raise self.retry(exc=exc, countdown=60)
