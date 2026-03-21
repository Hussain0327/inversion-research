"""Orchestrates PDF download, parsing, and chunk creation."""

import uuid

import boto3
from sqlalchemy.orm import Session

from src.config import settings
from src.ingestion.chunker import Chunker
from src.ingestion.pdf_parser import PdfParser
from src.models.chunk import DocumentChunk
from src.models.document import Document
from src.utils.logging import get_logger

logger = get_logger(__name__)


def _sync_download_from_s3(storage_uri: str) -> bytes:
    """Download file from S3/MinIO using boto3 sync client.

    Uses boto3 directly to avoid modifying the async storage ABC.
    """
    # Parse storage_uri: s3://bucket/key
    if not storage_uri.startswith("s3://"):
        raise ValueError(f"Invalid storage URI: {storage_uri}")
    without_scheme = storage_uri[len("s3://"):]
    bucket, _, key = without_scheme.partition("/")
    if not key:
        raise ValueError(f"No key found in storage URI: {storage_uri}")

    s3_client = boto3.client(
        "s3",
        endpoint_url=f"{'https' if settings.MINIO_USE_SSL else 'http'}://{settings.MINIO_ENDPOINT}",
        aws_access_key_id=settings.MINIO_ACCESS_KEY,
        aws_secret_access_key=settings.MINIO_SECRET_KEY,
    )
    response = s3_client.get_object(Bucket=bucket, Key=key)
    return response["Body"].read()


def process_document(session: Session, document_id: uuid.UUID) -> int:
    """Orchestrate PDF processing: download, parse, chunk, store chunks.

    Returns the number of chunks created.
    """
    document = session.get(Document, document_id)
    if document is None:
        raise ValueError(f"Document {document_id} not found")

    logger.info("Downloading PDF from storage", document_id=str(document_id))
    pdf_bytes = _sync_download_from_s3(document.storage_uri)

    parser = PdfParser()
    pages = parser.parse_with_pymupdf(pdf_bytes)
    if not pages:
        raise ValueError(f"PDF has no extractable pages: document {document_id}")
    tables = parser.extract_tables_pdfplumber(pdf_bytes)

    chunker = Chunker()
    chunk_data_list = chunker.chunk_document(pages, tables)

    # Create DocumentChunk records
    for chunk_data in chunk_data_list:
        chunk = DocumentChunk(
            document_id=document_id,
            page_number=chunk_data.page_number,
            chunk_index=chunk_data.chunk_index,
            chunk_text=chunk_data.chunk_text,
            chunk_type=chunk_data.chunk_type,
            char_start=chunk_data.char_start,
            char_end=chunk_data.char_end,
            table_json=chunk_data.table_json,
        )
        session.add(chunk)

    # Update document page count
    document.page_count = len(pages)
    session.flush()

    logger.info(
        "Document processed",
        document_id=str(document_id),
        page_count=len(pages),
        chunk_count=len(chunk_data_list),
    )
    return len(chunk_data_list)
