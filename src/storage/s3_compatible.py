"""S3-compatible storage backend for MinIO and AWS S3."""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

import aiobotocore.session
from botocore.exceptions import ClientError

from src.config import settings
from src.storage.base import BaseStorage

# Threshold for multipart upload (10 MB)
_MULTIPART_THRESHOLD = 10 * 1024 * 1024
_PART_SIZE = 10 * 1024 * 1024


class S3CompatibleStorage(BaseStorage):
    """Single implementation for both MinIO (dev) and S3 (prod).
    MinIO speaks the S3 protocol — no need for separate implementations.
    """

    def __init__(self) -> None:
        self._session = aiobotocore.session.get_session()
        self._bucket = settings.MINIO_BUCKET
        self._endpoint = f"{'https' if settings.MINIO_USE_SSL else 'http'}://{settings.MINIO_ENDPOINT}"

    @asynccontextmanager
    async def _client(self) -> AsyncGenerator:
        async with self._session.create_client(
            "s3",
            endpoint_url=self._endpoint,
            aws_access_key_id=settings.MINIO_ACCESS_KEY,
            aws_secret_access_key=settings.MINIO_SECRET_KEY,
            region_name="us-east-1",
        ) as client:
            yield client

    async def upload(self, key: str, data: bytes, content_type: str) -> str:
        async with self._client() as client:
            await client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        return f"s3://{self._bucket}/{key}"

    async def upload_stream(
        self,
        key: str,
        stream: AsyncIterator[bytes],
        content_type: str,
        content_length: int,
    ) -> str:
        async with self._client() as client:
            if content_length <= _MULTIPART_THRESHOLD:
                # Small file: collect and put_object
                chunks = []
                async for chunk in stream:
                    chunks.append(chunk)
                data = b"".join(chunks)
                await client.put_object(
                    Bucket=self._bucket,
                    Key=key,
                    Body=data,
                    ContentType=content_type,
                )
            else:
                # Large file: multipart upload
                mpu = await client.create_multipart_upload(
                    Bucket=self._bucket, Key=key, ContentType=content_type
                )
                upload_id = mpu["UploadId"]
                parts = []
                part_number = 1
                buffer = b""
                try:
                    async for chunk in stream:
                        buffer += chunk
                        while len(buffer) >= _PART_SIZE:
                            part_data = buffer[:_PART_SIZE]
                            buffer = buffer[_PART_SIZE:]
                            resp = await client.upload_part(
                                Bucket=self._bucket,
                                Key=key,
                                UploadId=upload_id,
                                PartNumber=part_number,
                                Body=part_data,
                            )
                            parts.append(
                                {"ETag": resp["ETag"], "PartNumber": part_number}
                            )
                            part_number += 1
                    # Upload remaining buffer
                    if buffer:
                        resp = await client.upload_part(
                            Bucket=self._bucket,
                            Key=key,
                            UploadId=upload_id,
                            PartNumber=part_number,
                            Body=buffer,
                        )
                        parts.append(
                            {"ETag": resp["ETag"], "PartNumber": part_number}
                        )
                    await client.complete_multipart_upload(
                        Bucket=self._bucket,
                        Key=key,
                        UploadId=upload_id,
                        MultipartUpload={"Parts": parts},
                    )
                except Exception:
                    await client.abort_multipart_upload(
                        Bucket=self._bucket, Key=key, UploadId=upload_id
                    )
                    raise
        return f"s3://{self._bucket}/{key}"

    async def download(self, key: str) -> bytes:
        async with self._client() as client:
            response = await client.get_object(Bucket=self._bucket, Key=key)
            async with response["Body"] as stream:
                return await stream.read()

    async def exists(self, key: str) -> bool:
        async with self._client() as client:
            try:
                await client.head_object(Bucket=self._bucket, Key=key)
                return True
            except ClientError as e:
                if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
                    return False
                raise

    async def delete(self, key: str) -> None:
        async with self._client() as client:
            await client.delete_object(Bucket=self._bucket, Key=key)

    async def generate_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        async with self._client() as client:
            url = await client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_in,
            )
            return url
