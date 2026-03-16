# Inversion Thesis Engine - Project Spec v2

## What This Is

A proprietary evidence system for Inversion Capital that improves target selection, surfaces diligence contradictions, and underwrites payment-infrastructure value creation with auditable EBITDA bridges.

This is NOT a chatbot, not a generic AI platform, not a memo writer. It is a structured data pipeline with an LLM-powered extraction layer and deterministic scoring on top.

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
| LLM Extraction   | Model-agnostic service layer             | Claude API default, swappable to GPT-4 or local                     |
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
├── PROJECT_SPEC.md
├── README.md
├── pyproject.toml
├── alembic/
│   └── versions/
├── docker-compose.yml
├── Dockerfile
├── src/
│   ├── __init__.py
│   ├── main.py                         # FastAPI app entrypoint
│   ├── config.py                       # Settings via pydantic-settings
│   ├── database.py                     # Async engine, session factory
│   │
│   ├── models/                         # SQLAlchemy ORM models
│   │   ├── __init__.py
│   │   ├── company.py                  # Target company metadata
│   │   ├── document.py                 # Document metadata + storage refs
│   │   ├── chunk.py                    # Page-level document chunks
│   │   ├── extraction.py              # Extracted metrics (fact/claim/derived/assumption)
│   │   ├── extraction_review.py       # Analyst review state for extractions
│   │   ├── scorecard.py               # Scorecard runs + per-criterion results
│   │   ├── scorecard_evidence.py      # Join table: scorecard <-> extractions
│   │   ├── contradiction.py           # Detected mismatches with evidence
│   │   ├── bridge.py                  # EBITDA bridge scenarios
│   │   ├── bridge_evidence.py         # Join table: bridge <-> extractions
│   │   └── job.py                     # Async job tracking
│   │
│   ├── storage/                        # Object storage layer
│   │   ├── __init__.py
│   │   ├── base.py                     # Abstract storage interface
│   │   ├── minio_storage.py            # MinIO implementation
│   │   └── s3_storage.py              # S3 implementation (prod)
│   │
│   ├── ingestion/                      # Document ingestion pipeline
│   │   ├── __init__.py
│   │   ├── pdf_parser.py              # PyMuPDF (primary) + pdfplumber (tables)
│   │   ├── chunker.py                 # Page segmentation, chunk typing
│   │   ├── table_extractor.py         # Structured table parsing via pdfplumber
│   │   └── document_processor.py      # Orchestrates upload -> store -> parse -> chunk
│   │
│   ├── extraction/                     # LLM-powered structured extraction
│   │   ├── __init__.py
│   │   ├── base.py                     # Abstract extraction interface
│   │   ├── claude_extractor.py         # Claude API implementation
│   │   ├── openai_extractor.py         # GPT-4 implementation (swap-in)
│   │   ├── schemas.py                 # Pydantic schemas for extraction targets
│   │   └── prompts.py                 # Extraction prompt templates
│   │
│   ├── engine/                         # Core thesis engine logic
│   │   ├── __init__.py
│   │   ├── screener.py                # Thesis-fit scoring (deterministic)
│   │   ├── contradiction.py           # Cross-document mismatch detection
│   │   └── bridge.py                  # EBITDA bridge calculator
│   │
│   ├── jobs/                           # Celery task definitions
│   │   ├── __init__.py
│   │   ├── celery_app.py             # Celery configuration
│   │   ├── parse_tasks.py            # parse_document, chunk_document
│   │   ├── extraction_tasks.py       # extract_document, extract_chunk
│   │   └── engine_tasks.py           # recompute_scorecard, run_contradictions, run_bridge
│   │
│   ├── api/                            # FastAPI route handlers
│   │   ├── __init__.py
│   │   ├── companies.py               # CRUD for target companies
│   │   ├── documents.py               # Upload, process, status
│   │   ├── extractions.py            # View extractions, submit reviews
│   │   ├── screener.py               # Scorecard endpoints
│   │   ├── contradictions.py         # Contradiction query/detail/resolve
│   │   ├── bridge.py                 # EBITDA bridge run/compare
│   │   └── jobs.py                   # Job status, retry
│   │
│   └── utils/
│       ├── __init__.py
│       ├── audit.py                   # Audit trail helpers
│       └── logging.py                # Structured logging setup
│
├── tests/
│   ├── conftest.py
│   ├── test_ingestion/
│   ├── test_extraction/
│   ├── test_engine/
│   └── test_api/
│
└── scripts/
    ├── seed_sample_data.py            # Load sample documents for dev
    └── run_backtest.py                # Run engine on historical deal
