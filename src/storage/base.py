from abc import ABC, abstractmethod
from collections.abc import AsyncIterator


class BaseStorage(ABC):
    @abstractmethod
    async def upload(self, key: str, data: bytes, content_type: str) -> str:
        """Upload file, return storage URI."""

    @abstractmethod
    async def upload_stream(
        self,
        key: str,
        stream: AsyncIterator[bytes],
        content_type: str,
        content_length: int,
    ) -> str:
        """Upload file from an async byte stream, return storage URI."""

    @abstractmethod
    async def download(self, key: str) -> bytes:
        """Download file by key."""

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a file by key."""

    @abstractmethod
    async def generate_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        """Generate a presigned download URL."""
