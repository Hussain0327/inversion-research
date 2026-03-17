from src.extraction.schemas import (
    COMPARABLE_FIELDS,
    DOC_TYPE_SCHEMAS,
    FIELD_CONTRADICTION_TYPE,
    CompanyFinancials,
    ManagementClaims,
    ProcessorProfile,
)
from src.models.enums import DocType, ExtractionKind


class TestExtractionSchemas:
    def test_company_financials_all_optional(self):
        data = CompanyFinancials()
        assert data.annual_revenue is None
        assert data.ebitda is None

    def test_company_financials_partial(self):
        data = CompanyFinancials(annual_revenue=10_000_000, ebitda_margin=0.15)
        assert data.annual_revenue == 10_000_000
        assert data.ebitda_margin == 0.15
        assert data.customer_count is None

    def test_processor_profile_fields(self):
        data = ProcessorProfile(
            processor_name="Stripe",
            monthly_volume=5_000_000,
            effective_fee_rate=0.029,
        )
        assert data.processor_name == "Stripe"
        assert data.effective_fee_rate == 0.029

    def test_management_claims_fields(self):
        data = ManagementClaims(
            stated_revenue=20_000_000,
            stated_fee_rate=0.02,
        )
        assert data.stated_revenue == 20_000_000

    def test_doc_type_schemas_coverage(self):
        """Every DocType has an entry in DOC_TYPE_SCHEMAS."""
        for doc_type in DocType:
            assert doc_type in DOC_TYPE_SCHEMAS

    def test_doc_type_schemas_kinds(self):
        """CIM should have both fact and claim extraction."""
        cim_schemas = DOC_TYPE_SCHEMAS[DocType.CIM]
        kinds = {kind for _, kind in cim_schemas}
        assert ExtractionKind.FACT in kinds
        assert ExtractionKind.CLAIM in kinds

    def test_comparable_fields_has_entries(self):
        assert len(COMPARABLE_FIELDS) > 0
        for claim_field, fact_field in COMPARABLE_FIELDS:
            assert isinstance(claim_field, str)
            assert isinstance(fact_field, str)

    def test_field_contradiction_type_mapping(self):
        assert FIELD_CONTRADICTION_TYPE["annual_revenue"] == "volume_mismatch"
        assert FIELD_CONTRADICTION_TYPE["effective_fee_rate"] == "fee_discrepancy"
        assert FIELD_CONTRADICTION_TYPE["customer_count"] == "customer_count_mismatch"
