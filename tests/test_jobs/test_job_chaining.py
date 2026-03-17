"""Test that the job pipeline chains correctly:
parse → extract → scorecard + contradictions
"""
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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
from src.models.job import Job
from tests.conftest import _test_sync_session


@pytest.mark.asyncio(loop_scope="session")
async def test_parse_chains_to_extract(db_session: AsyncSession):
    """After parse completes, an extract_document job should be created."""
    import fitz

    company = Company(name="Chain Test Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="chain.pdf",
        storage_uri="s3://bucket/chain.pdf",
        checksum="chain",
        file_size_bytes=500,
        processing_status=ProcessingStatus.PENDING,
    )
    db_session.add(doc)
    await db_session.flush()

    parse_job = Job(
        job_type=JobType.PARSE_DOCUMENT,
        target_id=doc.id,
        status=JobStatus.QUEUED,
    )
    db_session.add(parse_job)
    await db_session.commit()

    parse_job_id = str(parse_job.id)
    doc_id = str(doc.id)
    doc_uuid = doc.id

    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((72, 72), "Revenue was $10M", fontsize=12)
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()

    mock_extract_task = MagicMock()
    mock_extract_task.delay = MagicMock()

    import src.jobs.parse_tasks

    with patch(
        "src.ingestion.document_processor._sync_download_from_s3",
        return_value=pdf_bytes,
    ):
        # Patch at the usage site (module-level import)
        orig_get_sync = src.jobs.parse_tasks.get_sync_session
        src.jobs.parse_tasks.get_sync_session = _test_sync_session
        try:
            # Mock the chained task import
            with patch(
                "src.jobs.extraction_tasks.extract_document",
                mock_extract_task,
            ):
                result = src.jobs.parse_tasks.parse_document.run(
                    parse_job_id, doc_id
                )
        finally:
            src.jobs.parse_tasks.get_sync_session = orig_get_sync

    assert result["status"] == "completed"

    db_session.expire_all()
    jobs = list(
        (
            await db_session.execute(
                select(Job).where(
                    Job.job_type == JobType.EXTRACT_DOCUMENT,
                    Job.target_id == doc_uuid,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(jobs) == 1
    assert str(jobs[0].parent_job_id) == parse_job_id
    assert jobs[0].status == JobStatus.QUEUED
    mock_extract_task.delay.assert_called_once()


@pytest.mark.asyncio(loop_scope="session")
async def test_extract_chains_to_scorecard_and_contradictions(
    db_session: AsyncSession,
):
    """After extraction completes, scorecard + contradiction jobs are created."""
    from src.extraction.base import ExtractionResult

    company = Company(name="Extract Chain Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="ex.pdf",
        storage_uri="s3://bucket/ex.pdf",
        checksum="ex",
        file_size_bytes=500,
        processing_status=ProcessingStatus.PARSED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Revenue was $10M.",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=17,
    )
    db_session.add(chunk)
    await db_session.flush()

    extract_job = Job(
        job_type=JobType.EXTRACT_DOCUMENT,
        target_id=doc.id,
        status=JobStatus.QUEUED,
    )
    db_session.add(extract_job)
    await db_session.commit()

    extract_job_id = str(extract_job.id)
    doc_id = str(doc.id)
    company_id = company.id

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
            result = src.jobs.extraction_tasks.extract_document.run(
                extract_job_id, doc_id
            )
    finally:
        src.jobs.extraction_tasks.get_sync_session = orig_get_sync
        src.jobs.engine_tasks.recompute_scorecard = orig_sc
        src.jobs.engine_tasks.run_contradictions = orig_ct

    assert result["status"] == "completed"

    db_session.expire_all()
    sc_jobs = list(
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
    ct_jobs = list(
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

    assert len(sc_jobs) >= 1
    assert len(ct_jobs) >= 1
    assert str(sc_jobs[0].parent_job_id) == extract_job_id
    assert str(ct_jobs[0].parent_job_id) == extract_job_id

    mock_sc.delay.assert_called_once()
    mock_ct.delay.assert_called_once()


@pytest.mark.asyncio(loop_scope="session")
async def test_bridge_retry_returns_400(client, db_session: AsyncSession):
    """Bridge jobs cannot be retried via the retry endpoint."""
    company = Company(name="Bridge Retry Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    job = Job(
        job_type=JobType.RUN_BRIDGE,
        target_id=company.id,
        status=JobStatus.FAILED,
        error_message="test failure",
    )
    db_session.add(job)
    await db_session.commit()

    resp = await client.post(f"/api/v1/jobs/{job.id}/retry")
    assert resp.status_code == 400
    assert "re-submit" in resp.json()["detail"].lower()
