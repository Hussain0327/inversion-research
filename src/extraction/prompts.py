SYSTEM_PROMPT = """You are a financial data extraction specialist for a private equity firm.
Your task is to extract structured financial data from document chunks.

Rules:
1. Only extract values explicitly stated in the text. Do not infer or calculate.
2. Return valid JSON matching the provided schema exactly.
3. Use null for any field where data is not present in the text.
4. For monetary values, use raw numbers (e.g., 10000000 not "10M").
5. For percentages, use decimal form (e.g., 0.029 not "2.9%").
6. For rates and margins, use decimal form (e.g., 0.15 for 15%).
7. For each extracted field, also provide a confidence score from 0.0 to 1.0.
"""

USER_PROMPT_TEMPLATE = """Extract the following structured data from this document chunk.

**Extraction type**: {extraction_kind}
- "fact" = observed data directly from documents
- "claim" = management assertions or stated values

**Target schema** (return JSON matching these fields):
{schema_json}

**Document chunk**:
---
{chunk_text}
---

Return ONLY valid JSON with two keys:
- "data": the extracted fields matching the schema
- "confidence": an object mapping field names to floats between 0.0 and 1.0

Use null for missing fields. Confidence may omit fields that are null.
"""

FIELD_HINTS = {
    "annual_revenue": "Use the most recent full-year revenue figure stated in the text.",
    "ebitda": "Use reported EBITDA, adjusted EBITDA, or a clearly equivalent metric only if stated explicitly.",
    "ebitda_margin": "Return EBITDA margin in decimal form, such as 0.15 for 15%.",
    "revenue_growth_rate": "Return the stated growth rate in decimal form.",
    "customer_count": "Use the latest explicitly stated customer or merchant count.",
    "monthly_processing_volume": "Use the monthly processing or payment volume stated in the text.",
    "processor_name": "Return the named processor, acquirer, or payment partner.",
    "monthly_volume": "Use the monthly processor volume for the processor relationship.",
    "effective_fee_rate": "Use the blended fee rate in decimal form, or calculate only if the text explicitly gives the required components.",
    "interchange_rate": "Return interchange as a decimal when it is explicitly stated.",
    "settlement_days": "Look for settlement timing such as T+2 and convert to days.",
    "contract_duration_months": "Use the stated contract term in months.",
    "cross_border_percentage": "Return the cross-border share in decimal form.",
    "cross_border_volume": "Use the explicit cross-border transaction volume.",
    "fx_spread_current": "Return the current FX spread or FX fee in decimal form.",
    "settlement_lag_days": "Use the explicit settlement lag in days.",
    "daily_settlement_float": "Use the daily settlement float balance if stated explicitly.",
    "erp_system_name": "Return the ERP or accounting platform name.",
    "erp_version": "Return the ERP version or edition when stated.",
    "integration_api_available": "Return true or false only when API availability is explicit.",
    "data_export_readiness": "Use the qualitative readiness description from the text.",
    "stated_revenue": "Use management's claimed revenue figure.",
    "stated_ebitda": "Use management's claimed EBITDA figure.",
    "stated_growth_rate": "Use management's claimed growth rate in decimal form.",
    "stated_fee_rate": "Use management's claimed fee rate in decimal form.",
    "stated_customer_count": "Use management's claimed customer count.",
    "stated_processing_volume": "Use management's claimed processing volume.",
    "strategic_assertions": "Summarize the explicit strategic claim in plain text.",
}
