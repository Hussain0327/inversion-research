"""Fix 10: exists() should only catch 404/NoSuchKey, not auth errors."""

from unittest.mock import AsyncMock, patch

import pytest
from botocore.exceptions import ClientError

from src.storage.s3_compatible import S3CompatibleStorage


def _make_client_error(code: str) -> ClientError:
    return ClientError(
        error_response={"Error": {"Code": code, "Message": "test"}},
        operation_name="HeadObject",
    )


@pytest.mark.asyncio
async def test_exists_returns_false_on_404():
    storage = S3CompatibleStorage()
    mock_client = AsyncMock()
    mock_client.head_object.side_effect = _make_client_error("404")

    with patch.object(storage, "_client") as ctx:
        ctx.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        ctx.return_value.__aexit__ = AsyncMock(return_value=False)
        result = await storage.exists("some/key")

    assert result is False


@pytest.mark.asyncio
async def test_exists_returns_false_on_no_such_key():
    storage = S3CompatibleStorage()
    mock_client = AsyncMock()
    mock_client.head_object.side_effect = _make_client_error("NoSuchKey")

    with patch.object(storage, "_client") as ctx:
        ctx.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        ctx.return_value.__aexit__ = AsyncMock(return_value=False)
        result = await storage.exists("some/key")

    assert result is False


@pytest.mark.asyncio
async def test_exists_raises_on_403():
    storage = S3CompatibleStorage()
    mock_client = AsyncMock()
    mock_client.head_object.side_effect = _make_client_error("403")

    with patch.object(storage, "_client") as ctx:
        ctx.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        ctx.return_value.__aexit__ = AsyncMock(return_value=False)
        with pytest.raises(ClientError):
            await storage.exists("some/key")
