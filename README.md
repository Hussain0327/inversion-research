# Inversion Thesis Engine

## What This Is

A proprietary evidence system for Inversion Capital that improves target selection, surfaces diligence contradictions, and underwrites payment-infrastructure value creation with auditable EBITDA bridges.

This is NOT a chatbot, not a generic AI platform, not a memo writer. It is a structured data pipeline with an LLM-powered extraction layer and deterministic scoring on top.

---

## Current Status

**Phase 1 (Foundation)** -- Complete. Data model, API skeleton, storage layer, job queue. 17 tests, 19 production-grade bug fixes.

**Phase 2-4 (Core Engine)** -- Complete. All four engine modules implemented and tested:

- PDF ingestion pipeline (PyMuPDF + pdfplumber + chunker)
- LLM extraction pipeline (Claude API, schema-driven, sync interface)
- Thesis-fit screener (6 deterministic criteria, configurable weights, evidence linkage)
- Contradiction detector (claims vs facts, numeric severity thresholds, consistency tracking)
- EBITDA bridge calculator (5 components, 3 scenario multipliers, evidence linkage)
- Full job chaining: parse -> extract -> scorecard + contradictions
- 25 API endpoints across 7 resource types
- 83 tests passing, lint clean, 13 database tables

---

## Architecture Overview

```
Documents (CIMs, financials, bank statements, processor reports)
    |
    v
[Object Storage (MinIO/S3)] -- raw PDFs, derived artifacts, versioned
    |
    v
[Document Ingestion Layer] -- PyMuPDF (primary) + pdfplumber (tables)
    |
    v
[Chunking Layer] -- page-level segmentation, table extraction, typed chunks
    |
    v
[LLM Extraction Service] -- structured extraction via schema -> JSON
    |                        outputs tagged as fact | claim | derived | assumption
    v
[PostgreSQL] -- companies, chunks, extractions, scores, contradictions, bridges, jobs
    |
    v
[Thesis Engine Modules]
    |--- Thesis-Fit Screener (deterministic scoring)
    |--- Contradiction Engine (cross-document mismatch detection, claims vs facts)
    |--- EBITDA Bridge Underwriter (parameterized financial model)
    |
    v
[Analyst Review Layer] -- review state, overrides, approved values
    |
    v
[FastAPI REST API + Async Job Queue]
    |
    v
[Frontend] -- scorecard UI, contradiction explorer, EBITDA bridge visualizer
```

---

## Tech Stack

| Layer            | Technology                               | Notes                                                               |
| ---------------- | ---------------------------------------- | ------------------------------------------------------------------- |
| Language         | Python 3.12+                             | Core backend, extraction, modeling                                  |
| Framework        | FastAPI                                  | Async REST API                                                      |
| Database         | PostgreSQL 16                            | Source of truth for all structured data                             |
| ORM              | SQLAlchemy 2.0 (async) + Alembic         | Migrations via Alembic                                              |
| Object Storage   | MinIO (dev) / S3 (prod)                  | Raw PDFs, derived artifacts, versioned files                        |
| PDF Parsing      | PyMuPDF (primary), pdfplumber (tables)   | PyMuPDF for general parsing, pdfplumber for layout-sensitive tables |
| LLM Extraction   | Model-agnostic service layer             | Claude API default, swappable                                       |
| Job Queue        | Celery + Redis                           | Async document processing, recomputation, retries                   |
| Validation       | Pydantic v2                              | Request/response models, extraction schemas                         |
| Frontend         | Streamlit (MVP), React + TypeScript (v2) | Streamlit for internal use first                                    |
| Containerization | Docker + docker-compose                  | Postgres + Redis + MinIO + API in containers                        |
| Observability    | Structlog + OpenTelemetry                | Parse failures, extraction latency, contradiction rates             |
| Testing          | pytest + pytest-asyncio                  | Unit tests for extraction, scoring, bridge math                     |

---

## Project Structure

