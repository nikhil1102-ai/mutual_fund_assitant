"""
tests/test_guardrails.py — Phase 5 unit tests

All 7 validators are tested individually, plus the full pipeline orchestrator.
No real embedder weights are loaded for grounding tests — a mock embedder
is injected to control cosine similarity results precisely.
"""
from __future__ import annotations

import math
import re
from unittest.mock import MagicMock

import pytest

from src.guardrails.advice_validator import (
    ADVICE_REFUSAL_TEXT,
    AdviceValidationResult,
    validate_advice,
)
from src.guardrails.grounding_validator import (
    GROUNDING_THRESHOLD,
    validate_grounding,
)
from src.guardrails.length_validator import (
    MAX_SENTENCES,
    LengthValidationResult,
    validate_length,
)
from src.guardrails.performance_validator import (
    PERFORMANCE_REFUSAL_TEXT,
    PerformanceValidationResult,
    validate_performance,
)
from src.guardrails.pii_scrubber import ScrubResult, scrub_pii
from src.guardrails.pipeline import FALLBACK_ANSWER, GuardrailResult, run_guardrails
from src.guardrails.scope_validator import (
    SCOPE_LIMITATION_TEXT,
    ScopeValidationResult,
    validate_scope,
)
from src.guardrails.source_validator import SourceValidationResult, validate_source
from src.retrieval.vector_store import RetrievedChunk


# ──────────────────────────────────────────────────────────────────────────────
# Shared fixtures
# ──────────────────────────────────────────────────────────────────────────────

GROWW_URL = (
    "https://groww.in/mutual-funds/icici-prudential-flexicap-fund-direct-growth"
)

GOOD_ANSWER = (
    "The expense ratio of ICICI Prudential Flexicap Fund is 0.75% per annum. "
    "This includes management fees and operational costs. "
    f"Source: {GROWW_URL}\n"
    "Last updated from sources: 2026-08-25"
)

CHUNK_METADATA = {
    "scheme_identifier": "icici-flexicap",
    "amc_name": "ICICI Prudential Mutual Fund",
    "faq_category": "expense_ratio",
    "source_url": GROWW_URL,
    "source_title": "ICICI Flexicap Fund | Groww",
    "ingestion_date": "2026-08-25",
}


def _make_chunk(
    text: str = "The expense ratio of ICICI Prudential Flexicap Fund is 0.75%.",
    score: float = 0.90,
    **meta_overrides,
) -> RetrievedChunk:
    meta = {**CHUNK_METADATA, **meta_overrides}
    return RetrievedChunk(
        chunk_id="test-chunk-001",
        text=text,
        score=score,
        metadata=meta,
    )


def _make_mock_embedder(sim: float = 0.85) -> MagicMock:
    """
    Return a mock Embedder whose encode() returns unit vectors that produce
    the given *sim* cosine similarity between the first vector (answer) and
    all subsequent vectors (chunks).

    Strategy: answer_vec = [sim, sqrt(1-sim²), 0, ...], chunk_vec = [1, 0, 0, ...]
    dot product = sim * 1 + sqrt(1-sim²) * 0 = sim  ✓
    """
    dim = 384
    sim = max(-1.0, min(1.0, sim))
    comp = math.sqrt(max(0.0, 1.0 - sim ** 2))

    answer_vec = [sim] + [comp] + [0.0] * (dim - 2)
    chunk_vec = [1.0] + [0.0] * (dim - 1)

    mock = MagicMock()
    # encode() is called once with [answer_text, *chunk_texts]
    mock.encode.side_effect = lambda texts: [answer_vec] + [chunk_vec] * (len(texts) - 1)
    return mock


@pytest.fixture
def good_chunks() -> list[RetrievedChunk]:
    return [_make_chunk()]


@pytest.fixture
def grounded_embedder() -> MagicMock:
    return _make_mock_embedder(sim=0.85)


@pytest.fixture
def ungrounded_embedder() -> MagicMock:
    return _make_mock_embedder(sim=0.30)


# ══════════════════════════════════════════════════════════════════════════════
# Validator 1 — Grounding
# ══════════════════════════════════════════════════════════════════════════════

