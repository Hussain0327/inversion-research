"""Base classes for the extraction pipeline."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel


@dataclass
class ExtractionResult:
    field_name: str
    field_value: Any
    extraction_kind: str
    confidence: float | None = None


class BaseExtractor(ABC):
    """Abstract base for structured extraction from document chunks."""

    @abstractmethod
    def extract(
        self,
        chunk_text: str,
        schema: type[BaseModel],
        extraction_kind: str,
    ) -> list[ExtractionResult]:
        """Extract structured data from chunk text according to schema.

        Returns a list of ExtractionResult, one per non-null field found.
        """
        ...