```
inversion-engine/
├── README.md
├── pyproject.toml
├── alembic/
│   └── versions/
│       ├── 0001_initial_schema_v2.py     # companies, users, documents, jobs, chunks, extractions, reviews
│       └── 0002_phase2_models.py         # scorecard, contradictions, bridge tables
├── docker-compose.yml
├── Dockerfile
├── src/
│   ├── __init__.py
│   ├── main.py                           # FastAPI app entrypoint
│   ├── config.py                         # Settings via pydantic-settings
│   ├── database.py                       # Async + sync engine, session factories
│   │
│   ├── models/                           # SQLAlchemy ORM models (13 tables)
│   │   ├── __init__.py                   # All model imports for Alembic
│   │   ├── base.py                       # Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin
│   │   ├── enums.py                      # All enum types (15 enums)
│   │   ├── company.py                    # Target company metadata
│   │   ├── document.py                   # Document metadata + storage refs
│   │   ├── chunk.py                      # Page-level document chunks
│   │   ├── extraction.py                 # Extracted metrics (fact/claim/derived/assumption)
│   │   ├── extraction_review.py          # Analyst review state for extractions
│   │   ├── scorecard.py                  # ScorecardRun + ScorecardResult
│   │   ├── scorecard_evidence.py         # Join table: scorecard <-> extractions
│   │   ├── contradiction.py              # Detected mismatches with evidence
│   │   ├── bridge.py                     # EBITDA bridge scenarios
│   │   ├── bridge_evidence.py            # Join table: bridge <-> extractions
│   │   ├── job.py                        # Async job tracking
│   │   └── user.py                       # User model
│   │
│   ├── storage/                          # Object storage layer
│   │   ├── __init__.py
│   │   ├── base.py                       # Abstract storage interface
│   │   └── s3_compatible.py              # S3/MinIO implementation (unified)
│   │
│   ├── ingestion/                        # Document ingestion pipeline
│   │   ├── __init__.py
│   │   ├── pdf_parser.py                 # PyMuPDF text + pdfplumber tables
│   │   ├── chunker.py                    # Page segmentation, chunk typing
│   │   └── document_processor.py         # Orchestrates download -> parse -> chunk -> DB
│   │
│   ├── extraction/                       # LLM-powered structured extraction
│   │   ├── __init__.py
│   │   ├── base.py                       # BaseExtractor ABC (sync interface)
│   │   ├── claude_extractor.py           # Claude API implementation
│   │   ├── schemas.py                    # 5 Pydantic extraction schemas + field mappings
│   │   └── prompts.py                    # System + user prompt templates
│   │
│   ├── engine/                           # Core thesis engine logic
│   │   ├── __init__.py
│   │   ├── screener.py                   # Thesis-fit scoring (6 criteria, deterministic)
│   │   ├── contradiction.py              # Cross-document mismatch detection
│   │   └── bridge.py                     # EBITDA bridge calculator (3 scenarios)
│   │
│   ├── jobs/                             # Celery task definitions
│   │   ├── __init__.py
│   │   ├── celery_app.py                 # Celery configuration + task routing
│   │   ├── parse_tasks.py                # parse_document -> chains to extract
│   │   ├── extraction_tasks.py           # extract_document -> chains to scorecard + contradictions
│   │   └── engine_tasks.py               # recompute_scorecard, run_contradictions, run_bridge
│   │
│   ├── api/                              # FastAPI route handlers
│   │   ├── __init__.py
│   │   ├── deps.py                       # Dependency injection (DB, storage, auth)
│   │   ├── health.py                     # GET /health
│   │   ├── companies.py                  # CRUD for target companies
│   │   ├── documents.py                  # Upload, list documents
│   │   ├── extractions.py                # Chunks, extractions, extraction reviews
│   │   ├── screener.py                   # Rankings, scorecard detail
│   │   ├── contradictions.py             # Contradiction list, review
│   │   ├── bridge.py                     # Bridge run, scenarios, review
│   │   ├── jobs.py                       # Job list, detail, retry
│   │   └── schemas/                      # Pydantic request/response models
│   │       ├── common.py                 # PaginatedResponse, ErrorResponse
│   │       ├── company.py
│   │       ├── document.py
│   │       ├── job.py
│   │       ├── extraction.py
│   │       ├── chunk.py
│   │       ├── scorecard.py
│   │       ├── contradiction.py
│   │       └── bridge.py
│   │
│   └── utils/
│       ├── __init__.py
│       └── logging.py                    # Structured logging setup
│
└── tests/                                # 83 tests
    ├── conftest.py                       # Fixtures: async DB, sync DB, mock storage, HTTP client
    ├── test_api/                          # API endpoint tests
    │   ├── test_health.py
    │   ├── test_companies.py
    │   ├── test_documents.py
    │   ├── test_extractions.py
    │   ├── test_jobs.py
    │   ├── test_screener.py
    │   ├── test_contradictions.py
    │   └── test_bridge.py
    ├── test_ingestion/                   # PDF parsing + chunking tests
    │   ├── test_pdf_parser.py
    │   ├── test_chunker.py
    │   └── test_document_processor.py
    ├── test_extraction/                  # LLM extraction tests
    │   ├── test_schemas.py
    │   ├── test_claude_extractor.py
    │   └── test_extraction_task.py
    ├── test_engine/                      # Scoring, contradiction, bridge tests
    │   ├── test_screener.py
    │   ├── test_contradiction.py
    │   └── test_bridge.py
    ├── test_jobs/                        # Job chaining tests
    │   └── test_job_chaining.py
    ├── test_database/
    │   └── test_sync_session.py
    └── test_storage/
        └── test_s3_error_handling.py
```

