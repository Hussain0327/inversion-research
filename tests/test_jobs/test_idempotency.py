from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.extraction.base import ExtractionResult
from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.document import Document
from src.models.enums import (
    ChunkType,
    CompanyStatus,
    DocType,
    JobStatus,
    JobType,
    ProcessingStatus,
)
from src.models.extraction import Extraction
from src.models.job import Job
from tests.conftest import _test_sync_session


@pytest.mark.asyncio(loop_scope="session")
async def test_parse_document_is_idempotent_for_extract_job_creation(
    db_session: AsyncSession,
):
    company = Company(name="Parse Idempotency Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    document = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="parse.pdf",
        storage_uri="s3://bucket/parse.pdf",
        checksum="parse",
        file_size_bytes=100,
        processing_status=ProcessingStatus.PENDING,
    )
    db_session.add(document)
    await db_session.flush()

    parse_job = Job(
        job_type=JobType.PARSE_DOCUMENT,
        target_id=document.id,
        status=JobStatus.QUEUED,
    )
    db_session.add(parse_job)
    await db_session.commit()

    mock_extract_task = MagicMock()
    mock_extract_task.delay = MagicMock()

    import src.jobs.parse_tasks

    orig_get_sync = src.jobs.parse_tasks.get_sync_session
    src.jobs.parse_tasks.get_sync_session = _test_sync_session
    try:
        with (
            patch(
                "src.ingestion.document_processor.process_document",
                return_value=1,
            ),
            patch("src.jobs.extraction_tasks.extract_document", mock_extract_task),
        ):
            src.jobs.parse_tasks.parse_document.run(str(parse_job.id), str(document.id))
            src.jobs.parse_tasks.parse_document.run(str(parse_job.id), str(document.id))
    finally:
        src.jobs.parse_tasks.get_sync_session = orig_get_sync

    doc_id = document.id
    db_session.expire_all()
    jobs = list(
        (
            await db_session.execute(
                select(Job).where(
                    Job.job_type == JobType.EXTRACT_DOCUMENT,
                    Job.target_id == doc_id,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(jobs) == 1
    mock_extract_task.delay.assert_called_once()


@pytest.mark.asyncio(loop_scope="session")
async def test_extract_document_is_idempotent_for_extractions(
    db_session: AsyncSession,
):
    company = Company(name="Extract Idempotency Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    document = Document(
        company_id=company.id,
        doc_type=DocType.FINANCIAL_STATEMENT,
        filename="extract.pdf",
        storage_uri="s3://bucket/extract.pdf",
        checksum="extract",
        file_size_bytes=100,
        processing_status=ProcessingStatus.PARSED,
    )
    db_session.add(document)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=document.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Revenue was $10M",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=16,
    )
    db_session.add(chunk)
    await db_session.flush()

    extract_job = Job(
        job_type=JobType.EXTRACT_DOCUMENT,
        target_id=document.id,
        status=JobStatus.QUEUED,
    )
    db_session.add(extract_job)
    await db_session.commit()

    mock_results = [
        ExtractionResult(
            field_name="annual_revenue",
            field_value=10_000_000,
            extraction_kind="fact",
        ),
    ]
    mock_extractor = MagicMock()
    mock_extractor.extract.return_value = mock_results
    mock_sc = MagicMock()
    mock_sc.delay = MagicMock()
    mock_ct = MagicMock()
    mock_ct.delay = MagicMock()

    import src.jobs.engine_tasks
    import src.jobs.extraction_tasks

    orig_get_sync = src.jobs.extraction_tasks.get_sync_session
    src.jobs.extraction_tasks.get_sync_session = _test_sync_session
    orig_sc = src.jobs.engine_tasks.recompute_scorecard
    orig_ct = src.jobs.engine_tasks.run_contradictions
    src.jobs.engine_tasks.recompute_scorecard = mock_sc
    src.jobs.engine_tasks.run_contradictions = mock_ct
    try:
        with patch(
            "src.extraction.claude_extractor.ClaudeExtractor",
            return_value=mock_extractor,
        ):
            src.jobs.extraction_tasks.extract_document.run(
                str(extract_job.id),
                str(document.id),
            )
            src.jobs.extraction_tasks.extract_document.run(
                str(extract_job.id),
                str(document.id),
            )
    finally:
        src.jobs.extraction_tasks.get_sync_session = orig_get_sync
        src.jobs.engine_tasks.recompute_scorecard = orig_sc
        src.jobs.engine_tasks.run_contradictions = orig_ct

    company_id = company.id
    db_session.expire_all()
    extractions = list(
        (
            await db_session.execute(
                select(Extraction).where(Extraction.company_id == company_id)
            )
        )
        .scalars()
        .all()
    )
    scorecard_jobs = list(
        (
            await db_session.execute(
                select(Job).where(
                    Job.job_type == JobType.RECOMPUTE_SCORECARD,
                    Job.target_id == company_id,
                )
            )
        )
        .scalars()
        .all()
    )
    contradiction_jobs = list(
        (
            await db_session.execute(
                select(Job).where(
                    Job.job_type == JobType.RUN_CONTRADICTIONS,
                    Job.target_id == company_id,
                )
            )
        )
        .scalars()
        .all()
    )

    assert len(extractions) == 1
    assert len(scorecard_jobs) == 1
    assert len(contradiction_jobs) == 1
    mock_sc.delay.assert_called_once()
    mock_ct.delay.assert_called_once()
