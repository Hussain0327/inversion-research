from unittest.mock import patch

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_jobs(client: AsyncClient):
    response = await client.get("/api/v1/jobs")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] is not None


@pytest.mark.asyncio
async def test_retry_job_max_retries(client: AsyncClient):
    """Fix 16: Retry should be blocked after MAX_RETRIES attempts."""
    # Create a company + upload doc to get a job
    company_resp = await client.post(
        "/api/v1/companies", json={"name": "Retry Corp"}
    )
    company_id = company_resp.json()["id"]

    with patch("src.jobs.parse_tasks.parse_document.delay"):
        upload_resp = await client.post(
            f"/api/v1/companies/{company_id}/documents",
            files={"file": ("test.pdf", b"%PDF-1.4 fake", "application/pdf")},
        )
    job_id = upload_resp.json()["job_id"]

    # Manually set job to FAILED with max attempts via direct DB manipulation
    from src.api.deps import get_db
    from src.main import app

    override = app.dependency_overrides.get(get_db)
    # Get the session from the override
    async for session in override():
        from src.models.enums import JobStatus
        from src.models.job import Job

        job = await session.get(Job, job_id)
        job.status = JobStatus.FAILED
        job.attempts = 3  # MAX_RETRIES
        await session.commit()
        break

    # Try to retry — should be blocked
    response = await client.post(f"/api/v1/jobs/{job_id}/retry")
    assert response.status_code == 400
    assert "maximum retry limit" in response.json()["detail"]


@pytest.mark.asyncio
async def test_get_job_not_found(client: AsyncClient):
    response = await client.get("/api/v1/jobs/00000000-0000-0000-0000-000000000099")
    assert response.status_code == 404
