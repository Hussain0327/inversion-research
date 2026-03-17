import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.company import Company
from src.models.enums import CompanyStatus


@pytest.mark.asyncio(loop_scope="session")
async def test_create_company_empty_name_returns_422(client: AsyncClient):
    response = await client.post("/api/v1/companies", json={"name": ""})
    assert response.status_code == 422


@pytest.mark.asyncio(loop_scope="session")
async def test_limit_too_large_returns_422(client: AsyncClient):
    response = await client.get("/api/v1/companies", params={"limit": 999999})
    assert response.status_code == 422


@pytest.mark.asyncio(loop_scope="session")
async def test_limit_zero_returns_422(client: AsyncClient):
    response = await client.get("/api/v1/companies", params={"limit": 0})
    assert response.status_code == 422


@pytest.mark.asyncio(loop_scope="session")
async def test_invalid_cursor_format_returns_400(client: AsyncClient):
    response = await client.get("/api/v1/companies", params={"cursor": "not-a-uuid"})
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid cursor format"


@pytest.mark.asyncio(loop_scope="session")
async def test_missing_cursor_object_returns_400(client: AsyncClient):
    response = await client.get("/api/v1/companies", params={"cursor": str(uuid.uuid4())})
    assert response.status_code == 400
    assert response.json()["detail"] == "Cursor not found or expired"


@pytest.mark.asyncio(loop_scope="session")
async def test_upload_document_over_size_limit_returns_413(
    client: AsyncClient,
    db_session: AsyncSession,
):
    company = Company(name="Upload Limit Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    async def oversized_chunks(_file):
        yield b"x" * (60 * 1024 * 1024)
        yield b"x" * (50 * 1024 * 1024)

    with patch("src.api.documents._chunked_read", oversized_chunks):
        response = await client.post(
            f"/api/v1/companies/{company.id}/documents",
            files={"file": ("big.pdf", b"ignored", "application/pdf")},
        )

    assert response.status_code == 413


@pytest.mark.asyncio(loop_scope="session")
async def test_filename_is_sanitized(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Filename Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    with patch("src.jobs.parse_tasks.parse_document.delay"):
        response = await client.post(
            f"/api/v1/companies/{company.id}/documents",
            files={"file": ("../../etc/passwd", b"test", "application/pdf")},
        )

    assert response.status_code == 201
    filename = response.json()["filename"]
    assert "/" not in filename
    assert "\\" not in filename
    assert not filename.startswith(".")
    assert filename == "passwd"
