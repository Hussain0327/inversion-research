import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.document import Document
from src.models.enums import (
    ChunkType,
    CompanyStatus,
    ConsistencyStatus,
    ContradictionSeverity,
    DocType,
    ExtractionKind,
    ProcessingStatus,
)
from src.models.extraction import Extraction


async def _setup_with_extractions(
    db_session: AsyncSession,
    extractions: list[dict],
) -> uuid.UUID:
    company = Company(
        name=f"Contra Test {uuid.uuid4().hex[:6]}",
        status=CompanyStatus.SCREENING,
    )
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="t.pdf",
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
        chunk_text="data",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=4,
    )
    db_session.add(chunk)
    await db_session.flush()

    for ext_data in extractions:
        ext = Extraction(
            chunk_id=chunk.id,
            company_id=company.id,
            field_name=ext_data["field_name"],
            field_value={"value": ext_data["value"]},
            extraction_kind=ext_data["kind"],
            extraction_method="test",
            model_used="test",
        )
        db_session.add(ext)
    await db_session.commit()

    return company.id


@pytest.mark.asyncio(loop_scope="session")
async def test_detect_critical_revenue_mismatch(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_with_extractions(
        db_session,
        [
            {
                "field_name": "stated_revenue",
                "value": 15_000_000,
                "kind": ExtractionKind.CLAIM,
            },
            {
                "field_name": "annual_revenue",
                "value": 10_000_000,
                "kind": ExtractionKind.FACT,
            },
        ],
    )

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    contradictions = detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    assert len(contradictions) >= 1
    c = contradictions[0]
    assert c.severity == ContradictionSeverity.CRITICAL
    assert c.contradiction_type == "volume_mismatch"


@pytest.mark.asyncio(loop_scope="session")
async def test_detect_high_fee_discrepancy(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_with_extractions(
        db_session,
        [
            {
                "field_name": "stated_fee_rate",
                "value": 0.020,
                "kind": ExtractionKind.CLAIM,
            },
            {
                "field_name": "effective_fee_rate",
                "value": 0.024,
                "kind": ExtractionKind.FACT,
            },
        ],
    )

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    contradictions = detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    assert len(contradictions) >= 1
    c = contradictions[0]
    assert c.contradiction_type == "fee_discrepancy"
    assert c.severity in (
        ContradictionSeverity.HIGH,
        ContradictionSeverity.MEDIUM,
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_no_contradiction_when_values_match(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_with_extractions(
        db_session,
        [
            {
                "field_name": "stated_revenue",
                "value": 10_000_000,
                "kind": ExtractionKind.CLAIM,
            },
            {
                "field_name": "annual_revenue",
                "value": 10_200_000,
                "kind": ExtractionKind.FACT,
            },
        ],
    )

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    contradictions = detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    assert len(contradictions) == 0


@pytest.mark.asyncio(loop_scope="session")
async def test_consistency_status_updated(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_with_extractions(
        db_session,
        [
            {
                "field_name": "stated_customer_count",
                "value": 5000,
                "kind": ExtractionKind.CLAIM,
            },
            {
                "field_name": "customer_count",
                "value": 3000,
                "kind": ExtractionKind.FACT,
            },
        ],
    )

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    contradictions = detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    assert len(contradictions) >= 1

    db_session.expire_all()
    exts = list(
        (
            await db_session.execute(
                select(Extraction).where(
                    Extraction.company_id == company_id
                )
            )
        )
        .scalars()
        .all()
    )
    for ext in exts:
        assert ext.cross_source_consistency == ConsistencyStatus.INCONSISTENT


@pytest.mark.asyncio(loop_scope="session")
async def test_near_zero_values_not_flagged(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_with_extractions(
        db_session,
        [
            {
                "field_name": "stated_fee_rate",
                "value": 0.000001,
                "kind": ExtractionKind.CLAIM,
            },
            {
                "field_name": "effective_fee_rate",
                "value": 0.0,
                "kind": ExtractionKind.FACT,
            },
        ],
    )

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    contradictions = detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    assert contradictions == []


@pytest.mark.asyncio(loop_scope="session")
async def test_small_absolute_difference_not_flagged(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_with_extractions(
        db_session,
        [
            {
                "field_name": "stated_revenue",
                "value": 50,
                "kind": ExtractionKind.CLAIM,
            },
            {
                "field_name": "annual_revenue",
                "value": 10,
                "kind": ExtractionKind.FACT,
            },
        ],
    )

    from src.engine.contradiction import ContradictionDetector

    detector = ContradictionDetector()
    contradictions = detector.detect_contradictions(sync_session, company_id)
    sync_session.commit()

    assert contradictions == []
