"""Company-scoped LLM chat endpoints."""

from uuid import UUID

import anthropic
import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user, get_db
from src.api.pagination import load_cursor_or_400
from src.api.rate_limit import limiter
from src.api.schemas.chat import (
    ChatMessageCreate,
    ChatMessageResponse,
    ChatSessionCreate,
    ChatSessionResponse,
)
from src.api.schemas.common import PaginatedResponse
from src.config import settings
from src.models.chat import ChatMessage, ChatSession
from src.models.company import Company
from src.models.enums import ChatRole
from src.models.user import User
from src.utils.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1", tags=["chat"])


async def _build_system_message(company_id: UUID, db: AsyncSession) -> str:
    """Builds a system prompt enriched with company context.

    Gathers scorecard, contradiction, and extraction summaries to give
    the LLM relevant context for answering questions.

    Args:
        company_id: UUID of the company.
        db: Async database session.

    Returns:
        The assembled system prompt string.
    """
    from src.models.contradiction import Contradiction
    from src.models.extraction import Extraction
    from src.models.scorecard import ScorecardRun

    company = await db.get(Company, company_id)
    if company is None:
        return "You are an analyst assistant."

    parts = [
        f"You are an analyst assistant for {company.name}.",
        f"Company status: {company.status.value}.",
    ]
    if company.sector:
        parts.append(f"Sector: {company.sector}.")
    if company.revenue_estimate is not None:
        parts.append(f"Revenue estimate: ${company.revenue_estimate:,.0f}.")
    if company.ebitda_estimate is not None:
        parts.append(f"EBITDA estimate: ${company.ebitda_estimate:,.0f}.")

    # Latest scorecard
    scorecard_q = (
        select(ScorecardRun)
        .where(ScorecardRun.company_id == company_id)
        .order_by(ScorecardRun.computed_at.desc())
        .limit(1)
    )
    scorecard = (await db.execute(scorecard_q)).scalar_one_or_none()
    if scorecard:
        parts.append(f"Latest overall score: {scorecard.overall_score:.1f}/100.")

    # Contradiction summary
    contra_q = (
        select(func.count())
        .select_from(Contradiction)
        .where(Contradiction.company_id == company_id)
    )
    contra_count = (await db.execute(contra_q)).scalar() or 0
    if contra_count:
        parts.append(f"Open contradictions: {contra_count}.")

    # Extraction summary
    ext_q = (
        select(func.count())
        .select_from(Extraction)
        .where(Extraction.company_id == company_id)
    )
    ext_count = (await db.execute(ext_q)).scalar() or 0
    if ext_count:
        parts.append(f"Total extractions: {ext_count}.")

    parts.append(
        "Answer questions about this company using the context above. "
        "Be concise and analytical. If you don't have enough information, say so."
    )
    return " ".join(parts)