---

## Data Model

13 tables across 2 migrations.

### companies

| Column           | Type      | Notes                                     |
| ---------------- | --------- | ----------------------------------------- |
| id               | UUID (PK) |                                           |
| name             | VARCHAR   | Target company name                       |
| sector           | VARCHAR   | Industry/vertical                         |
| revenue_estimate | DECIMAL   | Reported or estimated annual revenue      |
| ebitda_estimate  | DECIMAL   | Reported or estimated EBITDA              |
| status           | ENUM      | screening / diligence / passed / rejected |
| notes            | TEXT      |                                           |
| created_at       | TIMESTAMP |                                           |
| updated_at       | TIMESTAMP |                                           |

### documents

| Column            | Type      | Notes                                                                                         |
| ----------------- | --------- | --------------------------------------------------------------------------------------------- |
| id                | UUID (PK) |                                                                                               |
| company_id        | UUID (FK) | Links to companies                                                                            |
| doc_type          | ENUM      | cim / financial_statement / bank_statement / processor_report / contract / call_notes / other |
| filename          | VARCHAR   | Original filename                                                                             |
| storage_uri       | VARCHAR   | Path in object storage (MinIO/S3)                                                             |
| checksum          | VARCHAR   | SHA-256 hash for dedup and integrity                                                          |
| file_size_bytes   | BIGINT    |                                                                                               |
| mime_type         | VARCHAR   | application/pdf etc.                                                                          |
| document_version  | INT       | Increments on reprocessing                                                                    |
| page_count        | INT       |                                                                                               |
| processing_status | ENUM      | pending / parsing / parsed / extracting / extracted / failed                                  |
| uploaded_at       | TIMESTAMP |                                                                                               |

No `raw_text` column. Full text lives in chunks. Raw file lives in object storage.

### document_chunks

| Column      | Type      | Notes                                  |
| ----------- | --------- | -------------------------------------- |
| id          | UUID (PK) |                                        |
| document_id | UUID (FK) | Parent document                        |
| page_number | INT       | Source page                            |
| chunk_index | INT       | Order within page                      |
| chunk_text  | TEXT      | Extracted text content                 |
| chunk_type  | ENUM      | text / table / header / ocr / footnote |
| char_start  | INT       | Start offset in full document text     |
| char_end    | INT       | End offset in full document text       |
| table_json  | JSONB     | Structured table data (nullable)       |
| created_at  | TIMESTAMP |                                        |

### extractions

