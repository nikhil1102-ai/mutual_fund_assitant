"""
tests/test_generation.py — Phase 4 unit tests

All Groq API calls are mocked via unittest.mock.patch — no real network
or API calls are made.  The tests verify:

  - build_prompt() produces a correctly structured messages list
  - The system message contains all 9 STRICT RULES (numbered)
  - The user message contains every injected chunk's text
  - GroqLLMClient.generate() returns the mock completion text
  - LLMGenerationError is raised (and chains the original) on groq.APIError
  - Edge cases: empty chunks, scheme/amc context in header
"""
from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock, patch

import pytest

from src.generation.llm_client import GroqLLMClient, LLMGenerationError
from src.generation.prompt_builder import SYSTEM_PROMPT, build_prompt
from src.retrieval.vector_store import RetrievedChunk


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────

def _make_chunk(
    text: str = "The expense ratio is 0.75%.",
    source_title: str = "ICICI Flexicap Fund | Groww",
    source_url: str = "https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth",
    ingestion_date: str = "2026-08-25",
    scheme_identifier: str = "icici-flexicap",
    amc_name: str = "ICICI Prudential Mutual Fund",
    faq_category: str = "expense_ratio",
    chunk_id: str = "aaaaaaaa-0000-0000-0000-000000000001",
    score: float = 0.85,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=text,
        score=score,
        metadata={
            "source_title": source_title,
            "source_url": source_url,
            "ingestion_date": ingestion_date,
            "scheme_identifier": scheme_identifier,
            "amc_name": amc_name,
            "faq_category": faq_category,
        },
    )


@pytest.fixture
def three_chunks() -> list[RetrievedChunk]:
    return [
        _make_chunk(
            text="The expense ratio of ICICI Prudential Flexicap Fund is 0.75% per annum.",
            chunk_id="chunk-001",
            score=0.92,
        ),
        _make_chunk(
            text="The total expense ratio (TER) includes management fees and operational costs.",
            chunk_id="chunk-002",
            score=0.88,
            faq_category="general",
        ),
        _make_chunk(
            text="SEBI mandates that the TER must be disclosed on the fund house website.",
            chunk_id="chunk-003",
            score=0.80,
            faq_category="general",
        ),
    ]


# ──────────────────────────────────────────────────────────────────────────────
# Tests — prompt_builder
# ──────────────────────────────────────────────────────────────────────────────

