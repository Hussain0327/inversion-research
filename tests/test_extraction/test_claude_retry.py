from unittest.mock import MagicMock

import pytest

import src.extraction.claude_extractor as claude_module
from src.extraction.claude_extractor import ClaudeExtractor


class DummyRateLimitError(Exception):
    pass


def test_call_with_retry_retries_and_succeeds(monkeypatch):
    extractor = ClaudeExtractor.__new__(ClaudeExtractor)
    extractor._model = "test-model"
    extractor._client = MagicMock()

    response = MagicMock()
    extractor._client.messages.create.side_effect = [
        DummyRateLimitError("rate limited"),
        response,
    ]

    monkeypatch.setattr(claude_module, "RateLimitError", DummyRateLimitError)
    monkeypatch.setattr(claude_module.time, "sleep", lambda *_args: None)

    result = extractor._call_with_retry(model="x")

    assert result is response
    assert extractor._client.messages.create.call_count == 2


def test_call_with_retry_raises_after_max_retries(monkeypatch):
    extractor = ClaudeExtractor.__new__(ClaudeExtractor)
    extractor._model = "test-model"
    extractor._client = MagicMock()
    extractor._client.messages.create.side_effect = DummyRateLimitError("still limited")

    monkeypatch.setattr(claude_module, "RateLimitError", DummyRateLimitError)
    monkeypatch.setattr(claude_module.time, "sleep", lambda *_args: None)

    with pytest.raises(DummyRateLimitError):
        extractor._call_with_retry(model="x")

    assert extractor._client.messages.create.call_count == claude_module.MAX_API_RETRIES