| Column                   | Type      | Notes                                    |
| ------------------------ | --------- | ---------------------------------------- |
| id                       | UUID (PK) |                                          |
| chunk_id                 | UUID (FK) | Source chunk (provenance link)           |
| company_id               | UUID (FK) | Target company                           |
| field_name               | VARCHAR   | e.g. "monthly_processing_volume"         |
| field_value              | JSONB     | Extracted value (flexible type)          |
| extraction_kind          | ENUM      | fact / claim / derived / assumption      |
| extraction_method        | VARCHAR   | e.g. "claude-sonnet-4-schema-v1"         |
| validation_status        | ENUM      | pending / validated / flagged / rejected |
| cross_source_consistency | ENUM      | unchecked / consistent / inconsistent    |
| confidence               | FLOAT     | Nullable                                 |
| review_required          | BOOLEAN   | True if auto-flagged for human review    |
| model_used               | VARCHAR   | Which LLM produced this extraction       |
| extracted_at             | TIMESTAMP |                                          |

### extraction_reviews

| Column         | Type      | Notes                              |
| -------------- | --------- | ---------------------------------- |
| id             | UUID (PK) |                                    |
| extraction_id  | UUID (FK) | The extraction being reviewed      |
| review_status  | ENUM      | approved / overridden / rejected   |
| approved_value | JSONB     | Analyst-corrected value (nullable) |
| reviewed_by    | UUID (FK) | Links to users                     |
| review_notes   | TEXT      |                                    |
| reviewed_at    | TIMESTAMP |                                    |

### scorecard_runs

| Column        | Type      | Notes                                   |
| ------------- | --------- | --------------------------------------- |
| id            | UUID (PK) |                                         |
| company_id    | UUID (FK) |                                         |
| overall_score | FLOAT     | Weighted composite                      |
| weights_used  | JSONB     | Snapshot of weights at computation time |
| computed_at   | TIMESTAMP |                                         |

### scorecard_results

| Column      | Type      | Notes                         |
| ----------- | --------- | ----------------------------- |
| id          | UUID (PK) |                               |
| run_id      | UUID (FK) | Links to scorecard_runs       |
| company_id  | UUID (FK) |                               |
| criterion   | VARCHAR   | e.g. "finance_cost_intensity" |
| score       | FLOAT     | Normalized 0-1 (nullable)     |
| weight      | FLOAT     | Effective weight used         |
| computed_at | TIMESTAMP |                               |

### scorecard_evidence

| Column              | Type      | Notes |
| ------------------- | --------- | ----- |
| id                  | UUID (PK) |       |
| scorecard_result_id | UUID (FK) |       |
| extraction_id       | UUID (FK) |       |

### contradictions

| Column                 | Type      | Notes                                                                                                      |
| ---------------------- | --------- | ---------------------------------------------------------------------------------------------------------- |
| id                     | UUID (PK) |                                                                                                            |
| company_id             | UUID (FK) |                                                                                                            |
| claim_extraction_id    | UUID (FK) | The claim being contradicted (kind=claim)                                                                  |
| evidence_extraction_id | UUID (FK) | The contradicting evidence (kind=fact)                                                                     |
| contradiction_type     | VARCHAR   | volume_mismatch / fee_discrepancy / term_conflict / growth_inconsistency / customer_count_mismatch / other |
| severity               | ENUM      | low / medium / high / critical                                                                             |
| description            | TEXT      | Human-readable explanation                                                                                 |
| review_status          | ENUM      | pending / confirmed / dismissed / resolved                                                                 |
| reviewed_by            | VARCHAR   |                                                                                                            |
| review_notes           | TEXT      |                                                                                                            |
| reviewed_at            | TIMESTAMP |                                                                                                            |
| detected_at            | TIMESTAMP |                                                                                                            |

### bridge_scenarios

