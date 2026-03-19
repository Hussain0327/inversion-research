import enum


class UserRole(enum.StrEnum):
    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class CompanyStatus(enum.StrEnum):
    SCREENING = "screening"
    DILIGENCE = "diligence"
    PASSED = "passed"
    REJECTED = "rejected"


class DocType(enum.StrEnum):
    CIM = "cim"
    FINANCIAL_STATEMENT = "financial_statement"
    BANK_STATEMENT = "bank_statement"
    PROCESSOR_REPORT = "processor_report"
    CONTRACT = "contract"
    CALL_NOTES = "call_notes"
    OTHER = "other"


class ProcessingStatus(enum.StrEnum):
    PENDING = "pending"
    PARSING = "parsing"
    PARSED = "parsed"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"


class ChunkType(enum.StrEnum):
    TEXT = "text"
    TABLE = "table"
    HEADER = "header"
    OCR = "ocr"
    FOOTNOTE = "footnote"


class JobType(enum.StrEnum):
    PARSE_DOCUMENT = "parse_document"
    EXTRACT_DOCUMENT = "extract_document"
    RECOMPUTE_SCORECARD = "recompute_scorecard"
    RUN_CONTRADICTIONS = "run_contradictions"
    RUN_BRIDGE = "run_bridge"


class JobStatus(enum.StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


class ExtractionKind(enum.StrEnum):
    FACT = "fact"
    CLAIM = "claim"
    DERIVED = "derived"
    ASSUMPTION = "assumption"


class ValidationStatus(enum.StrEnum):
    PENDING = "pending"
    VALIDATED = "validated"
    FLAGGED = "flagged"
    REJECTED = "rejected"


class ConsistencyStatus(enum.StrEnum):
    UNCHECKED = "unchecked"
    CONSISTENT = "consistent"
    INCONSISTENT = "inconsistent"


class ReviewStatus(enum.StrEnum):
    APPROVED = "approved"
    OVERRIDDEN = "overridden"
    REJECTED = "rejected"


class ContradictionType(enum.StrEnum):
    VOLUME_MISMATCH = "volume_mismatch"
    FEE_DISCREPANCY = "fee_discrepancy"
    TERM_CONFLICT = "term_conflict"
    GROWTH_INCONSISTENCY = "growth_inconsistency"
    CUSTOMER_COUNT_MISMATCH = "customer_count_mismatch"
    OTHER = "other"


class ContradictionSeverity(enum.StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ContradictionReviewStatus(enum.StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"
    RESOLVED = "resolved"


class BridgeReviewStatus(enum.StrEnum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    APPROVED = "approved"


class ScenarioName(enum.StrEnum):
    BASE = "base"
    DOWNSIDE = "downside"
    PARTIAL_ADOPTION = "partial_adoption"


class ChatRole(enum.StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
