import json
from unittest.mock import MagicMock

from src.extraction.base import ExtractionResult
from src.extraction.claude_extractor import ClaudeExtractor
from src.extraction.schemas import CompanyFinancials, ProcessorProfile


class TestClaudeExtractor:
    def _make_extractor_with_mock(self, response_text: str) -> ClaudeExtractor:
        """Create a ClaudeExtractor with mocked Anthropic client."""
        extractor = ClaudeExtractor.__new__(ClaudeExtractor)
        extractor._model = "test-model"

        mock_client = MagicMock()
        mock_message = MagicMock()
        mock_content = MagicMock()
        mock_content.text = response_text
        mock_message.content = [mock_content]
        mock_client.messages.create.return_value = mock_message
        extractor._client = mock_client

        return extractor

    def test_extract_company_financials(self):
        response = json.dumps({
            "annual_revenue": 10000000,
            "ebitda": 1500000,
            "ebitda_margin": 0.15,
            "revenue_growth_rate": None,
            "customer_count": None,
            "monthly_processing_volume": None,
        })
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="Revenue was $10M and EBITDA was $1.5M.",
            schema=CompanyFinancials,
            extraction_kind="fact",
        )

        assert len(results) == 3
        field_names = {r.field_name for r in results}
        assert "annual_revenue" in field_names
        assert "ebitda" in field_names
        assert "ebitda_margin" in field_names

    def test_extract_with_markdown_code_fence(self):
        inner = json.dumps({
            "processor_name": "Stripe",
            "monthly_volume": 5000000,
            "effective_fee_rate": 0.029,
            "interchange_rate": None,
            "settlement_days": None,
            "contract_duration_months": None,
        })
        response = f"```json\n{inner}\n```"
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="Stripe processes $5M/month at 2.9%.",
            schema=ProcessorProfile,
            extraction_kind="fact",
        )

        assert len(results) == 3
        fee_result = next(
            r for r in results if r.field_name == "effective_fee_rate"
        )
        assert fee_result.field_value == 0.029

    def test_extract_with_indented_code_fence(self):
        inner = json.dumps({
            "processor_name": "Stripe",
            "monthly_volume": 5000000,
            "effective_fee_rate": 0.029,
            "interchange_rate": None,
            "settlement_days": None,
            "contract_duration_months": None,
        })
        extractor = self._make_extractor_with_mock(f"```json\n  {inner}\n```")

        results = extractor.extract(
            chunk_text="Stripe processes $5M/month at 2.9%.",
            schema=ProcessorProfile,
            extraction_kind="fact",
        )

        assert len(results) == 3

    def test_extract_with_leading_whitespace_fence(self):
        data = {
            "annual_revenue": 1000000,
            "ebitda": None,
            "ebitda_margin": None,
            "revenue_growth_rate": None,
            "customer_count": None,
            "monthly_processing_volume": None,
        }
        response = f"   ```json\n{json.dumps(data)}\n```"
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="Revenue was $1M.",
            schema=CompanyFinancials,
            extraction_kind="fact",
        )

        assert len(results) == 1

    def test_extract_with_confidence_wrapper(self):
        response = json.dumps({
            "data": {
                "annual_revenue": 10000000,
                "ebitda": None,
                "ebitda_margin": 0.15,
                "revenue_growth_rate": None,
                "customer_count": None,
                "monthly_processing_volume": None,
            },
            "confidence": {
                "annual_revenue": 0.9,
                "ebitda_margin": 0.7,
            },
        })
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="Revenue was $10M and EBITDA margin was 15%.",
            schema=CompanyFinancials,
            extraction_kind="fact",
        )

        confidence_by_field = {r.field_name: r.confidence for r in results}
        assert confidence_by_field["annual_revenue"] == 0.9
        assert confidence_by_field["ebitda_margin"] == 0.7

    def test_extract_invalid_json_returns_empty(self):
        extractor = self._make_extractor_with_mock("This is not JSON at all")

        results = extractor.extract(
            chunk_text="Some text",
            schema=CompanyFinancials,
            extraction_kind="fact",
        )

        assert results == []

    def test_extract_all_null_returns_empty(self):
        response = json.dumps({
            "annual_revenue": None,
            "ebitda": None,
            "ebitda_margin": None,
            "revenue_growth_rate": None,
            "customer_count": None,
            "monthly_processing_volume": None,
        })
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="No financial data here.",
            schema=CompanyFinancials,
            extraction_kind="fact",
        )

        assert results == []

    def test_extract_result_structure(self):
        response = json.dumps({
            "processor_name": "Adyen",
            "monthly_volume": None,
            "effective_fee_rate": None,
            "interchange_rate": None,
            "settlement_days": 3.0,
            "contract_duration_months": None,
        })
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="Adyen settles in 3 days.",
            schema=ProcessorProfile,
            extraction_kind="fact",
        )

        assert len(results) == 2
        for r in results:
            assert isinstance(r, ExtractionResult)
            assert r.extraction_kind == "fact"

    def test_extract_backward_compat_plain_json(self):
        response = json.dumps({
            "annual_revenue": 10000000,
            "ebitda": None,
            "ebitda_margin": 0.2,
            "revenue_growth_rate": None,
            "customer_count": None,
            "monthly_processing_volume": None,
        })
        extractor = self._make_extractor_with_mock(response)

        results = extractor.extract(
            chunk_text="Revenue was $10M and margin was 20%.",
            schema=CompanyFinancials,
            extraction_kind="fact",
        )

        assert all(result.confidence is None for result in results)
