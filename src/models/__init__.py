# Import all models so Alembic's autogenerate can detect them
from src.models.base import Base
from src.models.chunk import DocumentChunk
from src.models.company import Company
from src.models.document import Document
from src.models.extraction import Extraction
from src.models.extraction_review import ExtractionReview
from src.models.job import Job
from src.models.user import User

__all__ = [
    "Base",
    "Company",
    "Document",
    "DocumentChunk",
    "Extraction",
    "ExtractionReview",
    "Job",
    "User",
]
