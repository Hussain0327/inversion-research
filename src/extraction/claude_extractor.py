"""Claude-based structured data extractor."""

import json
import re
import time

import anthropic
from anthropic import APIStatusError, APITimeoutError, RateLimitError
from pydantic import BaseModel

from src.config import settings
from src.extraction.base import BaseExtractor, ExtractionResult
from src.extraction.prompts import FIELD_HINTS, SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from src.utils.logging import get_logger

logger = get_logger(__name__)

MAX_API_RETRIES = 3
BACKOFF_BASE = 2.0


def _extract_json(text: str) -> str:
    """Extracts JSON content from model output, including fenced responses.

    Args:
        text: Raw model output that may contain markdown fences.

    Returns:
        The extracted JSON string.
    """
    stripped = text.strip()
    match = re.search(r"```(?:json)?\s*(.*?)```", stripped, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return stripped


class ClaudeExtractor(BaseExtractor):
    """Extraction using Anthropic Claude API (sync)."""

    def __init__(self, model: str | None = None):
        """Initializes the Claude extractor.

        Args:
            model: Optional model override. Defaults to the configured
                extraction model.

        Raises:
            RuntimeError: If ANTHROPIC_API_KEY is not configured.
        """
        if not settings.ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY is not configured")
        self._model = model or settings.EXTRACTION_MODEL
        self._client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    def _call_with_retry(self, **kwargs):
        """Calls the Claude API with exponential backoff on transient errors.

        Args:
            **kwargs: Arguments forwarded to ``messages.create``.

        Returns:
            The API response message.

        Raises:
            RateLimitError: If retries are exhausted on rate limits.
            APIStatusError: If a non-retryable server error occurs.
        """
        for attempt in range(MAX_API_RETRIES):
            try:
                return self._client.messages.create(**kwargs)
            except (RateLimitError, APITimeoutError) as exc:
                if attempt == MAX_API_RETRIES - 1:
                    raise
                wait = BACKOFF_BASE ** (attempt + 1)
                logger.warning(
                    "Claude API retry",
                    attempt=attempt + 1,
                    wait=wait,
                    error=str(exc),
                )
                time.sleep(wait)
            except APIStatusError as exc:
                if exc.status_code >= 500 and attempt < MAX_API_RETRIES - 1:
                    wait = BACKOFF_BASE ** (attempt + 1)
                    logger.warning(
                        "Claude API retry",
                        attempt=attempt + 1,
                        wait=wait,
                        error=str(exc),
                    )
                    time.sleep(wait)
                    continue
                raise

    def extract(
        self,
        chunk_text: str,
        schema: type[BaseModel],
        extraction_kind: str,
    ) -> list[ExtractionResult]:
        """Extracts structured data from a document chunk.

        Sends the chunk text to Claude with the target schema, parses the
        JSON response, and validates it against the Pydantic model.

        Args:
            chunk_text: The document chunk to extract from.
            schema: Pydantic model defining the expected fields.
            extraction_kind: The extraction category (e.g. ``"fact"``).

        Returns:
            A list of extraction results, one per non-null field found.
        """
        schema_json = json.dumps(schema.model_json_schema(), indent=2)

        user_prompt = USER_PROMPT_TEMPLATE.format(
            extraction_kind=extraction_kind,
            schema_json=schema_json,
            chunk_text=chunk_text,
        )
        hint_lines = [
            f"- {field_name}: {FIELD_HINTS[field_name]}"
            for field_name in schema.model_fields
            if field_name in FIELD_HINTS
        ]
        if hint_lines:
            user_prompt = (
                f"{user_prompt}\n\nField-specific guidance:\n" + "\n".join(hint_lines)
            )

        logger.info(
            "Calling Claude for extraction",
            model=self._model,
            schema=schema.__name__,
            kind=extraction_kind,
        )

        message = self._call_with_retry(
            model=self._model,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )

        response_text = message.content[0].text

        json_text = _extract_json(response_text)

        try:
            raw_data = json.loads(json_text)
        except json.JSONDecodeError:
            logger.error(
                "Failed to parse Claude response as JSON",
                response=response_text[:500],
                schema=schema.__name__,
                kind=extraction_kind,
            )
            return []

        if isinstance(raw_data, dict) and "data" in raw_data:
            field_data = raw_data["data"]
            confidence_data = raw_data.get("confidence", {})
        else:
            field_data = raw_data
            confidence_data = {}

        try:
            parsed = schema.model_validate(field_data)
        except Exception:
            logger.error(
                "Claude response failed schema validation",
                schema=schema.__name__,
                kind=extraction_kind,
                raw_data=str(field_data)[:500],
            )
            return []

        # Convert non-null fields to ExtractionResult list
        results: list[ExtractionResult] = []
        for field_name, value in parsed.model_dump().items():
            if value is not None:
                confidence = confidence_data.get(field_name)
                if confidence is not None:
                    try:
                        confidence = max(0.0, min(1.0, float(confidence)))
                    except (ValueError, TypeError):
                        confidence = None
                results.append(
                    ExtractionResult(
                        field_name=field_name,
                        field_value=value,
                        extraction_kind=extraction_kind,
                        confidence=confidence,
                    )
                )

        logger.info(
            "Extraction complete",
            schema=schema.__name__,
            fields_extracted=len(results),
        )
        return results
