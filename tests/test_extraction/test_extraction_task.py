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
async def test_extract_document_task(db_session: AsyncSession):
    """Integration test: extract_document creates extractions from chunks."""
    company = Company(
        name="Extraction Test Co", status=CompanyStatus.SCREENING
    )
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="test.pdf",
        storage_uri="s3://bucket/key",
        checksum="abc",
        file_size_bytes=500,
        processing_status=ProcessingStatus.PARSED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Revenue was $10M and EBITDA margin was 15%.",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=45,
    )
    db_session.add(chunk)
    await db_session.flush()

    job = Job(
        job_type=JobType.EXTRACT_DOCUMENT,
        target_id=doc.id,
        status=JobStatus.QUEUED,
    )
    db_session.add(job)
    await db_session.commit()

    job_id = str(job.id)
    doc_id = str(doc.id)
    company_id = company.id

    mock_results = [
        ExtractionResult(
            field_name="annual_revenue",
            field_value=10_000_000,
            extraction_kind="fact",
        ),
        ExtractionResult(
            field_name="ebitda_margin",
            field_value=0.15,
            extraction_kind="fact",
        ),
    ]

    mock_extractor = MagicMock()
    mock_extractor.extract.return_value = mock_results

    mock_sc = MagicMock()
    mock_sc.delay = MagicMock()
    mock_ct = MagicMock()
    mock_ct.delay = MagicMock()

    import src.jobs.extraction_tasks

    orig_get_sync = src.jobs.extraction_tasks.get_sync_session
    src.jobs.extraction_tasks.get_sync_session = _test_sync_session
    try:
        with patch(
            "src.extraction.claude_extractor.ClaudeExtractor",
            return_value=mock_extractor,
        ):
            with (
                patch.object(
                    src.jobs.extraction_tasks,
                    "recompute_scorecard",
                    mock_sc,
                    create=True,
                ),
                patch.object(
                    src.jobs.extraction_tasks,
                    "run_contradictions",
                    mock_ct,
                    create=True,
                ),
            ):
                result = src.jobs.extraction_tasks.extract_document.run(
                    job_id, doc_id
                )
    finally:
        src.jobs.extraction_tasks.get_sync_session = orig_get_sync

    assert result["status"] == "completed"
    assert result["extraction_count"] > 0

    db_session.expire_all()
    ext_result = await db_session.execute(
        select(Extraction).where(Extraction.company_id == company_id)
    )
    extractions = list(ext_result.scalars().all())
    assert len(extractions) >= 2
