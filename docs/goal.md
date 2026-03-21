System 1: Inversion Thesis Engine 

The thesis-fit screener is fundamentally a structured data pipeline. You're ingesting target company documents (CIMs, financials, management decks), extracting key attributes, and scoring them against Inversion's thesis criteria. The stack would be:





FastAPI backend (you already know this well from Atlas Intel)



PostgreSQL for the target/deal data model, storing companies, documents, extracted metrics, and scores



A document ingestion layer: PDF parsing (PyMuPDF or pdfplumber) to extract tables and text from CIMs, bank statements, processor reports



LLM layer (Claude API or GPT-4) for structured extraction, meaning you feed it a document and a schema, it returns JSON with the fields you care about: EBITDA, processor names, fee structures, settlement terms, FX exposure, ERP system, etc.



The scorecard itself is mostly deterministic. Once you have extracted fields, you weight them against Inversion's criteria and output a ranked list with linked evidence

The contradiction engine sits on top of that same extracted data. You're comparing claim vs. evidence across document types. For example, management says "we process $10M monthly through Stripe" but bank statements show $7.2M in deposits. Implementation-wise, this is cross-referencing extracted fields across document categories and flagging mismatches beyond a threshold. The LLM helps with extraction and natural language comparison, but the contradiction logic should be rule-based where possible so it's auditable.

The EBITDA bridge is a financial model, not an AI product. Build it as a parameterized calculator: inputs are current fee rates, settlement days, manual FTE count, FX spreads. Outputs are projected savings under base/downside/partial-adoption scenarios. Python with a clean class structure, or even a well-structured spreadsheet engine behind the API. The AI piece is only used upstream to extract the assumptions from source documents.

System 2: Payment-Flow Miner 

This is an ETL pipeline. You're pulling transaction-level data from a portfolio company's payment processors, bank accounts, and ERP, then mapping every flow: corridor, intermediary, fee, FX spread, settlement lag, exception type, manual reconciliation step.





Ingestion adapters per data source (Stripe API, bank CSVs, ERP exports)



A normalized data model in Postgres: transactions, corridors, intermediaries, fee events, reconciliation events



Analytics layer that answers the four questions: where is margin leaking, which flows can be migrated, what should stay on legacy rails, what's the realistic EBITDA impact



A simple dashboard (Streamlit would work for an internal tool, or React if they want something more polished)

What ties it together:

The whole thing is a monorepo with a FastAPI backend, Postgres, an LLM extraction service, and a frontend. You're not building a multi-agent platform. You're building a data pipeline with an LLM-powered extraction layer and deterministic scoring/modeling on top.

The key architectural decision is keeping LLM outputs auditable. Every extraction should store the source document, the exact text chunk, and the extracted value. Every contradiction should link back to both sides of the mismatch. Santiago will care about this because "AI said so" is not an investment thesis.