import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.document import Document
from src.models.enums import (
    ChunkType,
    CompanyStatus,
    DocType,
    ExtractionKind,
    ProcessingStatus,
    ValidationStatus,
)
from src.models.extraction import Extraction
from tests.conftest import TEST_USER_ID


@pytest.mark.asyncio(loop_scope="session")
async def test_list_chunks(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Chunk Test Co", status=CompanyStatus.SCREENING)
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
        chunk_text="Test chunk text.",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=16,
    )
    db_session.add(chunk)
    await db_session.commit()

    resp = await client.get(f"/api/v1/documents/{doc.id}/chunks")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["chunk_text"] == "Test chunk text."


@pytest.mark.asyncio(loop_scope="session")
async def test_list_extractions(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Extract List Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="t.pdf",
        storage_uri="s3://b/k",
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
        chunk_text="Revenue $10M",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=12,
    )
    db_session.add(chunk)
    await db_session.flush()

    ext = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="annual_revenue",
        field_value={"value": 10_000_000},
        extraction_kind=ExtractionKind.FACT,
        extraction_method="test-v1",
        model_used="test-model",
    )
    db_session.add(ext)
    await db_session.commit()

    resp = await client.get(f"/api/v1/companies/{company.id}/extractions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["field_name"] == "annual_revenue"


@pytest.mark.asyncio(loop_scope="session")
async def test_list_extractions_with_filter(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Filter Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="t.pdf",
        storage_uri="s3://b/k2",
        checksum="y",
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

    for field, kind in [("revenue", ExtractionKind.FACT), ("stated_revenue", ExtractionKind.CLAIM)]:
        ext = Extraction(
            chunk_id=chunk.id,
            company_id=company.id,
            field_name=field,
            field_value={"value": 1},
            extraction_kind=kind,
            extraction_method="test",
            model_used="test",
        )
        db_session.add(ext)
    await db_session.commit()

    resp = await client.get(
        f"/api/v1/companies/{company.id}/extractions",
        params={"kind": "fact"},
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["field_name"] == "revenue"


@pytest.mark.asyncio(loop_scope="session")
async def test_review_extraction(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Review Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="r.pdf",
        storage_uri="s3://b/r",
        checksum="r",
        file_size_bytes=100,
        processing_status=ProcessingStatus.EXTRACTED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="EBITDA $1.5M",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=12,
    )
    db_session.add(chunk)
    await db_session.flush()

    ext = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="ebitda",
        field_value={"value": 1_500_000},
        extraction_kind=ExtractionKind.FACT,
        extraction_method="test",
        model_used="test",
    )
    db_session.add(ext)
    await db_session.commit()

    resp = await client.post(
        f"/api/v1/extractions/{ext.id}/review",
        json={
            "review_status": "approved",
            "review_notes": "Looks correct",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["review_status"] == "approved"
    assert data["reviewed_by"] == str(TEST_USER_ID)

    # Verify validation_status was updated
    await db_session.refresh(ext)
    assert ext.validation_status == ValidationStatus.VALIDATED


@pytest.mark.asyncio(loop_scope="session")
async def test_review_extraction_not_found(client: AsyncClient):
    import uuid

    resp = await client.post(
        f"/api/v1/extractions/{uuid.uuid4()}/review",
        json={"review_status": "approved"},
    )
    assert resp.status_code == 404
