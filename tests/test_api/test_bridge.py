import uuid
from unittest.mock import MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.bridge import BridgeScenario
from src.models.company import Company
from src.models.enums import BridgeReviewStatus, CompanyStatus


@pytest.mark.asyncio(loop_scope="session")
async def test_run_bridge_creates_job(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Bridge API Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    with patch("src.jobs.engine_tasks.run_bridge") as mock_task:
        mock_task.delay = MagicMock()
        resp = await client.post(
            f"/api/v1/companies/{company.id}/bridge",
            json={
                "scenario_name": "base",
                "assumptions": {
                    "current_fee_rate": 0.029,
                    "target_fee_rate": 0.020,
                    "monthly_volume": 5000000,
                },
            },
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["job_type"] == "run_bridge"
    assert data["status"] == "queued"


@pytest.mark.asyncio(loop_scope="session")
async def test_run_bridge_company_not_found(client: AsyncClient):
    resp = await client.post(
        f"/api/v1/companies/{uuid.uuid4()}/bridge",
        json={"scenario_name": "base", "assumptions": {}},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio(loop_scope="session")
async def test_list_scenarios_empty(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="No Scenarios Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    resp = await client.get(f"/api/v1/companies/{company.id}/bridge/scenarios")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


@pytest.mark.asyncio(loop_scope="session")
async def test_list_scenarios_with_data(client: AsyncClient, db_session: AsyncSession):
    from decimal import Decimal

    company = Company(name="Scenario Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    scenario = BridgeScenario(
        company_id=company.id,
        scenario_name="base",
        assumptions={"current_fee_rate": "0.029"},
        fee_compression=Decimal("540000"),
        settlement_reduction=Decimal("30000"),
        fx_spread_savings=Decimal("84000"),
        manual_close_reduction=Decimal("90000"),
        working_capital_release=Decimal("600000"),
        total_ebitda_impact=Decimal("1344000"),
        review_status=BridgeReviewStatus.DRAFT,
    )
    db_session.add(scenario)
    await db_session.commit()

    resp = await client.get(f"/api/v1/companies/{company.id}/bridge/scenarios")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["scenario_name"] == "base"


@pytest.mark.asyncio(loop_scope="session")
async def test_review_bridge_scenario(client: AsyncClient, db_session: AsyncSession):
    from decimal import Decimal

    company = Company(name="Bridge Review Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    scenario = BridgeScenario(
        company_id=company.id,
        scenario_name="base",
        assumptions={},
        total_ebitda_impact=Decimal("100000"),
        review_status=BridgeReviewStatus.DRAFT,
    )
    db_session.add(scenario)
    await db_session.commit()

    resp = await client.post(
        f"/api/v1/bridge/{scenario.id}/review",
        json={"review_status": "approved", "review_notes": "LGTM"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["review_status"] == "approved"


@pytest.mark.asyncio(loop_scope="session")
async def test_review_bridge_not_found(client: AsyncClient):
    resp = await client.post(
        f"/api/v1/bridge/{uuid.uuid4()}/review",
        json={"review_status": "reviewed"},
    )
    assert resp.status_code == 404
