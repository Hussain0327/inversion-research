"""Fix 4: get_sync_session should be a context manager with commit/rollback/close."""

from src.database import get_sync_session


def test_sync_session_is_context_manager():
    """Verify get_sync_session works as a context manager."""
    with get_sync_session() as session:
        assert session is not None
        # Session should be usable
        result = session.execute(
            __import__("sqlalchemy").text("SELECT 1")
        )
        assert result.scalar() == 1
    # After context exit, session should be closed
