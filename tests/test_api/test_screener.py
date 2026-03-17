import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.document import Document
from src.models.enums import (
    ChunkType,
    CompanyStatus,
    DocType,
    ExtractionKind,
    ProcessingStatus,
)
from src.models.extraction import Extraction


@pytest.mark.asyncio(loop_scope="session")
async def test_rankings_empty(client: AsyncClient):
    resp = await client.get("/api/v1/screener/rankings")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio(loop_scope="session")
async def test_rankings_with_scorecard(
    client: AsyncClient, db_session: AsyncSession, sync_session: Session
):
    company = Company(name="Ranked Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="r.pdf",
        storage_uri=f"s3://b/{uuid.uuid4()}",
        checksum="x",
        file_size_bytes=100,
        processing_status=ProcessingStatus.EXTRACTED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Fee data",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=8,
    )
    db_session.add(chunk)
    await db_session.flush()

    ext = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="effective_fee_rate",
        field_value={"value": 0.04},
        extraction_kind=ExtractionKind.FACT,
        extraction_method="test",
        model_used="test",
    )
    db_session.add(ext)
    await db_session.commit()

    from src.engine.screener import ThesisScreener

    screener = ThesisScreener()
    screener.compute_scorecard(sync_session, company.id)
    sync_session.commit()

    resp = await client.get("/api/v1/screener/rankings")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert data[0]["company_name"] == "Ranked Co"


@pytest.mark.asyncio(loop_scope="session")
async def test_scorecard_not_found(client: AsyncClient):
    resp = await client.get(f"/api/v1/companies/{uuid.uuid4()}/scorecard")
    assert resp.status_code == 404


@pytest.mark.asyncio(loop_scope="session")
async def test_scorecard_detail(
    client: AsyncClient, db_session: AsyncSession, sync_session: Session
):
    company = Company(name="Detail Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="d.pdf",
        storage_uri=f"s3://b/{uuid.uuid4()}",
        checksum="d",
        file_size_bytes=100,
        processing_status=ProcessingStatus.EXTRACTED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Data",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=4,
    )
    db_session.add(chunk)
    await db_session.flush()

    ext = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="effective_fee_rate",
        field_value={"value": 0.03},
        extraction_kind=ExtractionKind.FACT,
        extraction_method="test",
        model_used="test",
    )
    db_session.add(ext)
    await db_session.commit()

    from src.engine.screener import ThesisScreener

    ThesisScreener().compute_scorecard(sync_session, company.id)
    sync_session.commit()

    resp = await client.get(f"/api/v1/companies/{company.id}/scorecard")
    assert resp.status_code == 200
    data = resp.json()
    assert "overall_score" in data
    assert "results" in data
    assert len(data["results"]) > 0
