import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.chat import ChatMessage, ChatSession
from src.models.company import Company
from src.models.enums import ChatRole, CompanyStatus


@pytest.mark.asyncio(loop_scope="session")
async def test_create_chat_session(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Chat Test Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    resp = await client.post(
        f"/api/v1/companies/{company.id}/chat/sessions",
        json={"title": "Test Session"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Test Session"
    assert data["company_id"] == str(company.id)


@pytest.mark.asyncio(loop_scope="session")
async def test_create_chat_session_default_title(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Chat Default Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.commit()

    resp = await client.post(f"/api/v1/companies/{company.id}/chat/sessions")
    assert resp.status_code == 201
    assert resp.json()["title"] == "New Chat"


@pytest.mark.asyncio(loop_scope="session")
async def test_create_chat_session_company_not_found(client: AsyncClient):
    resp = await client.post(
        f"/api/v1/companies/{uuid.uuid4()}/chat/sessions",
        json={"title": "Ghost"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio(loop_scope="session")
async def test_list_chat_sessions(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="List Sessions Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    for i in range(3):
        session = ChatSession(company_id=company.id, title=f"Session {i}")
        db_session.add(session)
    await db_session.commit()

    resp = await client.get(f"/api/v1/companies/{company.id}/chat/sessions")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3


@pytest.mark.asyncio(loop_scope="session")
async def test_list_chat_messages(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="List Msgs Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    session = ChatSession(company_id=company.id, title="Msg Test")
    db_session.add(session)
    await db_session.flush()

    for role, content in [
        (ChatRole.SYSTEM, "System prompt"),
        (ChatRole.USER, "Hello"),
        (ChatRole.ASSISTANT, "Hi there"),
    ]:
        msg = ChatMessage(session_id=session.id, role=role, content=content)
        db_session.add(msg)
    await db_session.commit()

    resp = await client.get(f"/api/v1/companies/{company.id}/chat/sessions/{session.id}/messages")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3
    # Messages should be in ASC order
    assert data["items"][0]["role"] == "system"
    assert data["items"][1]["role"] == "user"
    assert data["items"][2]["role"] == "assistant"


@pytest.mark.asyncio(loop_scope="session")
async def test_list_messages_session_not_found(client: AsyncClient):
    fake_company = uuid.uuid4()
    fake_session = uuid.uuid4()
    resp = await client.get(
        f"/api/v1/companies/{fake_company}/chat/sessions/{fake_session}/messages"
    )
    assert resp.status_code == 404


@pytest.mark.asyncio(loop_scope="session")
async def test_send_chat_message(client: AsyncClient, db_session: AsyncSession):
    company = Company(name="Send Msg Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    session = ChatSession(company_id=company.id, title="Send Test")
    db_session.add(session)
    await db_session.flush()

    # Add system message
    sys_msg = ChatMessage(session_id=session.id, role=ChatRole.SYSTEM, content="You are helpful.")
    db_session.add(sys_msg)
    await db_session.commit()

    # Mock the Anthropic client
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="I'm an AI assistant.")]

    with patch("src.api.chat.anthropic.AsyncAnthropic") as mock_cls:
        mock_instance = AsyncMock()
        mock_instance.messages.create = AsyncMock(return_value=mock_response)
        mock_cls.return_value = mock_instance

        resp = await client.post(
            f"/api/v1/companies/{company.id}/chat/sessions/{session.id}/messages",
            json={"content": "What is the company status?"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["role"] == "assistant"
    assert data["content"] == "I'm an AI assistant."


@pytest.mark.asyncio(loop_scope="session")
async def test_send_message_session_not_found(client: AsyncClient):
    fake_company = uuid.uuid4()
    fake_session = uuid.uuid4()
    resp = await client.post(
        f"/api/v1/companies/{fake_company}/chat/sessions/{fake_session}/messages",
        json={"content": "Hello"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio(loop_scope="session")
async def test_send_message_llm_error_returns_fallback(
    client: AsyncClient, db_session: AsyncSession
):
    company = Company(name="LLM Error Co", status=CompanyStatus.SCREENING)
    db_session.add(company)
    await db_session.flush()

    session = ChatSession(company_id=company.id, title="Error Test")
    db_session.add(session)
    await db_session.flush()

    sys_msg = ChatMessage(session_id=session.id, role=ChatRole.SYSTEM, content="System.")
    db_session.add(sys_msg)
    await db_session.commit()

    with patch("src.api.chat.anthropic.AsyncAnthropic") as mock_cls:
        mock_instance = AsyncMock()
        mock_instance.messages.create = AsyncMock(side_effect=Exception("API down"))
        mock_cls.return_value = mock_instance

        resp = await client.post(
            f"/api/v1/companies/{company.id}/chat/sessions/{session.id}/messages",
            json={"content": "Help"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["role"] == "assistant"
    assert "error" in data["content"].lower()