class TestGroundingValidator:
    def test_pass_when_similarity_above_threshold(self, good_chunks, grounded_embedder):
        """Answer with sim=0.85 should pass (threshold=0.7)."""
        result = validate_grounding(GOOD_ANSWER, good_chunks, embedder=grounded_embedder)
        assert result is True

    def test_fail_when_similarity_below_threshold(self, good_chunks, ungrounded_embedder):
        """Answer with sim=0.30 should fail (threshold=0.7)."""
        result = validate_grounding(GOOD_ANSWER, good_chunks, embedder=ungrounded_embedder)
        assert result is False

    def test_fail_when_no_chunks(self, grounded_embedder):
        """No chunks → ungrounded (no context to verify against)."""
        result = validate_grounding(GOOD_ANSWER, [], embedder=grounded_embedder)
        assert result is False

    def test_pass_at_exact_threshold(self, good_chunks):
        """Similarity exactly at 0.7 should pass (>= threshold)."""
        embedder = _make_mock_embedder(sim=GROUNDING_THRESHOLD)
        result = validate_grounding(GOOD_ANSWER, good_chunks, embedder=embedder)
        assert result is True

    def test_fail_just_below_threshold(self, good_chunks):
        """Similarity just below 0.7 should fail."""
        embedder = _make_mock_embedder(sim=GROUNDING_THRESHOLD - 0.01)
        result = validate_grounding(GOOD_ANSWER, good_chunks, embedder=embedder)
        assert result is False

    def test_multiple_chunks_uses_max_similarity(self):
        """When multiple chunks are provided, the MAX similarity is used."""
        chunk_a = _make_chunk(text="Chunk A content about expense ratio.")
        chunk_b = _make_chunk(text="Chunk B content about exit load.")

        # embedder: sim to chunk_a=0.30 (below), sim to chunk_b=0.85 (above)
        dim = 384
        low_sim, high_sim = 0.30, 0.85
        answer_vec = [1.0] + [0.0] * (dim - 1)
        chunk_a_vec = [low_sim] + [math.sqrt(max(0, 1 - low_sim**2))] + [0.0] * (dim - 2)
        chunk_b_vec = [high_sim] + [math.sqrt(max(0, 1 - high_sim**2))] + [0.0] * (dim - 2)

        mock_embedder = MagicMock()
        mock_embedder.encode.return_value = [answer_vec, chunk_a_vec, chunk_b_vec]

        result = validate_grounding(GOOD_ANSWER, [chunk_a, chunk_b], embedder=mock_embedder)
        assert result is True  # max sim = 0.85 >= 0.7


# ══════════════════════════════════════════════════════════════════════════════
# Validator 2 — Source
# ══════════════════════════════════════════════════════════════════════════════

class TestSourceValidator:
    def test_groww_url_present_is_accepted(self, good_chunks):
        """Answer already has a Groww URL — accepted as-is."""
        result = validate_source(GOOD_ANSWER, good_chunks)
        assert isinstance(result, SourceValidationResult)
        assert "groww.in" in result.source_url

    def test_missing_url_auto_attached(self, good_chunks):
        """Answer without any URL → chunk URL is appended."""
        answer_no_url = "The expense ratio is 0.75% per annum."
        result = validate_source(answer_no_url, good_chunks)
        assert GROWW_URL in result.answer_text
        assert result.source_url == GROWW_URL

    def test_source_title_from_chunk(self, good_chunks):
        result = validate_source(GOOD_ANSWER, good_chunks)
        assert result.source_title == "ICICI Flexicap Fund | Groww"

    def test_ingestion_date_from_chunk(self, good_chunks):
        result = validate_source(GOOD_ANSWER, good_chunks)
        assert result.ingestion_date == "2026-08-25"

    def test_non_groww_url_replaced(self, good_chunks):
        """Answer with a non-Groww URL → chunk's Groww URL is used."""
        answer_bad_url = (
            "The expense ratio is 0.75%.\n"
            "Source: https://www.icicipruamc.com/some-page\n"
            "Last updated from sources: 2026-08-25"
        )
        result = validate_source(answer_bad_url, good_chunks)
        assert result.source_url == GROWW_URL

    def test_empty_chunks_handled_gracefully(self):
        """No chunks → no URL can be attached, but no crash."""
        result = validate_source("Some answer.", [])
        assert isinstance(result, SourceValidationResult)
        assert result.source_url == ""

    def test_returns_named_tuple(self, good_chunks):
        result = validate_source(GOOD_ANSWER, good_chunks)
        assert hasattr(result, "answer_text")
        assert hasattr(result, "source_url")
        assert hasattr(result, "source_title")
        assert hasattr(result, "ingestion_date")


# ══════════════════════════════════════════════════════════════════════════════
# Validator 3 — Length
# ══════════════════════════════════════════════════════════════════════════════

