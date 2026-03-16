from unittest.mock import patch

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_upload_document(client: AsyncClient):
    # Create a company first
    company_resp = await client.post(
        "/api/v1/companies",
        json={"name": "Doc Test Corp"},
    )
    company_id = company_resp.json()["id"]

    with patch("src.jobs.parse_tasks.parse_document.delay"):
        response = await client.post(
            f"/api/v1/companies/{company_id}/documents",
            files={"file": ("test.pdf", b"%PDF-1.4 fake content", "application/pdf")},
            data={"doc_type": "cim"},
        )

    assert response.status_code == 201
    data = response.json()
    assert data["filename"] == "test.pdf"
    assert "document_id" in data
    assert "job_id" in data
    # Fix 6: storage_uri should be set to final value
    assert data["storage_uri"].startswith("s3://")
    assert data["storage_uri"] != ""


@pytest.mark.asyncio
async def test_list_documents(client: AsyncClient):
    company_resp = await client.post(
        "/api/v1/companies",
        json={"name": "List Docs Corp"},
    )
    company_id = company_resp.json()["id"]

    response = await client.get(f"/api/v1/companies/{company_id}/documents")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    # Fix 17: total should be present
    assert "total" in data


@pytest.mark.asyncio
async def test_upload_document_company_not_found(client: AsyncClient):
    response = await client.post(
        "/api/v1/companies/00000000-0000-0000-0000-000000000099/documents",
        files={"file": ("test.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert response.status_code == 404
