import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.company import Company
from src.models.document import Document
from src.models.enums import CompanyStatus, DocType, ProcessingStatus


@pytest.mark.asyncio(loop_scope="session")
async def test_list_documents_is_scoped_to_company(
    client: AsyncClient,
    db_session: AsyncSession,
):
    company_a = Company(name="Company A", status=CompanyStatus.SCREENING)
    company_b = Company(name="Company B", status=CompanyStatus.SCREENING)
    db_session.add_all([company_a, company_b])
    await db_session.flush()

    db_session.add_all(
        [
            Document(
                company_id=company_a.id,
                doc_type=DocType.CIM,
                filename="a.pdf",
                storage_uri="s3://bucket/a.pdf",
                checksum="a",
                file_size_bytes=100,
                processing_status=ProcessingStatus.PENDING,
            ),
            Document(
                company_id=company_b.id,
                doc_type=DocType.CIM,
                filename="b.pdf",
                storage_uri="s3://bucket/b.pdf",
                checksum="b",
                file_size_bytes=100,
                processing_status=ProcessingStatus.PENDING,
            ),
        ]
    )
    await db_session.commit()

    response = await client.get(f"/api/v1/companies/{company_a.id}/documents")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["company_id"] == str(company_a.id)
