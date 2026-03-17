import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.contradiction import Contradiction
from src.models.document import Document
from src.models.enums import (
    ChunkType,
    CompanyStatus,
    DocType,
    ExtractionKind,
    ProcessingStatus,
)
from src.models.extraction import Extraction


async def _setup_company_with_contradiction(
    db_session: AsyncSession,
    sync_session: Session,
) -> tuple[uuid.UUID, uuid.UUID]:
    """Create company with contradicting extractions and detect them."""
    company = Company(
        name=f"Contra API {uuid.uuid4().hex[:6]}",
        status=CompanyStatus.SCREENING,
    )
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="c.pdf",
        storage_uri=f"s3://b/{uuid.uuid4()}",
        checksum="c",
        file_size_bytes=100,
        processing_status=ProcessingStatus.EXTRACTED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="data",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=4,
    )
    db_session.add(chunk)
    await db_session.flush()

    claim = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="stated_revenue",
        field_value={"value": 20_000_000},
        extraction_kind=ExtractionKind.CLAIM,
        extraction_method="test",
        model_used="test",
    )
    fact = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="annual_revenue",
        field_value={"value": 10_000_000},
        extraction_kind=ExtractionKind.FACT,
        extraction_method="test",
        model_used="test",
    )
    db_session.add(claim)
    db_session.add(fact)
    await db_session.commit()

    company_id = company.id  # Save before expire

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    db_session.expire_all()
    result = await db_session.execute(
        select(Contradiction).where(
            Contradiction.company_id == company_id
        )
    )
    contra = result.scalars().first()
    return company_id, contra.id


@pytest.mark.asyncio(loop_scope="session")
async def test_list_contradictions(
    client: AsyncClient, db_session: AsyncSession, sync_session: Session
):
    company_id, _ = await _setup_company_with_contradiction(
        db_session, sync_session
    )

    resp = await client.get(
        f"/api/v1/companies/{company_id}/contradictions"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert data["items"][0]["contradiction_type"] == "volume_mismatch"


@pytest.mark.asyncio(loop_scope="session")
async def test_list_contradictions_filter_severity(
    client: AsyncClient, db_session: AsyncSession, sync_session: Session
):
    company_id, _ = await _setup_company_with_contradiction(
        db_session, sync_session
    )

    resp = await client.get(
        f"/api/v1/companies/{company_id}/contradictions",
        params={"severity": "critical"},
    )
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


@pytest.mark.asyncio(loop_scope="session")
async def test_review_contradiction(
    client: AsyncClient, db_session: AsyncSession, sync_session: Session
):
    company_id, contra_id = await _setup_company_with_contradiction(
        db_session, sync_session
    )

    resp = await client.post(
        f"/api/v1/contradictions/{contra_id}/review",
        json={
            "review_status": "confirmed",
            "review_notes": "Material mismatch confirmed",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["review_status"] == "confirmed"
    assert data["review_notes"] == "Material mismatch confirmed"


@pytest.mark.asyncio(loop_scope="session")
async def test_review_contradiction_not_found(client: AsyncClient):
    resp = await client.post(
        f"/api/v1/contradictions/{uuid.uuid4()}/review",
        json={"review_status": "dismissed"},
    )
    assert resp.status_code == 404