| Column                  | Type      | Notes                              |
| ----------------------- | --------- | ---------------------------------- |
| id                      | UUID (PK) |                                    |
| company_id              | UUID (FK) |                                    |
| scenario_name           | VARCHAR   | base / downside / partial_adoption |
| assumptions             | JSONB     | All input parameters               |
| fee_compression         | DECIMAL   | Projected savings                  |
| settlement_reduction    | DECIMAL   | Days saved                         |
| fx_spread_savings       | DECIMAL   |                                    |
| manual_close_reduction  | DECIMAL   |                                    |
| working_capital_release | DECIMAL   |                                    |
| total_ebitda_impact     | DECIMAL   | Net projected EBITDA uplift        |
| review_status           | ENUM      | draft / reviewed / approved        |
| reviewed_by             | VARCHAR   |                                    |
| review_notes            | TEXT      |                                    |
| reviewed_at             | TIMESTAMP |                                    |
| computed_at             | TIMESTAMP |                                    |

### bridge_scenario_evidence

| Column             | Type      | Notes                                     |
| ------------------ | --------- | ----------------------------------------- |
| id                 | UUID (PK) |                                           |
| bridge_scenario_id | UUID (FK) |                                           |
| extraction_id      | UUID (FK) |                                           |
| assumption_field   | VARCHAR   | Which bridge input this evidence supports |

### jobs

| Column        | Type      | Notes                                                                                     |
| ------------- | --------- | ----------------------------------------------------------------------------------------- |
| id            | UUID (PK) |                                                                                           |
| job_type      | ENUM      | parse_document / extract_document / recompute_scorecard / run_contradictions / run_bridge |
| target_id     | UUID      | ID of the entity being processed                                                          |
| status        | ENUM      | queued / running / completed / failed / retrying                                          |
| attempts      | INT       | Number of attempts                                                                        |
| error_message | TEXT      | Last error (nullable)                                                                     |
| parent_job_id | UUID (FK) | Links to parent job for chaining                                                          |
| created_by    | UUID (FK) | Links to users (nullable)                                                                 |
| queued_at     | TIMESTAMP |                                                                                           |
| started_at    | TIMESTAMP |                                                                                           |
| completed_at  | TIMESTAMP |                                                                                           |

---

## Module Details

### 1. Object Storage (`src/storage/`)

Abstract interface for file storage. Single `S3CompatibleStorage` implementation works for both MinIO (dev) and S3 (prod).

- Streaming upload with multipart for files >10 MB
- Presigned URL generation
- S3 orphan cleanup on upload failure

Key format: `{company_id}/{document_id}/{version}/{filename}`

### 2. Document Ingestion (`src/ingestion/`)

Accepts PDF uploads, stores in object storage, extracts text and tables into chunks.

- **PdfParser**: PyMuPDF for text extraction (per page), pdfplumber for table extraction (per page).
- **Chunker**: Segments pages into typed chunks (text, table). Cumulative character offsets. Tables get both `chunk_text` (flattened) and `table_json` (structured headers + rows).
- **DocumentProcessor**: Orchestrator. Downloads PDF from S3 via sync boto3 (avoids modifying async storage ABC), parses, chunks, creates `DocumentChunk` records, updates `document.page_count`.
- All processing runs as Celery tasks. Upload returns immediately with a job ID.

### 3. LLM Extraction Service (`src/extraction/`)

Model-agnostic structured extraction. Feed a chunk + a Pydantic schema, get back typed JSON.

**Key design**: Sync interface (`BaseExtractor.extract()`) because the primary consumer is Celery tasks. FastAPI endpoints only read extractions.

**Extraction kinds** (tagged on every extraction):

- `fact`: observed data from documents (e.g. "Processor fee was 2.9% on page 7")
- `claim`: management assertions (e.g. "Management says fees are below 2%")
- `derived`: computed from other extractions
- `assumption`: model inputs for bridge scenarios

This split is critical for the contradiction engine. Claims get compared against facts.

**Extraction schemas** (`schemas.py`):

- `CompanyFinancials`: revenue, EBITDA, margins, growth rate, customer count, monthly processing volume
- `ProcessorProfile`: processor name, monthly volume, fee rates, settlement terms, contract duration
- `PaymentFlowProfile`: cross-border %, FX exposure, settlement lag, daily settlement float
- `ERPProfile`: system name, version, integration API, data export readiness
- `ManagementClaims`: stated revenue/EBITDA/growth/fees/customers, strategic assertions

