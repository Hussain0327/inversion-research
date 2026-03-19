# Data Model

13 tables across 2 migrations.

## Core Tables

### companies

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| name | VARCHAR | Target company name |
| sector | VARCHAR | Industry/vertical |
| revenue_estimate | DECIMAL | Reported or estimated annual revenue |
| ebitda_estimate | DECIMAL | Reported or estimated EBITDA |
| status | ENUM | screening / diligence / passed / rejected |
| notes | TEXT | |
| created_at | TIMESTAMP | |
| updated_at | TIMESTAMP | |

### documents

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| company_id | UUID (FK) | Links to companies |
| doc_type | ENUM | cim / financial_statement / bank_statement / processor_report / contract / call_notes / other |
| filename | VARCHAR | Original filename |
| storage_uri | VARCHAR | Path in object storage (MinIO/S3) |
| checksum | VARCHAR | SHA-256 hash for dedup and integrity |
| file_size_bytes | BIGINT | |
| processing_status | ENUM | pending / parsing / parsed / extracting / extracted / failed |
| uploaded_at | TIMESTAMP | |

No `raw_text` column. Full text lives in chunks. Raw file lives in object storage.

### document_chunks

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| document_id | UUID (FK) | Parent document |
| page_number | INT | Source page |
| chunk_index | INT | Order within page |
| chunk_text | TEXT | Extracted text content |
| chunk_type | ENUM | text / table / header / ocr / footnote |
| char_start | INT | Start offset in full document text |
| char_end | INT | End offset in full document text |
| table_json | JSONB | Structured table data (nullable) |

### extractions

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| chunk_id | UUID (FK) | Source chunk (provenance link) |
| company_id | UUID (FK) | Target company |
| field_name | VARCHAR | e.g. "monthly_processing_volume" |
| field_value | JSONB | Extracted value (flexible type) |
| extraction_kind | ENUM | fact / claim / derived / assumption |
| extraction_method | VARCHAR | e.g. "claude-sonnet-4-6-schema-v1" |
| validation_status | ENUM | pending / validated / flagged / rejected |
| cross_source_consistency | ENUM | unchecked / consistent / inconsistent |
| confidence | FLOAT | Model-reported confidence (0.0-1.0) |
| review_required | BOOLEAN | True if auto-flagged for human review |

### extraction_reviews

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| extraction_id | UUID (FK) | The extraction being reviewed |
| review_status | ENUM | approved / overridden / rejected |
| approved_value | JSONB | Analyst-corrected value (nullable) |
| reviewed_by | UUID (FK) | Links to users |
| review_notes | TEXT | |

## Scoring Tables

### scorecard_runs

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| company_id | UUID (FK) | |
| overall_score | FLOAT | Weighted composite |
| weights_used | JSONB | Snapshot of weights at computation time |
| computed_at | TIMESTAMP | |

### scorecard_results

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| run_id | UUID (FK) | Links to scorecard_runs |
| criterion | VARCHAR | e.g. "finance_cost_intensity" |
| score | FLOAT | Normalized 0-1 (nullable) |
| weight | FLOAT | Effective weight used |

### scorecard_evidence

Join table linking scorecard_results to extractions.

## Contradiction Tables

### contradictions

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| company_id | UUID (FK) | |
| claim_extraction_id | UUID (FK) | The claim being contradicted |
| evidence_extraction_id | UUID (FK) | The contradicting evidence |
| contradiction_type | VARCHAR | volume_mismatch / fee_discrepancy / term_conflict / growth_inconsistency / customer_count_mismatch / other |
| severity | ENUM | low / medium / high / critical |
| description | TEXT | Human-readable explanation |
| review_status | ENUM | pending / confirmed / dismissed / resolved |

## Bridge Tables

### bridge_scenarios

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| company_id | UUID (FK) | |
| scenario_name | VARCHAR | base / downside / partial_adoption |
| assumptions | JSONB | All input parameters |
| fee_compression | DECIMAL | Projected savings |
| settlement_reduction | DECIMAL | |
| fx_spread_savings | DECIMAL | |
| manual_close_reduction | DECIMAL | |
| working_capital_release | DECIMAL | |
| total_ebitda_impact | DECIMAL | Net projected EBITDA uplift |
| review_status | ENUM | draft / reviewed / approved |

### bridge_scenario_evidence

Join table linking bridge_scenarios to extractions with `assumption_field`.

## Job Tracking

### jobs

| Column | Type | Notes |
|--------|------|-------|
| id | UUID (PK) | |
| job_type | ENUM | parse_document / extract_document / recompute_scorecard / run_contradictions / run_bridge |
| target_id | UUID | ID of the entity being processed |
| status | ENUM | queued / running / completed / failed / retrying |
| attempts | INT | |
| parent_job_id | UUID (FK) | Links to parent job for chaining |
