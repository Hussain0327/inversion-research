from datetime import UTC, datetime

from sqlalchemy import select

from src.config import settings
from src.database import get_sync_session
from src.extraction.schemas import DOC_TYPE_SCHEMAS
from src.jobs.celery_app import celery_app
from src.models.chunk import DocumentChunk
from src.models.document import Document
from src.models.enums import JobStatus, JobType, ProcessingStatus
from src.models.extraction import Extraction
from src.models.job import Job
from src.utils.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="src.jobs.extraction_tasks.extract_document", bind=True, max_retries=3)
def extract_document(self, job_id: str, document_id: str) -> dict:
    """Extract structured data from all chunks of a document using LLM."""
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

            # Set document to EXTRACTING
            document = session.get(Document, document_id)
            if document is None:
                raise ValueError(f"Document {document_id} not found")

            document.processing_status = ProcessingStatus.EXTRACTING
            session.commit()

            # Determine schemas based on doc_type
            doc_type = document.doc_type
            schema_pairs = DOC_TYPE_SCHEMAS.get(doc_type, [])
            if not schema_pairs:
                logger.warning("No extraction schemas for doc_type", doc_type=doc_type)

            # Load chunks
            chunks = list(
                session.execute(
                    select(DocumentChunk)
                    .where(DocumentChunk.document_id == document_id)
                    .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index)
                )
                .scalars()
                .all()
            )

            # Create extractor
            from src.extraction.claude_extractor import ClaudeExtractor

            extractor = ClaudeExtractor()
            extraction_count = 0

            for chunk in chunks:
                for schema_class, extraction_kind in schema_pairs:
                    results = extractor.extract(
                        chunk_text=chunk.chunk_text,
                        schema=schema_class,
                        extraction_kind=extraction_kind.value,
                    )
                    for result in results:
                        extraction = Extraction(
                            chunk_id=chunk.id,
                            company_id=document.company_id,
                            field_name=result.field_name,
                            field_value={"value": result.field_value},
                            extraction_kind=extraction_kind,
                            extraction_method=f"{settings.EXTRACTION_MODEL}-schema-v1",
                            model_used=settings.EXTRACTION_MODEL,
                            confidence=result.confidence,
                        )
                        session.add(extraction)
                        extraction_count += 1

            session.flush()

            # Mark document as EXTRACTED
            document.processing_status = ProcessingStatus.EXTRACTED
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.now(UTC)
            session.commit()

            # Chain: dispatch scorecard + contradictions
            scorecard_job = Job(
                job_type=JobType.RECOMPUTE_SCORECARD,
                target_id=document.company_id,
                status=JobStatus.QUEUED,
                parent_job_id=job_id,
            )
            contradiction_job = Job(
                job_type=JobType.RUN_CONTRADICTIONS,
                target_id=document.company_id,
                status=JobStatus.QUEUED,
                parent_job_id=job_id,
            )
            session.add(scorecard_job)
            session.add(contradiction_job)
            session.commit()

            from src.jobs.engine_tasks import recompute_scorecard, run_contradictions

            recompute_scorecard.delay(str(scorecard_job.id), str(document.company_id))
            run_contradictions.delay(str(contradiction_job.id), str(document.company_id))

            logger.info(
                "Extraction job completed",
                document_id=document_id,
                extraction_count=extraction_count,
            )
            return {
                "status": "completed",
                "document_id": document_id,
                "extraction_count": extraction_count,
            }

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
                    document = session.get(Document, document_id)
                    if document:
                        document.processing_status = ProcessingStatus.FAILED
                        session.commit()

            logger.error("Extraction job failed", document_id=document_id, error=str(exc))
            raise self.retry(exc=exc, countdown=60)
