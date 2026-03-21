import uuid
from collections.abc import AsyncGenerator, Generator
from contextlib import contextmanager
from unittest.mock import AsyncMock

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker

from src.api.deps import get_current_user, get_db, get_storage
from src.config import settings
from src.models import Base
from src.models.enums import UserRole
from src.models.user import User

# Test user constants
TEST_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
TEST_USER_EMAIL = "test@inversion.capital"

TEST_DB_URL = settings.DATABASE_URL.replace("/inversion_engine", "/inversion_engine_test")
TEST_DB_URL_SYNC = settings.DATABASE_URL_SYNC.replace(
    "/inversion_engine", "/inversion_engine_test"
)

_engine = create_async_engine(TEST_DB_URL, echo=False)
_session_factory = async_sessionmaker(_engine, expire_on_commit=False)

# Sync engine for test DB (used by engine tests that need sync sessions)
_sync_engine = create_engine(TEST_DB_URL_SYNC, echo=False)
_sync_session_factory = sessionmaker(_sync_engine, expire_on_commit=False)

# All table names for truncation
_TABLES = [
    "chat_messages",
    "chat_sessions",
    "bridge_scenario_evidence",
    "bridge_scenarios",
    "scorecard_evidence",
    "scorecard_results",
    "scorecard_runs",
    "contradictions",
    "extraction_reviews",
    "extractions",
    "document_chunks",
    "jobs",
    "documents",
    "companies",
    "users",
]


@contextmanager
def _test_sync_session() -> Generator[Session, None, None]:
    """Sync session for the test database."""
    session = _sync_session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def _setup_db():
    """Create test database and tables once per session."""
    admin_url = settings.DATABASE_URL.replace("/inversion_engine", "/postgres")
    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with admin_engine.connect() as conn:
        result = await conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = 'inversion_engine_test'")
        )
        if not result.scalar():
            await conn.execute(text("CREATE DATABASE inversion_engine_test"))
    await admin_engine.dispose()

    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield

    await _engine.dispose()
    _sync_engine.dispose()


@pytest_asyncio.fixture(loop_scope="session")
async def db_session(_setup_db) -> AsyncGenerator[AsyncSession, None]:
    """Per-test session. Truncates all tables after each test."""
    async with _session_factory() as session:
        # Seed test user
        test_user = User(
            id=TEST_USER_ID,
            email=TEST_USER_EMAIL,
            role=UserRole.ADMIN,
            hashed_password="not-a-real-hash",
        )
        session.add(test_user)
        await session.commit()

        yield session

    # Clean up after each test
    async with _engine.begin() as conn:
        for table in _TABLES:
            await conn.execute(text(f"TRUNCATE TABLE {table} CASCADE"))


@pytest_asyncio.fixture(loop_scope="session")
async def mock_storage():
    """Shared mock storage instance for tests."""
    storage = AsyncMock()
    storage._bucket = "inversion-documents"
    storage.upload.return_value = "s3://inversion-documents/test/key"
    storage.upload_stream.return_value = "s3://inversion-documents/test/key"
    return storage


@pytest_asyncio.fixture(loop_scope="session")
async def client(
    db_session: AsyncSession, mock_storage: AsyncMock
) -> AsyncGenerator[AsyncClient, None]:
    """Test HTTP client with dependency overrides."""
    from src.main import app

    async def override_get_db():
        yield db_session

    async def override_get_storage():
        return mock_storage

    async def override_get_current_user():
        return User(
            id=TEST_USER_ID,
            email=TEST_USER_EMAIL,
            role=UserRole.ADMIN,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage] = override_get_storage
    app.dependency_overrides[get_current_user] = override_get_current_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(loop_scope="session")
async def sync_session(_setup_db) -> Generator[Session, None, None]:
    """Sync session for tests that need to call sync engine code."""
    session = _sync_session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_test_sync_session():
    """Replacement for src.database.get_sync_session in tests."""
    return _test_sync_session()


def make_uuid() -> uuid.UUID:
    return uuid.uuid4()
