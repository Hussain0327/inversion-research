import json

import anthropic
from pydantic import BaseModel

from src.config import settings
from src.extraction.base import BaseExtractor, ExtractionResult
from src.extraction.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from src.utils.logging import get_logger

logger = get_logger(__name__)


class ClaudeExtractor(BaseExtractor):
    """Extraction using Anthropic Claude API (sync)."""

    def __init__(self, model: str | None = None):
        self._model = model or settings.EXTRACTION_MODEL
        self._client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

    def extract(
        self,
        chunk_text: str,
        schema: type[BaseModel],
        extraction_kind: str,
    ) -> list[ExtractionResult]:
        schema_json = json.dumps(schema.model_json_schema(), indent=2)

        user_prompt = USER_PROMPT_TEMPLATE.format(
            extraction_kind=extraction_kind,
            schema_json=schema_json,
            chunk_text=chunk_text,
        )

        logger.info(
            "Calling Claude for extraction",
            model=self._model,
            schema=schema.__name__,
            kind=extraction_kind,
        )

        message = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )

        response_text = message.content[0].text

        # Parse JSON from response — handle markdown code blocks
        json_text = response_text.strip()
        if json_text.startswith("```"):
            # Strip markdown code fence
            lines = json_text.split("\n")
            lines = [line for line in lines if not line.strip().startswith("```")]
            json_text = "\n".join(lines)

        try:
            raw_data = json.loads(json_text)
        except json.JSONDecodeError:
            logger.warning(
                "Failed to parse Claude response as JSON",
                response=response_text[:200],
            )
            return []

        # Validate against schema
        try:
            parsed = schema.model_validate(raw_data)
        except Exception:
            logger.warning(
                "Claude response failed schema validation",
                schema=schema.__name__,
                raw_data=raw_data,
            )
            return []

        # Convert non-null fields to ExtractionResult list
        results: list[ExtractionResult] = []
        for field_name, value in parsed.model_dump().items():
            if value is not None:
                results.append(
                    ExtractionResult(
                        field_name=field_name,
                        field_value=value,
                        extraction_kind=extraction_kind,
                        confidence=None,
                    )
                )

        logger.info(
            "Extraction complete",
            schema=schema.__name__,
            fields_extracted=len(results),
        )
        return results