```

---

## Data Model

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
| reviewed_by    | VARCHAR   | Analyst name/ID                    |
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
| score       | FLOAT     | Normalized 0-1                |
| weight      | FLOAT     | Criterion weight used         |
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
| queued_at     | TIMESTAMP |                                                                                           |
| started_at    | TIMESTAMP |                                                                                           |
| completed_at  | TIMESTAMP |                                                                                           |

---

## Module Details

### 1. Object Storage (`src/storage/`)

Abstract interface for file storage. MinIO in development, S3 in production.

```python
class BaseStorage(ABC):
    @abstractmethod
    async def upload(self, key: str, data: bytes, content_type: str) -> str:
        """Upload file, return storage URI."""
        pass

    @abstractmethod
    async def download(self, key: str) -> bytes:
        """Download file by key."""
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        pass
```

Key format: `{company_id}/{document_id}/{version}/{filename}`

### 2. Document Ingestion (`src/ingestion/`)

Accepts PDF uploads, stores in object storage, extracts text and tables into chunks.

- **PyMuPDF**: Primary parser. Use for general text extraction, page handling, and speed. Handles most CIMs, call notes, and contracts well.
- **pdfplumber**: Secondary parser. Invoke selectively for bank statements, processor reports, and any document where table structure matters. Better at preserving table layouts.
- **Chunker**: Segments parsed output into typed chunks (text, table, header, footnote). Each chunk knows its page number, character offsets, and type. Tables get both `chunk_text` (flattened) and `table_json` (structured).
- All processing runs as async Celery jobs. Upload returns immediately with a job ID.

### 3. LLM Extraction Service (`src/extraction/`)

Model-agnostic structured extraction. Feed a chunk + a Pydantic schema, get back typed JSON.

**Key design principle**: Every extraction points to its source chunk via `chunk_id`. The chunk contains the text. The extraction contains the structured output. Provenance is always traceable.

**Extraction kinds** (tagged on every extraction):

- `fact`: observed data from documents (e.g. "Processor fee was 2.9% on page 7")
- `claim`: management assertions (e.g. "Management says fees are below 2%")
- `derived`: computed from other extractions (e.g. "Weighted average effective fee = 2.67%")
- `assumption`: model inputs for bridge scenarios (e.g. "Target fee compression = 40 bps")

This split is critical for the contradiction engine. Claims get compared against facts. Derived metrics get compared against both.

**Extraction schemas** (defined in `schemas.py`):

- `CompanyFinancials`: revenue, EBITDA, margins, growth rate, customer count
- `ProcessorProfile`: processor name, monthly volume, fee rates, settlement terms, contract duration
- `PaymentFlowProfile`: corridors, FX exposure, cross-border percentage, settlement lag
- `ERPProfile`: system name, version, integration capabilities, data export readiness
- `ManagementClaims`: stated metrics, projections, strategic assertions

**Interface** (`base.py`):

```python
class BaseExtractor(ABC):
    @abstractmethod
    async def extract(
        self, chunk_text: str, schema: Type[BaseModel], extraction_kind: str
    ) -> ExtractionResult:
        """Extract structured data from chunk according to schema."""
        pass