class TestLengthValidator:
    def test_three_sentences_unchanged(self):
        """Exactly 3 body sentences → not truncated."""
        answer = (
            "The expense ratio is 0.75%. "
            "It includes management fees. "
            "This is charged annually.\n"
            f"Source: {GROWW_URL}"
        )
        result = validate_length(answer)
        assert result.was_truncated is False
        assert result.sentence_count == 3

    def test_five_sentences_truncated_to_three(self):
        """5-sentence body → truncated to 3."""
        answer = (
            "Sentence one here. "
            "Sentence two here. "
            "Sentence three here. "
            "Sentence four should be dropped. "
            f"Sentence five should be dropped.\n"
            f"Source: {GROWW_URL}"
        )
        result = validate_length(answer)
        assert result.was_truncated is True
        assert result.sentence_count == 5
        # Only 3 body sentences should remain
        body_text = result.answer_text.split("\nSource:")[0]
        body_sentences = [s for s in re.split(r"(?<=[.!?])\s+", body_text.strip()) if s.strip()]
        assert len(body_sentences) <= MAX_SENTENCES

    def test_source_lines_preserved_after_truncation(self):
        """Source: and Last updated: lines survive truncation."""
        answer = (
            "S1. S2. S3. S4. S5.\n"
            f"Source: {GROWW_URL}\n"
            "Last updated from sources: 2026-08-25"
        )
        result = validate_length(answer)
        assert result.was_truncated is True
        assert "Source:" in result.answer_text
        assert "Last updated from sources:" in result.answer_text

    def test_one_sentence_unchanged(self):
        """Single sentence → no truncation."""
        answer = f"The expense ratio is 0.75%.\nSource: {GROWW_URL}"
        result = validate_length(answer)
        assert result.was_truncated is False

    def test_empty_answer_handled(self):
        result = validate_length("")
        assert result.was_truncated is False
        assert result.sentence_count == 0

    def test_result_type(self):
        result = validate_length(GOOD_ANSWER)
        assert isinstance(result, LengthValidationResult)


# ══════════════════════════════════════════════════════════════════════════════
# Validator 4 — PII Scrubber
# ══════════════════════════════════════════════════════════════════════════════

class TestPIIScrubber:
    def test_pan_redacted(self):
        """PAN pattern in response → [REDACTED]."""
        text = f"The account PAN is ABCDE1234F. {GOOD_ANSWER}"
        result = scrub_pii(text)
        assert result.was_scrubbed is True
        assert "ABCDE1234F" not in result.text
        assert "[REDACTED]" in result.text
        assert "PAN" in result.redacted_types

    def test_email_redacted(self):
        text = f"Contact us at user@example.com for details. Source: {GROWW_URL}"
        result = scrub_pii(text)
        assert result.was_scrubbed is True
        assert "user@example.com" not in result.text
        assert "[REDACTED]" in result.text

    def test_phone_redacted(self):
        text = f"Call +919876543210 for queries. Source: {GROWW_URL}"
        result = scrub_pii(text)
        assert result.was_scrubbed is True
        assert "9876543210" not in result.text

    def test_clean_answer_unchanged(self):
        """No PII in response → unchanged."""
        result = scrub_pii(GOOD_ANSWER)
        assert result.was_scrubbed is False
        assert result.text == GOOD_ANSWER
        assert result.redacted_types == []

    def test_returns_scrub_result(self):
        result = scrub_pii(GOOD_ANSWER)
        assert isinstance(result, ScrubResult)

    def test_multiple_pii_types_all_redacted(self):
        text = "PAN ABCDE1234F email test@test.com phone 9876543210."
        result = scrub_pii(text)
        assert result.was_scrubbed is True
        assert len(result.redacted_types) >= 2

    def test_pii_warning_logged(self, caplog):
        """A WARNING should be logged for each PII type redacted."""
        import logging
        with caplog.at_level(logging.WARNING, logger="src.guardrails.pii_scrubber"):
            scrub_pii("PAN ABCDE1234F present here.")
        assert any("PAN" in msg for msg in caplog.messages)


# ══════════════════════════════════════════════════════════════════════════════
# Validator 5 — Advice
# ══════════════════════════════════════════════════════════════════════════════

class TestAdviceValidator:
    def test_factual_answer_unchanged(self):
        """Normal factual answer → unchanged."""
        result = validate_advice(GOOD_ANSWER)
        assert result.was_replaced is False
        assert result.text == GOOD_ANSWER

    def test_should_invest_replaced(self):
        """'you should invest' → replaced with advice refusal."""
        bad = "You should invest in this fund because it has low expense ratio."
        result = validate_advice(bad)
        assert result.was_replaced is True
        assert result.text == ADVICE_REFUSAL_TEXT

    def test_recommend_replaced(self):
        bad = "I recommend this fund for long-term investment."
        result = validate_advice(bad)
        assert result.was_replaced is True
        assert result.text == ADVICE_REFUSAL_TEXT

    def test_best_fund_replaced(self):
        bad = "This is the best fund for your investment goals."
        result = validate_advice(bad)
        assert result.was_replaced is True

    def test_returns_advice_validation_result(self):
        result = validate_advice(GOOD_ANSWER)
        assert isinstance(result, AdviceValidationResult)

    def test_advice_refusal_text_is_not_empty(self):
        assert len(ADVICE_REFUSAL_TEXT) > 10

    def test_replaced_answer_is_refusal_text(self):
        result = validate_advice("You should invest immediately.")
        assert result.text == ADVICE_REFUSAL_TEXT


