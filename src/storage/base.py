"""Abstract base class for object storage backends."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator


class BaseStorage(ABC):
    @abstractmethod
    async def upload(self, key: str, data: bytes, content_type: str) -> str:
        """Uploads a file from bytes.

        Args:
            key: The storage key (path) for the file.
            data: File contents as bytes.
            content_type: MIME type of the file.

        Returns:
            The storage URI of the uploaded file.
        """

    @abstractmethod
    async def upload_stream(
        self,
        key: str,
        stream: AsyncIterator[bytes],
        content_type: str,
        content_length: int,
    ) -> str:
        """Uploads a file from an async byte stream.

        Args:
            key: The storage key (path) for the file.
            stream: Async iterator yielding file chunks.
            content_type: MIME type of the file.
            content_length: Total file size in bytes.

        Returns:
            The storage URI of the uploaded file.
        """

    @abstractmethod
    async def download(self, key: str) -> bytes:
        """Downloads a file by key.

        Args:
            key: The storage key to download.

        Returns:
            The file contents as bytes.
        """

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Checks whether a key exists in storage.

        Args:
            key: The storage key to check.

        Returns:
            True if the key exists, False otherwise.
        """

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Deletes a file by key.

        Args:
            key: The storage key to delete.
        """

    @abstractmethod
    async def generate_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        """Generates a presigned download URL.

        Args:
            key: The storage key for the file.
            expires_in: URL expiry time in seconds.

        Returns:
            A presigned URL string.
        """