class TestBuildPrompt:
    """Tests for src.generation.prompt_builder.build_prompt()."""

    def test_returns_two_messages(self, three_chunks):
        messages = build_prompt(
            "What is the expense ratio of ICICI Flexicap?",
            three_chunks,
        )
        assert isinstance(messages, list)
        assert len(messages) == 2

    def test_first_message_is_system(self, three_chunks):
        messages = build_prompt("What is expense ratio?", three_chunks)
        assert messages[0]["role"] == "system"

    def test_second_message_is_user(self, three_chunks):
        messages = build_prompt("What is expense ratio?", three_chunks)
        assert messages[1]["role"] == "user"

    def test_system_message_content_is_system_prompt(self, three_chunks):
        messages = build_prompt("What is expense ratio?", three_chunks)
        assert messages[0]["content"] == SYSTEM_PROMPT

    # ── All 9 STRICT RULES are present in the system message ─────────────────

    def test_strict_rule_1_present(self):
        assert "1." in SYSTEM_PROMPT
        assert "Answer ONLY using the information in the provided context chunks" in SYSTEM_PROMPT

    def test_strict_rule_2_present(self):
        assert "2." in SYSTEM_PROMPT
        assert "Do NOT use your pretrained knowledge" in SYSTEM_PROMPT

    def test_strict_rule_3_present(self):
        assert "3." in SYSTEM_PROMPT
        assert "I could not verify this information from the available approved sources" in SYSTEM_PROMPT

    def test_strict_rule_4_present(self):
        assert "4." in SYSTEM_PROMPT
        assert "maximum of 3 sentences" in SYSTEM_PROMPT

    def test_strict_rule_5_present(self):
        assert "5." in SYSTEM_PROMPT
        assert "Source:" in SYSTEM_PROMPT

    def test_strict_rule_6_present(self):
        assert "6." in SYSTEM_PROMPT
        assert "Last updated from sources:" in SYSTEM_PROMPT

    def test_strict_rule_7_present(self):
        assert "7." in SYSTEM_PROMPT
        assert "investment advice" in SYSTEM_PROMPT

    def test_strict_rule_8_present(self):
        assert "8." in SYSTEM_PROMPT
        assert "compare" in SYSTEM_PROMPT or "rank" in SYSTEM_PROMPT

    def test_strict_rule_9_present(self):
        assert "9." in SYSTEM_PROMPT
        assert "personally identifiable information" in SYSTEM_PROMPT

    def test_all_nine_rules_numbered(self):
        """All nine rule numbers (1.–9.) appear in the system prompt."""
        for n in range(1, 10):
            assert f"{n}." in SYSTEM_PROMPT, f"Rule {n} not found in SYSTEM_PROMPT"

    # ── User message contains chunk content ───────────────────────────────────

    def test_user_message_contains_chunk_text(self, three_chunks):
        messages = build_prompt(
            "What is the expense ratio?",
            three_chunks,
        )
        user_content = messages[1]["content"]
        for chunk in three_chunks:
            assert chunk.text in user_content

    def test_user_message_contains_source_titles(self, three_chunks):
        messages = build_prompt("What is the expense ratio?", three_chunks)
        user_content = messages[1]["content"]
        # Each chunk should have its source_title in the context block
        for chunk in three_chunks:
            assert chunk.source_title in user_content

    def test_user_message_contains_ingestion_dates(self, three_chunks):
        messages = build_prompt("What is the expense ratio?", three_chunks)
        user_content = messages[1]["content"]
        for chunk in three_chunks:
            assert chunk.ingestion_date in user_content

    def test_user_message_contains_question(self, three_chunks):
        query = "What is the expense ratio of ICICI Flexicap?"
        messages = build_prompt(query, three_chunks)
        assert query in messages[1]["content"]

    def test_context_source_numbering(self, three_chunks):
        """Chunks are injected as [Source 1:], [Source 2:], [Source 3:]."""
        messages = build_prompt("question", three_chunks)
        user_content = messages[1]["content"]
        assert "[Source 1:" in user_content
        assert "[Source 2:" in user_content
        assert "[Source 3:" in user_content

    def test_scheme_and_amc_in_user_message(self, three_chunks):
        messages = build_prompt(
            "What is the expense ratio?",
            three_chunks,
            scheme_name="ICICI Prudential Flexicap Fund – Direct Growth",
            amc_name="ICICI Prudential Mutual Fund",
        )
        user_content = messages[1]["content"]
        assert "ICICI Prudential Flexicap Fund – Direct Growth" in user_content
        assert "ICICI Prudential Mutual Fund" in user_content

    def test_only_scheme_name_in_user_message(self, three_chunks):
        messages = build_prompt(
            "expense ratio?",
            three_chunks,
            scheme_name="Nippon India Large Cap Fund",
        )
        assert "Nippon India Large Cap Fund" in messages[1]["content"]

    def test_empty_chunks_handled(self):
        """Empty chunk list should not raise; fallback message appears."""
        messages = build_prompt("What is the expense ratio?", [])
        assert len(messages) == 2
        assert "No context chunks" in messages[1]["content"]

    def test_messages_have_string_content(self, three_chunks):
        messages = build_prompt("query", three_chunks)
        for msg in messages:
            assert isinstance(msg["content"], str)
            assert len(msg["content"]) > 0