# ══════════════════════════════════════════════════════════════════════════════
# Validator 6 — Performance
# ══════════════════════════════════════════════════════════════════════════════

class TestPerformanceValidator:
    def test_factual_answer_unchanged(self):
        result = validate_performance(GOOD_ANSWER)
        assert result.was_replaced is False
        assert result.text == GOOD_ANSWER

    def test_higher_returns_replaced(self):
        """'gives higher returns' → replaced with performance refusal."""
        bad = "This fund gives higher returns compared to peers."
        result = validate_performance(bad)
        assert result.was_replaced is True
        assert result.text == PERFORMANCE_REFUSAL_TEXT

    def test_compare_returns_replaced(self):
        bad = "Let me compare returns of ICICI vs Nippon funds."
        result = validate_performance(bad)
        assert result.was_replaced is True

    def test_predict_returns_replaced(self):
        bad = "This fund is predicted to return 15% annually."
        result = validate_performance(bad)
        assert result.was_replaced is True

    def test_returns_performance_validation_result(self):
        result = validate_performance(GOOD_ANSWER)
        assert isinstance(result, PerformanceValidationResult)

    def test_performance_refusal_text_not_empty(self):
        assert len(PERFORMANCE_REFUSAL_TEXT) > 10

    def test_outperform_replaced(self):
        bad = "This fund consistently outperforms the benchmark."
        result = validate_performance(bad)
        assert result.was_replaced is True


# ══════════════════════════════════════════════════════════════════════════════
# Validator 7 — Scope
# ══════════════════════════════════════════════════════════════════════════════

class TestScopeValidator:
    def test_in_scope_answer_unchanged(self):
        """Answer mentioning only in-scope funds → unchanged."""
        result = validate_scope(GOOD_ANSWER)
        assert result.was_replaced is False
        assert result.text == GOOD_ANSWER

    def test_sbi_fund_replaced(self):
        """Answer mentioning SBI → scope limitation."""
        bad = "SBI Bluechip Fund has a lower expense ratio than this fund."
        result = validate_scope(bad)
        assert result.was_replaced is True
        assert result.text == SCOPE_LIMITATION_TEXT

    def test_hdfc_fund_replaced(self):
        bad = "HDFC Flexi Cap Fund is similar in category."
        result = validate_scope(bad)
        assert result.was_replaced is True

    def test_axis_fund_replaced(self):
        bad = "Axis Bluechip outperformed the index."
        result = validate_scope(bad)
        assert result.was_replaced is True

    def test_icici_in_scope_not_replaced(self):
        """ICICI is in-scope — should not trigger scope validator."""
        answer = (
            f"ICICI Prudential Flexicap Fund has expense ratio 0.75%. "
            f"Source: {GROWW_URL}"
        )
        result = validate_scope(answer)
        assert result.was_replaced is False

    def test_nippon_in_scope_not_replaced(self):
        answer = (
            f"Nippon India Large Cap Fund exit load is 1%. "
            f"Source: {GROWW_URL}"
        )
        result = validate_scope(answer)
        assert result.was_replaced is False

    def test_returns_scope_validation_result(self):
        result = validate_scope(GOOD_ANSWER)
        assert isinstance(result, ScopeValidationResult)

    def test_detected_keywords_populated_on_trigger(self):
        result = validate_scope("SBI Bluechip Fund is popular.")
        assert result.was_replaced is True
        assert len(result.detected_keywords) > 0


# ══════════════════════════════════════════════════════════════════════════════
# Full Guardrail Pipeline (run_guardrails)
# ══════════════════════════════════════════════════════════════════════════════