**Doc-type schema mapping** (`DOC_TYPE_SCHEMAS`): Each document type maps to specific (schema, extraction_kind) pairs. CIMs get both `CompanyFinancials` (fact) and `ManagementClaims` (claim). Processor reports get `ProcessorProfile` (fact) and `PaymentFlowProfile` (fact).

**Field normalization**: `COMPARABLE_FIELDS` maps claim fields to fact fields for contradiction detection (e.g. `stated_revenue` <-> `annual_revenue`). `FIELD_CONTRADICTION_TYPE` maps field names to contradiction types.

### 4. Thesis-Fit Screener (`src/engine/screener.py`)

Deterministic scoring. No LLM in the loop.

**Scoring criteria**:

| Criterion                | Description                                           | Weight |
| ------------------------ | ----------------------------------------------------- | ------ |
| finance_cost_intensity   | Fee rate normalized (0%=0, 5%+=1.0)                   | 0.20   |
| cross_border_exposure    | Cross-border % normalized (0%=0, 50%+=1.0)            | 0.15   |
| processor_concentration  | 1/count of distinct processors                        | 0.10   |
| settlement_lag           | Settlement days normalized (0=0, 7+=1.0)              | 0.15   |
| reconciliation_burden    | Inverse of data export readiness                      | 0.15   |
| erp_data_readiness       | Based on API availability and ERP info                | 0.10   |

Criteria with no extraction data get `score=None`; their weights are redistributed among criteria that have data. Weights snapshot is stored in `scorecard_runs.weights_used` for reproducibility.

Each criterion result links to supporting extractions via `scorecard_evidence` join table.

### 5. Contradiction Engine (`src/engine/contradiction.py`)

Compares claims against facts. Uses `extraction_kind` to know which is which.

**Algorithm**:

1. Load all extractions for a company
2. Index by field_name and extraction_kind (claim vs fact)
3. For each pair in `COMPARABLE_FIELDS`, compare claim values against fact values
4. Also detect fact-vs-fact contradictions (same field, different sources)
5. Numeric comparison with >5% threshold to detect contradictions
6. Create `Contradiction` records with severity based on % difference
7. Update `cross_source_consistency` to INCONSISTENT on conflicting extractions

**Severity thresholds** (financial fields):

- **Critical**: >20% difference
- **High**: 10-20% difference
- **Medium**: 5-10% difference (or non-financial fields)
- **Low**: Non-financial fields with <20% difference

### 6. EBITDA Bridge Underwriter (`src/engine/bridge.py`)

Parameterized financial model. Deterministic math. AI is upstream only (extraction).

**Calculations**:

- `fee_compression = (current - target fee) * volume * 12 * multiplier`
- `settlement_reduction = daily_float * days_saved * capital_rate * multiplier`
- `fx_spread_savings = (current - target spread) * cross_border_vol * 12 * multiplier`
- `manual_close_reduction = fte * cost * automation_pct * multiplier`
- `working_capital_release = daily_float * days_saved * multiplier`
- `total_ebitda_impact = sum of all components`

**Scenario multipliers**: base=1.0, downside=0.5, partial_adoption=0.7

Every output links to supporting extractions via `bridge_scenario_evidence` join table with `assumption_field`.

### 7. Job Queue (`src/jobs/`)

Celery + Redis for async processing. Three queues: `parsing`, `extraction`, `default`.

**Job types and chaining**:

- `parse_document`: PDF -> chunks. On completion, creates and dispatches `extract_document` job.
- `extract_document`: chunks -> extractions. On completion, creates and dispatches `recompute_scorecard` + `run_contradictions` jobs.
- `recompute_scorecard`: recalculate scores after new extractions.
- `run_contradictions`: detect mismatches for a company.
- `run_bridge`: compute EBITDA bridge scenario. Not auto-chained; triggered by API. Cannot be retried (must re-submit).

All jobs tracked in `jobs` table with status, attempts, parent_job_id for chaining, and error messages. Max 3 retries with 60s countdown.

