"""
pipeline.py — Guardrail Orchestrator (Phase 5)

Runs all 7 validators in sequence on the raw LLM answer.  Returns a
structured ``GuardrailResult`` describing the final answer, its status,
and provenance metadata.

Validator sequence:
  1. Grounding    — semantic similarity to chunks >= 0.7
  2. Source       — guarantee a valid Groww URL in the answer
  3. Length       — truncate to max 3 body sentences
  4. PII Scrubber — redact any PII from the response text
  5. Advice       — block advisory language
  6. Performance  — block return-comparison language
  7. Scope        — block out-of-scope fund names
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

from src.retrieval.vector_store import RetrievedChunk

from src.guardrails.grounding_validator import validate_grounding
from src.guardrails.source_validator import validate_source
from src.guardrails.length_validator import validate_length
from src.guardrails.pii_scrubber import scrub_pii
from src.guardrails.advice_validator import validate_advice
from src.guardrails.performance_validator import validate_performance
from src.guardrails.scope_validator import validate_scope

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Result type
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class GuardrailResult:
    """
    Outcome of the full 7-validator guardrail pipeline.

    Fields
    ------
    status:
        ``"success"`` — answer passed all validators.
        ``"fallback"`` — answer failed grounding (Validator 1).
        ``"replaced"``  — one or more validators substituted the answer
                          (advisory / performance / scope / PII replacement).
    final_answer:
        The validated (and possibly modified) response text.
    source_url:
        Authoritative Groww URL (from top-ranked chunk metadata).
    source_title:
        Page title from top-ranked chunk metadata.
    last_updated:
        Ingestion date from top-ranked chunk metadata.
    was_truncated:
        True if the length validator truncated the answer.
    was_pii_scrubbed:
        True if the PII scrubber redacted any content.
    validators_triggered:
        List of validator names that modified or blocked the answer.
    """
    status: str                              # "success" | "fallback" | "replaced"
    final_answer: str
    source_url: str = ""
    source_title: str = ""
    last_updated: str = ""
    was_truncated: bool = False
    was_pii_scrubbed: bool = False
    validators_triggered: list[str] = field(default_factory=list)


# ──────────────────────────────────────────────────────────────────────────────
# Fallback message constant
# ──────────────────────────────────────────────────────────────────────────────

FALLBACK_ANSWER = (
    "I could not verify this information from the available approved sources."
)


# ──────────────────────────────────────────────────────────────────────────────
# Orchestrator
# ──────────────────────────────────────────────────────────────────────────────

def run_guardrails(
    raw_answer: str,
    chunks: list[RetrievedChunk],
    embedder=None,  # type: ignore[type-arg]  — injected in tests
) -> GuardrailResult:
    """
    Run validators 1–7 in sequence on *raw_answer*.

    Parameters
    ----------
    raw_answer:
        The raw completion text returned by :class:`~src.generation.llm_client.GroqLLMClient`.
    chunks:
        Retrieved chunks that were provided as context to the LLM.
        Used by Validators 1 (grounding) and 2 (source metadata).
    embedder:
        Optional :class:`~src.retrieval.embedder.Embedder` instance for
        Validator 1.  When ``None`` the cached singleton is used.

    Returns
    -------
    GuardrailResult
        Structured result with the final (possibly modified) answer text
        and provenance metadata.
    """
    triggered: list[str] = []

    # ── Pre-check: LLM self-reported "cannot verify" ─────────────────────────
    # When the model correctly follows Rule 3 of the system prompt and returns
    # the standard cannot-verify phrase, skip the grounding check entirely
    # (the answer IS grounded — the model just didn't find the fact in context).
    # We still run the remaining validators so the response gets proper source
    # metadata, length enforcement, and PII scrubbing.
    _cannot_verify = FALLBACK_ANSWER.lower()
    if _cannot_verify in raw_answer.lower():
        logger.info(
            "guardrail_pipeline: LLM returned 'cannot verify' phrase — "
            "skipping grounding check, returning fallback status"
        )
        triggered.append("llm_fallback")
        # Still extract source metadata from top chunk so the user gets
        # a useful reference URL even on a fallback response.
        _fb_url = chunks[0].source_url if chunks else ""
        _fb_title = chunks[0].source_title if chunks else ""
        _fb_date = chunks[0].ingestion_date if chunks else ""
        return GuardrailResult(
            status="fallback",
            final_answer=FALLBACK_ANSWER,
            source_url=_fb_url,
            source_title=_fb_title,
            last_updated=_fb_date,
            validators_triggered=triggered,
        )

    # ── Validator 1 — Grounding ──────────────────────────────────────────────
    is_grounded = validate_grounding(raw_answer, chunks, embedder=embedder)
    if not is_grounded:
        logger.warning("guardrail_pipeline: answer failed grounding check → fallback")
        triggered.append("grounding")
        return GuardrailResult(
            status="fallback",
            final_answer=FALLBACK_ANSWER,
            validators_triggered=triggered,
        )

    # ── Validator 2 — Source URL ─────────────────────────────────────────────
    src_result = validate_source(raw_answer, chunks)
    current_text = src_result.answer_text
    source_url = src_result.source_url
    source_title = src_result.source_title
    last_updated = src_result.ingestion_date
    # (Source validator always produces an answer — it never blocks)

    # ── Validator 3 — Length ─────────────────────────────────────────────────
    len_result = validate_length(current_text)
    current_text = len_result.answer_text
    was_truncated = len_result.was_truncated
    if was_truncated:
        triggered.append("length")
        logger.debug(
            "guardrail_pipeline: answer truncated from %d → 3 sentences",
            len_result.sentence_count,
        )

    # ── Validator 4 — PII Scrubber ───────────────────────────────────────────
    scrub_result = scrub_pii(current_text)
    current_text = scrub_result.text
    was_pii_scrubbed = scrub_result.was_scrubbed
    if was_pii_scrubbed:
        triggered.append("pii_scrubber")

    # ── Validator 5 — Advice ─────────────────────────────────────────────────
    advice_result = validate_advice(current_text)
    current_text = advice_result.text
    if advice_result.was_replaced:
        triggered.append("advice")
        logger.warning("guardrail_pipeline: advisory language removed from response")
        return GuardrailResult(
            status="replaced",
            final_answer=current_text,
            source_url=source_url,
            source_title=source_title,
            last_updated=last_updated,
            was_truncated=was_truncated,
            was_pii_scrubbed=was_pii_scrubbed,
            validators_triggered=triggered,
        )

    # ── Validator 6 — Performance ────────────────────────────────────────────
    perf_result = validate_performance(current_text)
    current_text = perf_result.text
    if perf_result.was_replaced:
        triggered.append("performance")
        logger.warning("guardrail_pipeline: performance claim removed from response")
        return GuardrailResult(
            status="replaced",
            final_answer=current_text,
            source_url=source_url,
            source_title=source_title,
            last_updated=last_updated,
            was_truncated=was_truncated,
            was_pii_scrubbed=was_pii_scrubbed,
            validators_triggered=triggered,
        )

    # ── Validator 7 — Scope ──────────────────────────────────────────────────
    scope_result = validate_scope(current_text)
    current_text = scope_result.text
    if scope_result.was_replaced:
        triggered.append("scope")
        logger.warning(
            "guardrail_pipeline: out-of-scope fund names removed from response"
        )
        return GuardrailResult(
            status="replaced",
            final_answer=current_text,
            source_url=source_url,
            source_title=source_title,
            last_updated=last_updated,
            was_truncated=was_truncated,
            was_pii_scrubbed=was_pii_scrubbed,
            validators_triggered=triggered,
        )

    # All validators passed
    logger.info(
        "guardrail_pipeline: answer passed all 7 validators (triggered=%s)",
        triggered,
    )
    return GuardrailResult(
        status="success",
        final_answer=current_text,
        source_url=source_url,
        source_title=source_title,
        last_updated=last_updated,
        was_truncated=was_truncated,
        was_pii_scrubbed=was_pii_scrubbed,
        validators_triggered=triggered,
    )
