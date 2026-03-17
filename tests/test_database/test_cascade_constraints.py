from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.bridge import BridgeScenario
from src.models.bridge_evidence import BridgeScenarioEvidence
from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.contradiction import Contradiction
from src.models.document import Document
from src.models.enums import (
    BridgeReviewStatus,
    ChunkType,
    CompanyStatus,
    ContradictionReviewStatus,
    ContradictionSeverity,
    DocType,
    ExtractionKind,
    ProcessingStatus,
)
from src.models.extraction import Extraction
from src.models.scorecard import ScorecardResult, ScorecardRun
from src.models.scorecard_evidence import ScorecardEvidence


async def _seed_company_graph(db_session: AsyncSession) -> tuple[Company, Document, ScorecardRun]:
    company = Company(name="Cascade Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    document = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="cascade.pdf",
        storage_uri="s3://bucket/cascade.pdf",
        checksum="cascade",
        file_size_bytes=100,
        processing_status=ProcessingStatus.EXTRACTED,
    )
    db_session.add(document)
    await db_session.flush()

    chunk = DocumentChunk(
        document_id=document.id,
        page_number=1,
        chunk_index=0,
        chunk_text="Revenue data",
        chunk_type=ChunkType.TEXT,
        char_start=0,
        char_end=12,
    )
    db_session.add(chunk)
    await db_session.flush()

    claim = Extraction(
        chunk_id=chunk.id,
        company_id=company.id,
        field_name="stated_revenue",
        field_value={"value": 12_000_000},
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
    db_session.add_all([claim, fact])
    await db_session.flush()

    run = ScorecardRun(
        company_id=company.id,
        overall_score=0.8,
        weights_used={"finance_cost_intensity": {"original": 0.2, "effective": 1.0}},
    )
    db_session.add(run)
    await db_session.flush()

    result = ScorecardResult(
        run_id=run.id,
        company_id=company.id,
        criterion="finance_cost_intensity",
        score=0.8,
        weight=1.0,
    )
    db_session.add(result)
    await db_session.flush()

    evidence = ScorecardEvidence(
        scorecard_result_id=result.id,
        extraction_id=fact.id,
    )
    db_session.add(evidence)

    contradiction = Contradiction(
        company_id=company.id,
        claim_extraction_id=claim.id,
        evidence_extraction_id=fact.id,
        contradiction_type="volume_mismatch",
        severity=ContradictionSeverity.CRITICAL,
        description="Revenue mismatch",
        review_status=ContradictionReviewStatus.PENDING,
    )
    db_session.add(contradiction)

    scenario = BridgeScenario(
        company_id=company.id,
        scenario_name="base",
        assumptions={},
        fee_compression=Decimal("1000"),
        settlement_reduction=Decimal("200"),
        fx_spread_savings=Decimal("300"),
        manual_close_reduction=Decimal("400"),
        working_capital_release=Decimal("500"),
        recurring_ebitda_impact=Decimal("1900"),
        total_ebitda_impact=Decimal("2400"),
        review_status=BridgeReviewStatus.DRAFT,
    )
    db_session.add(scenario)
    await db_session.flush()

    bridge_evidence = BridgeScenarioEvidence(
        bridge_scenario_id=scenario.id,
        extraction_id=fact.id,
        assumption_field="annual_revenue",
    )
    db_session.add(bridge_evidence)
    await db_session.commit()

    return company, document, run


@pytest.mark.asyncio(loop_scope="session")
async def test_delete_company_cascades_related_rows(db_session: AsyncSession):
    company, _, _ = await _seed_company_graph(db_session)

    company_obj = await db_session.get(Company, company.id)
    await db_session.delete(company_obj)
    await db_session.commit()

    for model in (
        Document,
        DocumentChunk,
        Extraction,
        ScorecardRun,
        ScorecardResult,
        ScorecardEvidence,
        Contradiction,
        BridgeScenario,
        BridgeScenarioEvidence,
    ):
        result = await db_session.execute(select(model))
        assert result.scalars().first() is None


@pytest.mark.asyncio(loop_scope="session")
async def test_chunk_unique_constraint_rejects_duplicates(db_session: AsyncSession):
    company = Company(name="Chunk Unique Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    document = Document(
        company_id=company.id,
        doc_type=DocType.CIM,
        filename="dup.pdf",
        storage_uri="s3://bucket/dup.pdf",
        checksum="dup",
        file_size_bytes=100,
        processing_status=ProcessingStatus.PARSED,
    )
    db_session.add(document)
    await db_session.flush()

    db_session.add(
        DocumentChunk(
            document_id=document.id,
            page_number=1,
            chunk_index=0,
            chunk_text="one",
            chunk_type=ChunkType.TEXT,
            char_start=0,
            char_end=3,
        )
    )
    await db_session.commit()

    db_session.add(
        DocumentChunk(
            document_id=document.id,
            page_number=1,
            chunk_index=0,
            chunk_text="two",
            chunk_type=ChunkType.TEXT,
            char_start=4,
            char_end=7,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.asyncio(loop_scope="session")
async def test_scorecard_result_unique_constraint_rejects_duplicates(
    db_session: AsyncSession,
):
    company = Company(name="Scorecard Unique Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    run = ScorecardRun(
        company_id=company.id,
        overall_score=0.5,
        weights_used={"finance_cost_intensity": {"original": 0.2, "effective": 1.0}},
    )
    db_session.add(run)
    await db_session.flush()

    db_session.add(
        ScorecardResult(
            run_id=run.id,
            company_id=company.id,
            criterion="finance_cost_intensity",
            score=0.5,
            weight=1.0,
        )
    )
    await db_session.commit()

    db_session.add(
        ScorecardResult(
            run_id=run.id,
            company_id=company.id,
            criterion="finance_cost_intensity",
            score=0.7,
            weight=1.0,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()
