from unittest.mock import patch

import fitz
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.document import Document
from src.models.enums import ChunkType, CompanyStatus, DocType, ProcessingStatus


def _create_test_pdf(text: str = "Test content for extraction.") -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.mark.asyncio(loop_scope="session")
async def test_process_document_creates_chunks(
    db_session: AsyncSession, sync_session: Session
):
    """Integration test: process_document downloads, parses, and creates chunks."""
    company = Company(name="Test Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="test.pdf",
        storage_uri="s3://bucket/key/test.pdf",
        checksum="abc123",
        file_size_bytes=1000,
        processing_status=ProcessingStatus.PARSING,
    )
    db_session.add(doc)
    await db_session.flush()
    await db_session.commit()

    pdf_bytes = _create_test_pdf("Revenue was $10M in 2024.")
    doc_id = doc.id  # Save before expire

    with patch(
        "src.ingestion.document_processor._sync_download_from_s3",
        return_value=pdf_bytes,
    ):
        from src.ingestion.document_processor import process_document

        chunk_count = process_document(sync_session, doc_id)
        sync_session.commit()

    assert chunk_count >= 1

    db_session.expire_all()
    result = await db_session.execute(
        select(DocumentChunk).where(DocumentChunk.document_id == doc_id)
    )
    chunks = list(result.scalars().all())
    assert len(chunks) >= 1
    assert chunks[0].chunk_type == ChunkType.TEXT
    assert "Revenue" in chunks[0].chunk_text

    refreshed_doc = await db_session.get(Document, doc_id)
    assert refreshed_doc.page_count == 1