```

### 4. Thesis-Fit Screener (`src/engine/screener.py`)

Deterministic scoring. No LLM in the loop.

**Scoring criteria**:

| Criterion                     | Description                                           | Weight |
| ----------------------------- | ----------------------------------------------------- | ------ |
| finance_cost_intensity        | Payment/finance costs as % of revenue                 | 0.20   |
| cross_border_exposure         | % of revenue from cross-border transactions           | 0.15   |
| processor_concentration       | Dependency on single processor (risk + renegotiation) | 0.10   |
| settlement_lag                | Average days to settlement vs. industry benchmark     | 0.15   |
| reconciliation_burden         | Manual reconciliation FTE or hours/month              | 0.15   |
| erp_data_readiness            | How easily data can be extracted and integrated       | 0.10   |
| management_change_willingness | Separate qualitative flag, not scored 0-1             | N/A    |

`management_change_willingness` is tracked as a separate boolean/enum flag on the company, not scored on the same 0-1 scale as quantitative criteria. It surfaces in the scorecard as a qualifier (e.g. "High thesis fit, but low management willingness") rather than being blended into the composite score.

Weights are configurable. Stored as a snapshot in `scorecard_runs.weights_used` so historical scores remain reproducible.

Each criterion result links to supporting extractions via `scorecard_evidence` join table.

### 5. Contradiction Engine (`src/engine/contradiction.py`)

Compares claims against facts. Uses `extraction_kind` to know which is which.

**Contradiction types to detect**:

- **Volume mismatch**: claim says "$X/month" but fact from bank/processor shows different
- **Fee discrepancy**: claimed fee rates vs. actual fee line items
- **Term conflict**: contract terms (fact) vs. management description (claim)
- **Growth inconsistency**: claimed growth rate vs. calculated from historical facts
- **Customer count mismatch**: claimed numbers vs. billing/processor evidence

**Implementation approach**:

1. Group extractions by company, field type, and extraction_kind
2. Pair claims with facts for the same field
3. Numeric fields: flag when claim vs. fact differ by configurable threshold
4. Categorical/text fields: LLM comparison for semantic contradictions
5. Every contradiction links to the claim extraction and the evidence extraction

**Severity scoring**:

- **Critical**: Material financial metrics differ by >20%
- **High**: Financial metrics differ by 10-20%, or contract terms contradicted
- **Medium**: Non-financial metrics or qualitative claims contradicted
- **Low**: Minor discrepancies, rounding, ambiguous wording

Contradictions have their own `review_status`. Analysts can confirm, dismiss, or resolve with notes.

### 6. EBITDA Bridge Underwriter (`src/engine/bridge.py`)

Parameterized financial model. Deterministic math. AI is upstream only (extraction).

**Inputs** (per scenario):

- Current processor fee rates and volume
- Target fee rates after renegotiation or rail migration
- Current settlement days and target settlement days
- Current FX spreads and target spreads
- Manual reconciliation FTE and automation potential
- Working capital tied up in settlement float

**Outputs** (per scenario):

- Fee compression savings (annualized)
- Settlement time reduction (days and working capital impact)
- FX spread improvement (annualized)
- Manual close reduction (FTE savings, annualized)
- Working capital release (one-time)
- Total EBITDA impact

**Scenarios**: base, downside, partial_adoption. Each applies different assumption multipliers.

Every output links to supporting extractions via `bridge_scenario_evidence` join table, with `assumption_field` indicating which bridge input each extraction supports.

Bridge scenarios have `review_status`. Analysts can review, approve, and annotate.

### 7. Job Queue (`src/jobs/`)

Celery + Redis for async processing.

**Job types**:

- `parse_document`: PDF -> chunks
- `extract_document`: chunks -> extractions (runs per-chunk)
- `recompute_scorecard`: recalculate scores after new extractions
- `run_contradictions`: detect mismatches for a company
- `run_bridge`: compute EBITDA bridge scenario

All jobs tracked in `jobs` table with status, attempts, and error messages. Failed jobs can be retried via API.

Document upload triggers `parse_document` automatically. After parsing completes, `extract_document` is queued. After extraction, `recompute_scorecard` and `run_contradictions` are queued.

---

## API Endpoints (v1)

### Companies

- `POST /api/v1/companies` -- Create a target company
- `GET /api/v1/companies` -- List companies (with filters, sorting)
- `GET /api/v1/companies/{id}` -- Company detail with latest scores

### Documents

- `POST /api/v1/companies/{id}/documents` -- Upload PDF (returns job ID)
- `GET /api/v1/companies/{id}/documents` -- List documents
- `GET /api/v1/documents/{id}/chunks` -- List chunks for a document

### Extractions

- `GET /api/v1/companies/{id}/extractions` -- List extractions (filterable by kind, field, status)
- `POST /api/v1/extractions/{id}/review` -- Submit analyst review (approve/override/reject)

### Screener

- `GET /api/v1/screener/rankings` -- Ranked scorecard across all companies
- `GET /api/v1/companies/{id}/scorecard` -- Detailed scorecard with evidence links

### Contradictions

- `GET /api/v1/companies/{id}/contradictions` -- List contradictions (filterable by severity, status)
- `POST /api/v1/contradictions/{id}/review` -- Submit review (confirm/dismiss/resolve)

### Bridge

- `POST /api/v1/companies/{id}/bridge` -- Run bridge scenario
- `GET /api/v1/companies/{id}/bridge/scenarios` -- List all scenarios with evidence
- `POST /api/v1/bridge/{id}/review` -- Submit bridge review

### Jobs

- `GET /api/v1/jobs` -- List jobs (filterable by type, status)
- `GET /api/v1/jobs/{id}` -- Job detail
- `POST /api/v1/jobs/{id}/retry` -- Retry failed job

---

## Build Order

### Week 1: Foundation + Provenance Layer

- Project scaffolding: pyproject.toml, Docker Compose (Postgres + Redis + MinIO + API)
- SQLAlchemy models: companies, documents, document_chunks, jobs
- Alembic initial migration
- Object storage interface + MinIO implementation
- FastAPI app skeleton with health check
- Company CRUD endpoints
- Document upload -> object storage -> job queued

### Week 2: Ingestion + Extraction + Review

- PyMuPDF parser + pdfplumber table extractor
- Chunker: page segmentation, chunk typing, table JSON
- Celery parse_document task: upload -> parse -> chunk (end to end)
- LLM extraction service with Claude implementation
- Extraction schemas: CompanyFinancials, ProcessorProfile, ManagementClaims
- Celery extract_document task: chunks -> tagged extractions (fact/claim/derived)
- Extraction review endpoints
- Streamlit: extraction viewer with review controls

### Week 3: Screener + Contradictions

- Deterministic screener with configurable weights
- Scorecard evidence linking via join table
- Contradiction detection: claims vs facts, threshold rules, severity scoring
- Celery tasks: recompute_scorecard, run_contradictions
- Contradiction review workflow endpoints
- Streamlit: scorecard view, contradiction explorer with review

### Week 4: Bridge + Demo + Backtest

- EBITDA bridge calculator with three scenarios
- Bridge evidence linking via join table
- Bridge review workflow
- Streamlit: bridge scenario comparison, assumption drill-down
- Seed with synthetic sample data
- Historical backtest runner script
- Tests: extraction accuracy, scoring logic, bridge math, contradiction detection

---

## Environment Variables

```env
# Database
DATABASE_URL=postgresql+asyncpg://inversion:inversion@localhost:5432/inversion_engine

# Object Storage
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=inversion-documents
STORAGE_BACKEND=minio  # minio | s3

# LLM
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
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
  api: # FastAPI application
  worker: # Celery worker
  postgres: # PostgreSQL 16
  redis: # Redis (Celery broker)
  minio: # MinIO (object storage, dev only)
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
8. **Narrow scope.** Three engine modules, one database, one API. No agents, no chatbots, no portfolio-wide platform.