# ──────────────────────────────────────────────────────────────────────────────
# Tests — GroqLLMClient  (all Groq calls mocked)
# ──────────────────────────────────────────────────────────────────────────────

def _make_mock_groq_module(completion_text: str = "Mock answer text."):
    """
    Build a fake 'groq' module that satisfies GroqLLMClient's imports.
    The Groq() constructor returns a mock; .chat.completions.create()
    returns a response with choices[0].message.content == completion_text.
    """
    mock_choice = MagicMock()
    mock_choice.message.content = completion_text

    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    mock_groq_instance = MagicMock()
    mock_groq_instance.chat.completions.create.return_value = mock_response

    mock_groq_class = MagicMock(return_value=mock_groq_instance)

    mock_module = types.ModuleType("groq")
    mock_module.Groq = mock_groq_class
    # Define error classes so LLMGenerationError detection works
    mock_module.APIError = type("APIError", (Exception,), {})
    mock_module.RateLimitError = type("RateLimitError", (Exception,), {})
    mock_module.APIConnectionError = type("APIConnectionError", (Exception,), {})

    return mock_module, mock_groq_instance


class TestGroqLLMClientGenerate:
    """Tests for GroqLLMClient.generate() — all Groq calls mocked."""

    def _build_client(self, mock_module) -> GroqLLMClient:
        """Construct a GroqLLMClient with the fake groq module injected."""
        with patch.dict(sys.modules, {"groq": mock_module}):
            client = GroqLLMClient(api_key="test-key", model="llama-3.3-70b-versatile")
        # Keep the fake module registered so generate() can import it
        sys.modules["groq"] = mock_module
        return client

    def test_generate_returns_completion_text(self, three_chunks):
        """generate() returns the string from choices[0].message.content."""
        mock_module, mock_groq_instance = _make_mock_groq_module(
            "The expense ratio is 0.75%."
        )
        client = self._build_client(mock_module)
        messages = build_prompt("What is the expense ratio?", three_chunks)

        result = client.generate(messages)

        assert result == "The expense ratio is 0.75%."

    def test_generate_calls_create_with_correct_model(self, three_chunks):
        mock_module, mock_groq_instance = _make_mock_groq_module()
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        client.generate(messages)

        mock_groq_instance.chat.completions.create.assert_called_once()
        call_kwargs = mock_groq_instance.chat.completions.create.call_args
        assert call_kwargs.kwargs.get("model") == "llama-3.3-70b-versatile"

    def test_generate_passes_messages(self, three_chunks):
        mock_module, mock_groq_instance = _make_mock_groq_module()
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        client.generate(messages)

        call_kwargs = mock_groq_instance.chat.completions.create.call_args
        assert call_kwargs.kwargs.get("messages") == messages

    def test_generate_default_max_tokens(self, three_chunks):
        mock_module, mock_groq_instance = _make_mock_groq_module()
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        client.generate(messages)

        call_kwargs = mock_groq_instance.chat.completions.create.call_args
        assert call_kwargs.kwargs.get("max_tokens") == 300

    def test_generate_default_temperature(self, three_chunks):
        mock_module, mock_groq_instance = _make_mock_groq_module()
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        client.generate(messages)

        call_kwargs = mock_groq_instance.chat.completions.create.call_args
        assert call_kwargs.kwargs.get("temperature") == 0.1

    def test_generate_custom_max_tokens(self, three_chunks):
        mock_module, mock_groq_instance = _make_mock_groq_module()
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        client.generate(messages, max_tokens=150)

        call_kwargs = mock_groq_instance.chat.completions.create.call_args
        assert call_kwargs.kwargs.get("max_tokens") == 150

    def test_generate_returns_string(self, three_chunks):
        mock_module, _ = _make_mock_groq_module("Some answer.")
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        result = client.generate(messages)

        assert isinstance(result, str)

    # ── Error handling ────────────────────────────────────────────────────────

    def test_llm_generation_error_raised_on_api_error(self, three_chunks):
        """groq.APIError → LLMGenerationError (chained)."""
        mock_module, mock_groq_instance = _make_mock_groq_module()
        api_error = mock_module.APIError("quota exceeded")
        mock_groq_instance.chat.completions.create.side_effect = api_error

        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        with pytest.raises(LLMGenerationError) as exc_info:
            client.generate(messages)

        # The original error must be chained as __cause__
        assert exc_info.value.__cause__ is api_error

    def test_llm_generation_error_raised_on_rate_limit(self, three_chunks):
        """groq.RateLimitError → LLMGenerationError."""
        mock_module, mock_groq_instance = _make_mock_groq_module()
        rate_err = mock_module.RateLimitError("rate limited")
        mock_groq_instance.chat.completions.create.side_effect = rate_err

        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        with pytest.raises(LLMGenerationError) as exc_info:
            client.generate(messages)

        assert exc_info.value.__cause__ is rate_err

    def test_llm_generation_error_raised_on_connection_error(self, three_chunks):
        """groq.APIConnectionError → LLMGenerationError."""
        mock_module, mock_groq_instance = _make_mock_groq_module()
        conn_err = mock_module.APIConnectionError("connection refused")
        mock_groq_instance.chat.completions.create.side_effect = conn_err

        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        with pytest.raises(LLMGenerationError) as exc_info:
            client.generate(messages)

        assert exc_info.value.__cause__ is conn_err

    def test_llm_generation_error_message_contains_error_type(self, three_chunks):
        """LLMGenerationError message includes the original exception class name."""
        mock_module, mock_groq_instance = _make_mock_groq_module()
        mock_groq_instance.chat.completions.create.side_effect = (
            mock_module.APIError("bad request")
        )
        client = self._build_client(mock_module)
        messages = build_prompt("question", three_chunks)

        with pytest.raises(LLMGenerationError) as exc_info:
            client.generate(messages)

        assert "APIError" in str(exc_info.value)

    def test_model_stored_on_client(self):
        mock_module, _ = _make_mock_groq_module()
        with patch.dict(sys.modules, {"groq": mock_module}):
            client = GroqLLMClient(api_key="key", model="llama-3.1-8b-instant")
        assert client.model == "llama-3.1-8b-instant"