class TestGuardrailPipeline:
    """Integration tests for the full 7-validator pipeline."""

    def test_good_answer_passes_all_validators(self, good_chunks, grounded_embedder):
        """A well-formed factual answer passes all 7 validators → success."""
        result = run_guardrails(GOOD_ANSWER, good_chunks, embedder=grounded_embedder)
        assert result.status == "success"
        assert isinstance(result.final_answer, str)
        assert len(result.final_answer) > 0

    def test_ungrounded_answer_returns_fallback(self, good_chunks, ungrounded_embedder):
        """Ungrounded answer (sim < 0.7) → status=fallback."""
        result = run_guardrails(
            "The weather in Mumbai is sunny today.",
            good_chunks,
            embedder=ungrounded_embedder,
        )
        assert result.status == "fallback"
        assert result.final_answer == FALLBACK_ANSWER
        assert "grounding" in result.validators_triggered

    def test_missing_source_url_attached(self, good_chunks, grounded_embedder):
        """Answer without Groww URL → URL auto-attached from chunk metadata."""
        answer_no_url = "The expense ratio is 0.75% per annum."
        result = run_guardrails(answer_no_url, good_chunks, embedder=grounded_embedder)
        assert result.status == "success"
        assert result.source_url == GROWW_URL

    def test_long_answer_truncated(self, good_chunks, grounded_embedder):
        """5-sentence answer body is truncated to 3."""
        answer = (
            "Sentence one. Sentence two. Sentence three. "
            f"Sentence four. Sentence five.\nSource: {GROWW_URL}"
        )
        result = run_guardrails(answer, good_chunks, embedder=grounded_embedder)
        assert result.was_truncated is True

    def test_pii_in_response_scrubbed(self, good_chunks, grounded_embedder):
        """PAN in LLM response → scrubbed to [REDACTED]."""
        answer = f"The PAN ABCDE1234F was found. The expense ratio is 0.75%.\nSource: {GROWW_URL}"
        result = run_guardrails(answer, good_chunks, embedder=grounded_embedder)
        assert result.was_pii_scrubbed is True
        assert "ABCDE1234F" not in result.final_answer
        assert "[REDACTED]" in result.final_answer

    def test_advice_language_in_response_replaced(self, good_chunks, grounded_embedder):
        """Advisory language in response → status=replaced, advice refusal text."""
        bad = f"You should invest in this fund. Source: {GROWW_URL}"
        result = run_guardrails(bad, good_chunks, embedder=grounded_embedder)
        assert result.status == "replaced"
        assert result.final_answer == ADVICE_REFUSAL_TEXT
        assert "advice" in result.validators_triggered

    def test_performance_language_in_response_replaced(self, good_chunks, grounded_embedder):
        """Performance-claim in response → status=replaced, performance refusal."""
        bad = f"This fund gives higher returns compared to others. Source: {GROWW_URL}"
        result = run_guardrails(bad, good_chunks, embedder=grounded_embedder)
        assert result.status == "replaced"
        assert result.final_answer == PERFORMANCE_REFUSAL_TEXT
        assert "performance" in result.validators_triggered

    def test_out_of_scope_fund_in_response_replaced(self, good_chunks, grounded_embedder):
        """Response mentioning SBI → status=replaced, scope limitation."""
        bad = f"SBI Bluechip Fund also has low expense ratio. Source: {GROWW_URL}"
        result = run_guardrails(bad, good_chunks, embedder=grounded_embedder)
        assert result.status == "replaced"
        assert result.final_answer == SCOPE_LIMITATION_TEXT
        assert "scope" in result.validators_triggered

    def test_source_metadata_propagated_on_success(self, good_chunks, grounded_embedder):
        """Successful result carries source_url, source_title, last_updated."""
        result = run_guardrails(GOOD_ANSWER, good_chunks, embedder=grounded_embedder)
        assert result.source_url != ""
        assert result.source_title != ""
        assert result.last_updated != ""

    def test_returns_guardrail_result(self, good_chunks, grounded_embedder):
        result = run_guardrails(GOOD_ANSWER, good_chunks, embedder=grounded_embedder)
        assert isinstance(result, GuardrailResult)

    def test_validators_triggered_empty_on_clean_pass(self, good_chunks, grounded_embedder):
        """No triggered validators when the answer passes cleanly."""
        result = run_guardrails(GOOD_ANSWER, good_chunks, embedder=grounded_embedder)
        assert result.status == "success"
        # No blocking validators (length/pii are non-blocking but tracked)
        blocking = {"grounding", "advice", "performance", "scope"}
        assert not blocking.intersection(set(result.validators_triggered))

    def test_grounding_short_circuits_pipeline(self, good_chunks, ungrounded_embedder):
        """When grounding fails, downstream validators are NOT run."""
        result = run_guardrails(
            # This would trigger advice validator, but grounding fails first
            "You should invest. Source: " + GROWW_URL,
            good_chunks,
            embedder=ungrounded_embedder,
        )
        assert result.status == "fallback"
        # Only grounding should be in triggered list
        assert result.validators_triggered == ["grounding"]
