import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_company(client: AsyncClient):
    response = await client.post(
        "/api/v1/companies",
        json={"name": "Acme Payments", "sector": "Payment Infrastructure"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Acme Payments"
    assert data["sector"] == "Payment Infrastructure"
    assert data["status"] == "screening"
    assert "id" in data


@pytest.mark.asyncio
async def test_list_companies(client: AsyncClient):
    # Create two companies
    await client.post("/api/v1/companies", json={"name": "Company A"})
    await client.post("/api/v1/companies", json={"name": "Company B"})

    response = await client.get("/api/v1/companies")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) >= 2


@pytest.mark.asyncio
async def test_get_company(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/companies",
        json={"name": "Test Corp"},
    )
    company_id = create_resp.json()["id"]

    response = await client.get(f"/api/v1/companies/{company_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Test Corp"


@pytest.mark.asyncio
async def test_get_company_not_found(client: AsyncClient):
    response = await client.get("/api/v1/companies/00000000-0000-0000-0000-000000000099")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_company(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/companies",
        json={"name": "Old Name"},
    )
    company_id = create_resp.json()["id"]

    response = await client.patch(
        f"/api/v1/companies/{company_id}",
        json={"name": "New Name", "status": "diligence"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"
    assert response.json()["status"] == "diligence"


@pytest.mark.asyncio
async def test_pagination(client: AsyncClient):
    # Create 3 companies
    for i in range(3):
        await client.post("/api/v1/companies", json={"name": f"Paginate Co {i}"})

    # Get first page of 2
    response = await client.get("/api/v1/companies", params={"limit": 2})
    data = response.json()
    assert len(data["items"]) == 2
    assert data["next_cursor"] is not None

    # Get next page — cursor is now a string (UUID format)
    response = await client.get(
        "/api/v1/companies",
        params={"limit": 2, "cursor": data["next_cursor"]},
    )
    data2 = response.json()
    assert len(data2["items"]) >= 1
