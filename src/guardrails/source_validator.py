"""
source_validator.py — Guardrail Validator 2

Extracts authoritative source metadata (URL, title, ingestion date) from
the top-ranked retrieved chunk and returns it alongside the answer text.

The answer text is returned UNCHANGED — source links are displayed by the
UI via the "View official source" button and must NOT be appended inline.

Returns a named tuple:
    (answer_text, source_url, source_title, ingestion_date)
"""
from __future__ import annotations

import logging
from typing import NamedTuple

from src.retrieval.vector_store import RetrievedChunk

logger = logging.getLogger(__name__)


class SourceValidationResult(NamedTuple):
    answer_text: str     # answer text — returned unchanged
    source_url: str      # authoritative Groww URL (from top chunk metadata)
    source_title: str    # page title from top chunk metadata
    ingestion_date: str  # ingestion date from top chunk metadata


def validate_source(
    answer: str,
    chunks: list[RetrievedChunk],
) -> SourceValidationResult:
    """
    Extract source metadata from the top-ranked chunk.

    The answer text is passed through UNCHANGED.  Source URL and date are
    returned as separate fields so the API response and UI can display them
    via the "View official source" button — they must not appear in the
    answer body.

    Parameters
    ----------
    answer:
        The LLM answer text (already cleaned by ``clean_answer``).
    chunks:
        Retrieved chunks sorted by score descending.

    Returns
    -------
    SourceValidationResult
        ``answer_text`` is the original answer unchanged.
        ``source_url``, ``source_title``, ``ingestion_date`` come from
        the top-ranked chunk.
    """
    if not chunks:
        logger.warning("source_validator: no chunks available — source metadata empty")
        return SourceValidationResult(
            answer_text=answer,
            source_url="",
            source_title="",
            ingestion_date="",
        )

    top = chunks[0]
    logger.debug(
        "source_validator: using top chunk url='%s' date='%s'",
        top.source_url,
        top.ingestion_date,
    )
    return SourceValidationResult(
        answer_text=answer,          # ← answer returned as-is, no URL appended
        source_url=top.source_url,
        source_title=top.source_title,
        ingestion_date=top.ingestion_date,
    )
