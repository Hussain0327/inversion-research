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
    DocType,
    ExtractionKind,
    ProcessingStatus,
)
from src.models.extraction import Extraction


async def _setup_company_with_extractions(
    db_session: AsyncSession,
    extractions: list[dict],
) -> uuid.UUID:
    """Helper: create a company with a doc, chunk, and given extractions."""
    company = Company(
        name=f"Screener Test {uuid.uuid4().hex[:6]}",
        status=CompanyStatus.SCREENING,
    )
    db_session.add(company)
    await db_session.flush()

    doc = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="test.pdf",
        storage_uri=f"s3://b/{uuid.uuid4()}",
        checksum="abc",
        file_size_bytes=100,
        processing_status=ProcessingStatus.EXTRACTED,
    )
    db_session.add(doc)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Test data",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=9,
    )
    db_session.add(chunk)
    await db_session.flush()

    for ext_data in extractions:
        ext = Extraction(
            chunk_id=chunk.id,
            company_id=company.id,
            field_name=ext_data["field_name"],
            field_value={"value": ext_data["value"]},
            extraction_kind=ext_data.get("kind", ExtractionKind.FACT),
            extraction_method="test",
            model_used="test",
        )
        db_session.add(ext)
    await db_session.commit()

    return company.id


@pytest.mark.asyncio(loop_scope="session")
async def test_screener_with_fee_data(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_company_with_extractions(
        db_session,
        [{"field_name": "effective_fee_rate", "value": 0.03}],
    )

    from src.engine.screener import ThesisScreener

    screener = ThesisScreener()
    run = screener.compute_scorecard(sync_session, company_id)
    sync_session.commit()

    assert run.overall_score > 0
    assert run.weights_used["finance_cost_intensity"]["effective"] > 0


@pytest.mark.asyncio(loop_scope="session")
async def test_screener_no_data_returns_zero(
    db_session: AsyncSession, sync_session: Session
):
    company = Company(name="Empty Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    from src.engine.screener import ThesisScreener

    screener = ThesisScreener()
    run = screener.compute_scorecard(sync_session, company.id)
    sync_session.commit()

    assert run.overall_score == 0.0


@pytest.mark.asyncio(loop_scope="session")
async def test_screener_weight_redistribution(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_company_with_extractions(
        db_session,
        [
            {"field_name": "effective_fee_rate", "value": 0.04},
            {"field_name": "cross_border_percentage", "value": 0.30},
        ],
    )

    from src.engine.screener import ThesisScreener

    screener = ThesisScreener()
    run = screener.compute_scorecard(sync_session, company_id)
    sync_session.commit()

    effective_weights = [v["effective"] for v in run.weights_used.values()]
    total_effective = sum(effective_weights)
    assert abs(total_effective - 1.0) < 0.01


@pytest.mark.asyncio(loop_scope="session")
async def test_screener_evidence_linkage(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_company_with_extractions(
        db_session,
        [{"field_name": "effective_fee_rate", "value": 0.025}],
    )

    from src.engine.screener import ThesisScreener
    from src.models.scorecard import ScorecardResult
    from src.models.scorecard_evidence import ScorecardEvidence

    screener = ThesisScreener()
    run = screener.compute_scorecard(sync_session, company_id)
    sync_session.commit()

    db_session.expire_all()
    results = list(
        (
            await db_session.execute(
                select(ScorecardResult).where(ScorecardResult.run_id == run.id)
            )
        )
        .scalars()
        .all()
    )

    fci_result = next(
        (r for r in results if r.criterion == "finance_cost_intensity"), None
    )
    assert fci_result is not None
    assert fci_result.score is not None

    evidence = list(
        (
            await db_session.execute(
                select(ScorecardEvidence).where(
                    ScorecardEvidence.scorecard_result_id == fci_result.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(evidence) >= 1


@pytest.mark.asyncio(loop_scope="session")
async def test_screener_full_data(
    db_session: AsyncSession, sync_session: Session
):
    company_id = await _setup_company_with_extractions(
        db_session,
        [
            {"field_name": "effective_fee_rate", "value": 0.035},
            {"field_name": "cross_border_percentage", "value": 0.25},
            {"field_name": "processor_name", "value": "Stripe"},
            {"field_name": "settlement_days", "value": 5.0},
            {"field_name": "data_export_readiness", "value": "poor"},
            {"field_name": "integration_api_available", "value": True},
        ],
    )

    from src.engine.screener import ThesisScreener

    screener = ThesisScreener()
    run = screener.compute_scorecard(sync_session, company_id)
    sync_session.commit()

    assert 0 < run.overall_score <= 1.0
    for criterion, weights in run.weights_used.items():
        assert weights["effective"] > 0, f"{criterion} has no effective weight"