---

## API Endpoints (v1)

### Companies

- `POST /api/v1/companies` -- Create a target company
- `GET /api/v1/companies` -- List companies (cursor pagination)
- `GET /api/v1/companies/{id}` -- Company detail
- `PATCH /api/v1/companies/{id}` -- Update company

### Documents

- `POST /api/v1/companies/{id}/documents` -- Upload PDF (streaming, returns job ID)
- `GET /api/v1/companies/{id}/documents` -- List documents (cursor pagination)
- `GET /api/v1/documents/{id}/chunks` -- List chunks for a document (cursor pagination)

### Extractions

- `GET /api/v1/companies/{id}/extractions` -- List extractions (filterable by kind, field_name, validation_status)
- `POST /api/v1/extractions/{id}/review` -- Submit analyst review (approve/override/reject, updates validation_status)

### Screener

- `GET /api/v1/screener/rankings` -- Ranked scorecard across all companies (latest run per company)
- `GET /api/v1/companies/{id}/scorecard` -- Detailed scorecard with per-criterion results

### Contradictions

- `GET /api/v1/companies/{id}/contradictions` -- List contradictions (filterable by severity, review_status)
- `POST /api/v1/contradictions/{id}/review` -- Submit review (confirm/dismiss/resolve)

### Bridge

- `POST /api/v1/companies/{id}/bridge` -- Run bridge scenario (async via Celery)
- `GET /api/v1/companies/{id}/bridge/scenarios` -- List all scenarios
- `POST /api/v1/bridge/{id}/review` -- Submit bridge review

### Jobs

- `GET /api/v1/jobs` -- List jobs (filterable by type, status)
- `GET /api/v1/jobs/{id}` -- Job detail
- `POST /api/v1/jobs/{id}/retry` -- Retry failed job (bridge jobs return 400)

---

## Environment Variables

```env
# Database
DATABASE_URL=postgresql+asyncpg://inversion:inversion@localhost:5432/inversion_engine
DATABASE_URL_SYNC=postgresql+psycopg2://inversion:inversion@localhost:5432/inversion_engine

# Object Storage
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=inversion-documents
MINIO_USE_SSL=false

# LLM
ANTHROPIC_API_KEY=sk-ant-...
LLM_PROVIDER=claude
EXTRACTION_MODEL=claude-sonnet-4-20250514

# Job Queue
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# App
LOG_LEVEL=INFO
ENVIRONMENT=development
```

---

## Docker Compose Services

```yaml
services:
  api: # FastAPI application (port 8000)
  worker: # Celery worker (parsing, extraction, default queues)
  postgres: # PostgreSQL 16
  redis: # Redis (Celery broker)
  minio: # MinIO (object storage, dev only)
  minio-init: # Creates inversion-documents bucket
```

---

## Key Design Principles

1. **Every LLM output is auditable.** Extractions point to chunks. Chunks point to documents. Documents point to files in object storage. Full provenance chain.
2. **Claims and facts are separate.** Every extraction is tagged as fact, claim, derived, or assumption. Contradiction detection depends on this distinction.
3. **Scoring is deterministic.** The screener and bridge use extracted data as inputs but do not call an LLM. Reproducible, testable, explainable.
4. **Analysts review and override.** Extractions, contradictions, and bridge assumptions all have review state. The system surfaces evidence; humans make decisions.
5. **Evidence uses join tables.** No UUID arrays. Scorecard evidence, bridge evidence, and contradiction links are all proper many-to-many relationships.
6. **Processing is async.** Document ingestion, extraction, and engine recomputation run as Celery jobs. Uploads never block. Failed jobs are retryable.
7. **Model-agnostic extraction.** One interface, multiple implementations. Swap LLMs without touching business logic.
8. **Sync extraction interface.** `BaseExtractor.extract()` is sync because Celery tasks are the primary consumer. FastAPI endpoints only read results.
9. **Narrow scope.** Three engine modules, one database, one API. No agents, no chatbots, no portfolio-wide platform.
