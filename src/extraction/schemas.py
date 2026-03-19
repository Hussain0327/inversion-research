"""Pydantic schemas for structured data extraction."""

from pydantic import BaseModel

from src.models.enums import DocType, ExtractionKind


class CompanyFinancials(BaseModel):
    annual_revenue: float | None = None
    ebitda: float | None = None
    ebitda_margin: float | None = None
    revenue_growth_rate: float | None = None
    customer_count: int | None = None
    monthly_processing_volume: float | None = None


class ProcessorProfile(BaseModel):
    processor_name: str | None = None
    monthly_volume: float | None = None
    effective_fee_rate: float | None = None
    interchange_rate: float | None = None
    settlement_days: float | None = None
    contract_duration_months: int | None = None


class PaymentFlowProfile(BaseModel):
    cross_border_percentage: float | None = None
    cross_border_volume: float | None = None
    fx_spread_current: float | None = None
    settlement_lag_days: float | None = None
    daily_settlement_float: float | None = None


class ERPProfile(BaseModel):
    erp_system_name: str | None = None
    erp_version: str | None = None
    integration_api_available: bool | None = None
    data_export_readiness: str | None = None


class ManagementClaims(BaseModel):
    stated_revenue: float | None = None
    stated_ebitda: float | None = None
    stated_growth_rate: float | None = None
    stated_fee_rate: float | None = None
    stated_customer_count: int | None = None
    stated_processing_volume: float | None = None
    strategic_assertions: str | None = None


# Mapping: doc_type -> list of (schema, extraction_kind) to apply
DOC_TYPE_SCHEMAS: dict[DocType, list[tuple[type[BaseModel], ExtractionKind]]] = {
    DocType.CIM: [
        (CompanyFinancials, ExtractionKind.FACT),
        (ManagementClaims, ExtractionKind.CLAIM),
    ],
    DocType.FINANCIAL_STATEMENT: [
        (CompanyFinancials, ExtractionKind.FACT),
    ],
    DocType.BANK_STATEMENT: [
        (CompanyFinancials, ExtractionKind.FACT),
        (PaymentFlowProfile, ExtractionKind.FACT),
    ],
    DocType.PROCESSOR_REPORT: [
        (ProcessorProfile, ExtractionKind.FACT),
        (PaymentFlowProfile, ExtractionKind.FACT),
    ],
    DocType.CONTRACT: [
        (ProcessorProfile, ExtractionKind.FACT),
    ],
    DocType.CALL_NOTES: [
        (ManagementClaims, ExtractionKind.CLAIM),
        (ERPProfile, ExtractionKind.CLAIM),
    ],
    DocType.OTHER: [
        (CompanyFinancials, ExtractionKind.FACT),
        (ManagementClaims, ExtractionKind.CLAIM),
    ],
}


# Canonical field names for cross-module consistency
# Maps schema field names to contradiction-detection field categories
FIELD_CONTRADICTION_TYPE: dict[str, str] = {
    "annual_revenue": "volume_mismatch",
    "monthly_processing_volume": "volume_mismatch",
    "monthly_volume": "volume_mismatch",
    "cross_border_volume": "volume_mismatch",
    "stated_revenue": "volume_mismatch",
    "stated_processing_volume": "volume_mismatch",
    "effective_fee_rate": "fee_discrepancy",
    "interchange_rate": "fee_discrepancy",
    "fx_spread_current": "fee_discrepancy",
    "stated_fee_rate": "fee_discrepancy",
    "contract_duration_months": "term_conflict",
    "settlement_days": "term_conflict",
    "settlement_lag_days": "term_conflict",
    "revenue_growth_rate": "growth_inconsistency",
    "stated_growth_rate": "growth_inconsistency",
    "customer_count": "customer_count_mismatch",
    "stated_customer_count": "customer_count_mismatch",
}

# Pairs of fields that should be compared for contradictions
# (claim_field, fact_field) — fields that represent the same metric
COMPARABLE_FIELDS: list[tuple[str, str]] = [
    ("stated_revenue", "annual_revenue"),
    ("stated_ebitda", "ebitda"),
    ("stated_growth_rate", "revenue_growth_rate"),
    ("stated_fee_rate", "effective_fee_rate"),
    ("stated_customer_count", "customer_count"),
    ("stated_processing_volume", "monthly_processing_volume"),
    ("stated_processing_volume", "monthly_volume"),
]
