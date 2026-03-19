# Architecture

## System Overview

```
Documents (CIMs, financials, bank statements, processor reports)
    |
    v
[Object Storage (MinIO/S3)] -- raw PDFs, versioned
    |
    v
[Document Ingestion] -- PyMuPDF + pdfplumber
    |
    v
[Chunking Layer] -- page-level segmentation, typed chunks
    |
    v
[LLM Extraction] -- structured extraction via schema -> JSON
    |                  outputs tagged as fact | claim | derived | assumption
    v
[PostgreSQL] -- 13 tables: companies, chunks, extractions, scores, contradictions, bridges, jobs
    |
    v
[Thesis Engine]
    |--- Thesis-Fit Screener (deterministic scoring, 6 criteria)
    |--- Contradiction Engine (claims vs facts, severity thresholds)
    |--- EBITDA Bridge (parameterized financial model, 3 scenarios)
    |
    v
[Analyst Review Layer] -- review state, overrides, approved values
    |
    v
[FastAPI REST API + Celery Job Queue]
```

## Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| Language | Python 3.12+ | |
| Framework | FastAPI | Async REST API |
| Database | PostgreSQL 16 | Source of truth |
| ORM | SQLAlchemy 2.0 (async) + Alembic | |
| Object Storage | MinIO (dev) / S3 (prod) | Unified S3-compatible interface |
| PDF Parsing | PyMuPDF + pdfplumber | Text + table extraction |
| LLM | Claude API (model-agnostic interface) | Swappable providers |
| Job Queue | Celery + Redis | 3 queues: parsing, extraction, default |
| Validation | Pydantic v2 | Schemas for requests, responses, and extractions |
| Containerization | Docker + docker-compose | All services containerized |
| Logging | Structlog | JSON structured logging |
| Testing | pytest + pytest-asyncio | 107 tests |

## Project Structure

```
src/
  models/       13 SQLAlchemy models (company, document, chunk, extraction, scorecard, contradiction, bridge, job, user)
  storage/      S3-compatible object storage (upload, download, streaming multipart)
  ingestion/    PDF parsing (PyMuPDF + pdfplumber) and page-level chunking
  extraction/   LLM-powered structured extraction (BaseExtractor ABC, Claude implementation)
  engine/       Thesis-fit screener, contradiction detector, EBITDA bridge calculator
  jobs/         Celery tasks with chaining (parse -> extract -> scorecard + contradictions)
  api/          FastAPI endpoints (25 endpoints across 7 resource types)
  utils/        Structured logging

tests/          107 tests across API, ingestion, extraction, engine, jobs, storage, and database
docs/           Technical documentation
```
