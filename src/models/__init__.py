# Import all models so Alembic's autogenerate can detect them
from src.models.base import Base
from src.models.bridge import BridgeScenario
from src.models.bridge_evidence import BridgeScenarioEvidence
from src.models.chat import ChatMessage, ChatSession
from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.contradiction import Contradiction
from src.models.document import Document
from src.models.extraction import Extraction
from src.models.extraction_review import ExtractionReview
from src.models.job import Job
from src.models.scorecard import ScorecardResult, ScorecardRun
from src.models.scorecard_evidence import ScorecardEvidence
from src.models.user import User

__all__ = [
    "Base",
    "BridgeScenario",
    "BridgeScenarioEvidence",
    "ChatMessage",
    "ChatSession",
    "Company",
    "Contradiction",
    "Document",
    "DocumentChunk",
    "Extraction",
    "ExtractionReview",
    "Job",
    "ScorecardEvidence",
    "ScorecardResult",
    "ScorecardRun",
    "User",
]