@router.post(
    "/companies/{company_id}/chat/sessions",
    response_model=ChatSessionResponse,
    status_code=201,
)
async def create_chat_session(
    company_id: UUID,
    body: ChatSessionCreate = ChatSessionCreate(),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ChatSession:
    """Creates a new chat session for a company.

    Initializes the session with a system message containing company context.

    Args:
        company_id: UUID of the company.
        body: Optional session configuration with title.
        db: Async database session.

    Returns:
        The created chat session.

    Raises:
        HTTPException: If company not found.
    """
    company = await db.get(Company, company_id)
    if company is None or company.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Company not found")

    session = ChatSession(company_id=company_id, title=body.title)
    db.add(session)
    await db.flush()

    # Create system message with company context
    system_content = await _build_system_message(company_id, db)
    system_msg = ChatMessage(
        session_id=session.id,
        role=ChatRole.SYSTEM,
        content=system_content,
    )
    db.add(system_msg)
    await db.flush()
    await db.refresh(session)

    return session


@router.get(
    "/companies/{company_id}/chat/sessions",
    response_model=PaginatedResponse[ChatSessionResponse],
)
async def list_chat_sessions(
    company_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists chat sessions for a company with cursor-based pagination.

    Args:
        company_id: UUID of the company.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with session items, next cursor, and total count.
    """
    query = (
        select(ChatSession)
        .where(ChatSession.company_id == company_id)
        .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
    )

    if cursor is not None:
        cursor_obj = await load_cursor_or_400(db, ChatSession, cursor)
        query = query.where(
            sa.tuple_(ChatSession.created_at, ChatSession.id)
            < sa.tuple_(cursor_obj.created_at, cursor_obj.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    items = list(result.scalars().all())

    next_cursor = None
    if len(items) > limit:
        items = items[:limit]
        next_cursor = str(items[-1].id)

    count_query = (
        select(func.count())
        .select_from(ChatSession)
        .where(ChatSession.company_id == company_id)
    )
    total = (await db.execute(count_query)).scalar()

    return {"items": items, "next_cursor": next_cursor, "total": total}


@router.get(
    "/companies/{company_id}/chat/sessions/{session_id}/messages",
    response_model=PaginatedResponse[ChatMessageResponse],
)
async def list_chat_messages(
    company_id: UUID,
    session_id: UUID,
    cursor: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Lists messages in a chat session with cursor-based pagination.

    Args:
        session_id: UUID of the chat session.
        cursor: Optional pagination cursor.
        limit: Maximum number of items to return.
        db: Async database session.

    Returns:
        Paginated response with message items, next cursor, and total count.

    Raises:
        HTTPException: If session not found.
    """
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    if session.company_id != company_id:
        raise HTTPException(status_code=404, detail="Chat session not found")

    query = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )

    if cursor is not None:
        cursor_obj = await load_cursor_or_400(db, ChatMessage, cursor)
        query = query.where(
            sa.tuple_(ChatMessage.created_at, ChatMessage.id)
            > sa.tuple_(cursor_obj.created_at, cursor_obj.id)
        )

    query = query.limit(limit + 1)
    result = await db.execute(query)
    items = list(result.scalars().all())

    next_cursor = None
    if len(items) > limit:
        items = items[:limit]
        next_cursor = str(items[-1].id)

    count_query = (
        select(func.count())
        .select_from(ChatMessage)
        .where(ChatMessage.session_id == session_id)
    )
    total = (await db.execute(count_query)).scalar()

    return {"items": items, "next_cursor": next_cursor, "total": total}


@router.post(
    "/companies/{company_id}/chat/sessions/{session_id}/messages",
    response_model=ChatMessageResponse,
    status_code=201,
)
@limiter.limit("20/minute")
async def send_chat_message(
    request: Request,
    company_id: UUID,
    session_id: UUID,
    body: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ChatMessage:
    """Sends a user message and returns the LLM assistant response.

    Saves the user message, calls Claude with the full conversation
    history, and persists the assistant reply.

    Args:
        session_id: UUID of the chat session.
        body: Message content.
        db: Async database session.

    Returns:
        The assistant's response message.

    Raises:
        HTTPException: If session not found.
    """
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    if session.company_id != company_id:
        raise HTTPException(status_code=404, detail="Chat session not found")

    # Save user message
    user_msg = ChatMessage(
        session_id=session_id,
        role=ChatRole.USER,
        content=body.content,
    )
    db.add(user_msg)
    await db.flush()

    # Load recent message history for LLM context (last 50 messages)
    history_q = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(50)
    )
    result = await db.execute(history_q)
    all_messages = list(reversed(result.scalars().all()))

    # Separate system messages (top-level param) from user/assistant messages
    system_prompt = "\n".join(
        msg.content for msg in all_messages if msg.role == ChatRole.SYSTEM
    )
    messages_for_llm = [
        {"role": msg.role.value, "content": msg.content}
        for msg in all_messages
        if msg.role != ChatRole.SYSTEM
    ]

    # Call Claude
    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    try:
        response = await client.messages.create(
            model=settings.CHAT_MODEL,
            max_tokens=4096,
            system=system_prompt,
            messages=messages_for_llm,
        )
        assistant_content = response.content[0].text
    except Exception:  # Intentional: graceful LLM fallback.
        logger.exception("LLM call failed", session_id=str(session_id))
        assistant_content = (
            "I'm sorry, I encountered an error processing your request. "
            "Please try again."
        )

    # Save assistant message
    assistant_msg = ChatMessage(
        session_id=session_id,
        role=ChatRole.ASSISTANT,
        content=assistant_content,
    )
    db.add(assistant_msg)
    await db.flush()
    await db.refresh(assistant_msg)

    return assistant_msg
