# Engine Modules

## Extraction Pipeline

Model-agnostic structured extraction. Feed a chunk + a Pydantic schema, get back typed JSON.

**Sync interface** — `BaseExtractor.extract()` is sync because Celery tasks are the primary consumer.

### Extraction Kinds

Every extraction is tagged with a kind that determines how it's used downstream:

- **fact** — observed data from documents (e.g. "Processor fee was 2.9% on page 7")
- **claim** — management assertions (e.g. "Management says fees are below 2%")
- **derived** — computed from other extractions
- **assumption** — model inputs for bridge scenarios

This split is critical for the contradiction engine. Claims get compared against facts.

### Schemas

- `CompanyFinancials` — revenue, EBITDA, margins, growth rate, customer count, processing volume
- `ProcessorProfile` — processor name, volume, fee rates, settlement terms, contract duration
- `PaymentFlowProfile` — cross-border %, FX exposure, settlement lag
- `ERPProfile` — system name, version, integration API, data export readiness
- `ManagementClaims` — stated revenue/EBITDA/growth/fees/customers, strategic assertions

### Doc-Type Mapping

Each document type maps to specific (schema, extraction_kind) pairs. CIMs produce both `CompanyFinancials` (fact) and `ManagementClaims` (claim). Processor reports produce `ProcessorProfile` (fact) and `PaymentFlowProfile` (fact).

---

## Thesis-Fit Screener

Deterministic scoring. No LLM in the loop.

### Criteria

| Criterion | Description | Weight |
|-----------|-------------|--------|
| finance_cost_intensity | Fee rate normalized (0%=0, 5%+=1.0) | 0.20 |
| cross_border_exposure | Cross-border % normalized (0%=0, 50%+=1.0) | 0.15 |
| processor_concentration | 1/count of distinct processors | 0.10 |
| settlement_lag | Settlement days normalized (0=0, 7+=1.0) | 0.15 |
| reconciliation_burden | Inverse of data export readiness | 0.15 |
| erp_data_readiness | Based on API availability and ERP info | 0.10 |

Criteria with no extraction data get `score=None` and their weights are redistributed. Weight snapshots are stored for reproducibility.

---

## Contradiction Engine

Compares claims against facts using `extraction_kind` to distinguish them.

### Algorithm

1. Load all extractions for a company
2. Index by field_name and extraction_kind
3. For each comparable field pair, compare claim values against fact values
4. Detect fact-vs-fact contradictions from different sources
5. Numeric comparison with >5% threshold
6. Create Contradiction records with severity based on % difference

### Severity Thresholds

- **Critical** — >20% difference on financial fields
- **High** — 10-20% difference
- **Medium** — 5-10% difference (or non-financial)
- **Low** — Non-financial fields with <20% difference

---

## EBITDA Bridge

Parameterized financial model. Deterministic math. AI is upstream only (extraction).

### Components

- `fee_compression = (current - target fee) * volume * 12 * multiplier`
- `settlement_reduction = daily_float * days_saved * capital_rate * multiplier`
- `fx_spread_savings = (current - target spread) * cross_border_vol * 12 * multiplier`
- `manual_close_reduction = fte * cost * automation_pct * multiplier`
- `working_capital_release = daily_float * days_saved * multiplier`

### Scenario Multipliers

| Scenario | Multiplier |
|----------|-----------|
| base | 1.0 |
| downside | 0.5 |
| partial_adoption | 0.7 |

---

## Job Chaining

```
upload PDF
    |
    v
parse_document (queue: parsing)
    |  creates chunks, updates page_count
    v
extract_document (queue: extraction)
    |  calls Claude for each chunk x schema, creates Extraction records
    v
recompute_scorecard + run_contradictions (queue: default)
    |  runs in parallel after extraction completes
    v
done
```

Bridge scenarios are triggered manually via API, not auto-chained.