# ──────────────────────────────────────────────────────────────────────────────
# Integration: build_prompt → generate (end-to-end mock)
# ──────────────────────────────────────────────────────────────────────────────

class TestPromptToGenerationFlow:
    """Validate the full build_prompt → generate() round-trip with mocks."""

    def test_full_flow_returns_answer(self, three_chunks):
        expected = "The expense ratio of ICICI Flexicap is 0.75% per annum."
        mock_module, _ = _make_mock_groq_module(expected)

        with patch.dict(sys.modules, {"groq": mock_module}):
            client = GroqLLMClient(api_key="test-key")

        sys.modules["groq"] = mock_module
        messages = build_prompt(
            user_query="What is the expense ratio of ICICI Flexicap?",
            chunks=three_chunks,
            scheme_name="ICICI Prudential Flexicap Fund – Direct Growth",
            amc_name="ICICI Prudential Mutual Fund",
        )

        result = client.generate(messages)
        assert result == expected

    def test_full_flow_messages_contain_all_chunk_texts(self, three_chunks):
        mock_module, mock_groq_instance = _make_mock_groq_module("answer")
        with patch.dict(sys.modules, {"groq": mock_module}):
            client = GroqLLMClient(api_key="test-key")

        sys.modules["groq"] = mock_module
        messages = build_prompt("question", three_chunks)
        client.generate(messages)

        passed_messages = (
            mock_groq_instance.chat.completions.create.call_args.kwargs["messages"]
        )
        user_content = passed_messages[1]["content"]
        for chunk in three_chunks:
            assert chunk.text in user_content
