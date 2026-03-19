# Setup

## Prerequisites

- Python 3.12+
- Docker + Docker Compose
- An Anthropic API key (for LLM extraction)

## Quick Start

```bash
# Clone and install
git clone <repo-url>
cd inversion-research
uv sync --all-extras

# Copy environment config
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# Start infrastructure
docker compose up -d

# Create database tables
uv run python -c "
from src.database import sync_engine
from src.models import Base
Base.metadata.create_all(sync_engine)
"

# Run the API
uv run uvicorn src.main:app --reload --port 8000

# Run tests
uv run pytest tests/ -v
```

## Environment Variables

```env
# Database
DATABASE_URL=postgresql+asyncpg://inversion:inversion@localhost:5432/inversion_engine
DATABASE_URL_SYNC=postgresql+psycopg2://inversion:inversion@localhost:5432/inversion_engine

# Object Storage (MinIO)
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=inversion-documents
MINIO_USE_SSL=false

# LLM
ANTHROPIC_API_KEY=sk-ant-...
EXTRACTION_MODEL=claude-sonnet-4-6

# Job Queue
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1

# App
LOG_LEVEL=INFO
ENVIRONMENT=development
```

## Docker Services

```yaml
services:
  api:        # FastAPI (port 8000)
  worker:     # Celery worker (parsing, extraction, default queues)
  postgres:   # PostgreSQL 16 (port 5432)
  redis:      # Redis (port 6379)
  minio:      # MinIO object storage (port 9000, console 9001)
  minio-init: # Creates the inversion-documents bucket
```

## Testing

```bash
# Run all 107 tests
uv run pytest tests/ -v

# Run by module
uv run pytest tests/test_engine/ -v         # scoring, contradictions, bridge math
uv run pytest tests/test_ingestion/ -v      # PDF parsing, chunking
uv run pytest tests/test_extraction/ -v     # LLM extraction (mocked Claude)
uv run pytest tests/test_api/ -v            # API endpoints
uv run pytest tests/test_jobs/ -v           # job chaining, idempotency

# Lint
uv run ruff check src/ tests/
```

## Usage Examples

```bash
# Create a company
curl -X POST http://localhost:8000/api/v1/companies \
  -H "Content-Type: application/json" \
  -d '{"name": "Acme Payments", "sector": "Payment Infrastructure"}'

# Upload a document (triggers parse -> extract -> scorecard + contradictions)
curl -X POST http://localhost:8000/api/v1/companies/{ID}/documents \
  -F "file=@document.pdf" -F "doc_type=cim"

# Check job progress
curl http://localhost:8000/api/v1/jobs

# View extractions
curl http://localhost:8000/api/v1/companies/{ID}/extractions

# View scorecard
curl http://localhost:8000/api/v1/companies/{ID}/scorecard

# View contradictions
curl http://localhost:8000/api/v1/companies/{ID}/contradictions

# Run an EBITDA bridge scenario
curl -X POST http://localhost:8000/api/v1/companies/{ID}/bridge \
  -H "Content-Type: application/json" \
  -d '{"scenario_name": "base", "assumptions": {
    "current_fee_rate": "0.029",
    "target_fee_rate": "0.019",
    "monthly_volume": "10000000"
  }}'

# Company rankings
curl http://localhost:8000/api/v1/screener/rankings
```
