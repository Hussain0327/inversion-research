# API Reference

All endpoints are prefixed with `/api/v1`. Pagination uses cursor-based pagination with composite `(timestamp, id)` tiebreakers.

## Companies

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/companies` | Create a target company |
| GET | `/companies` | List companies (cursor pagination) |
| GET | `/companies/{id}` | Company detail |
| PATCH | `/companies/{id}` | Update company |

## Documents

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/companies/{id}/documents` | Upload PDF (streaming, returns job ID) |
| GET | `/companies/{id}/documents` | List documents (cursor pagination) |
| GET | `/documents/{id}/chunks` | List chunks for a document |

## Extractions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/companies/{id}/extractions` | List extractions (filterable by kind, field_name, validation_status) |
| POST | `/extractions/{id}/review` | Submit analyst review (approve/override/reject) |

## Screener

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/screener/rankings` | Ranked scorecard across all companies |
| GET | `/companies/{id}/scorecard` | Detailed scorecard with per-criterion results |

## Contradictions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/companies/{id}/contradictions` | List contradictions (filterable by severity, review_status) |
| POST | `/contradictions/{id}/review` | Submit review (confirm/dismiss/resolve) |

## Bridge

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/companies/{id}/bridge` | Run bridge scenario (async via Celery) |
| GET | `/companies/{id}/bridge/scenarios` | List all scenarios |
| POST | `/bridge/{id}/review` | Submit bridge review |

## Jobs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/jobs` | List jobs (filterable by type, status) |
| GET | `/jobs/{id}` | Job detail |
| POST | `/jobs/{id}/retry` | Retry failed job (bridge jobs return 400) |
