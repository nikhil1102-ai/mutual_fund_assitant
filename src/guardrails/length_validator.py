"""
length_validator.py — Guardrail Validator 3

Ensures the answer body is no more than 3 sentences.  The "Source:" and
"Last updated:" trailer lines are excluded from the sentence count.
If over the limit, the body is truncated to the first 3 sentences and the
trailer lines are re-appended.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

MAX_SENTENCES: int = 3

# Sentence boundary: period / exclamation / question followed by
# whitespace or end-of-string.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|(?<=[.!?])$")

# Lines that are metadata trailers (excluded from the sentence count)
_TRAILER_PATTERN = re.compile(
    r"^(Source:|Last updated from sources:)", re.MULTILINE | re.I
)


@dataclass
class LengthValidationResult:
    answer_text: str     # possibly truncated answer
    sentence_count: int  # number of body sentences in the *original* text
    was_truncated: bool  # True if truncation was applied


def _split_body_and_trailers(text: str) -> tuple[str, str]:
    """
    Split the answer into:
    - ``body``    — the factual answer text
    - ``trailers``— the Source: / Last updated: lines
    """
    lines = text.splitlines()
    body_lines: list[str] = []
    trailer_lines: list[str] = []
    in_trailer = False

    for line in lines:
        if _TRAILER_PATTERN.match(line):
            in_trailer = True
        if in_trailer:
            trailer_lines.append(line)
        else:
            body_lines.append(line)

    body = "\n".join(body_lines).strip()
    trailers = "\n".join(trailer_lines).strip()
    return body, trailers


def _split_sentences(body: str) -> list[str]:
    """
    Split *body* text into individual sentences.

    Uses a boundary pattern that splits after `.`, `!`, or `?` followed
    by whitespace or end-of-string, while preserving the sentence-ending
    punctuation with the preceding sentence.
    """
    if not body:
        return []

    # Split keeping delimiters attached to previous sentence
    parts = re.split(r"(?<=[.!?])\s+", body.strip())
    # Filter out empty strings that can arise from the split
    return [p.strip() for p in parts if p.strip()]


def validate_length(answer: str) -> LengthValidationResult:
    """
    Validate that the answer body contains at most :data:`MAX_SENTENCES`
    (3) sentences.

    If the body exceeds the limit:
      1. Truncate to the first 3 sentences.
      2. Re-append the original Source: / Last updated: trailer lines.

    Parameters
    ----------
    answer:
        The full answer text (may include Source: / Last updated: lines).

    Returns
    -------
    LengthValidationResult
        Contains the (possibly truncated) answer text, original sentence
        count, and a flag indicating whether truncation was applied.
    """
    body, trailers = _split_body_and_trailers(answer)
    sentences = _split_sentences(body)
    original_count = len(sentences)

    if original_count <= MAX_SENTENCES:
        logger.debug(
            "length_validator: %d sentence(s) — within limit", original_count
        )
        return LengthValidationResult(
            answer_text=answer,
            sentence_count=original_count,
            was_truncated=False,
        )

    # Truncate to first MAX_SENTENCES sentences
    truncated_body = " ".join(sentences[:MAX_SENTENCES])
    # Ensure the truncated body ends with a full stop
    if truncated_body and truncated_body[-1] not in ".!?":
        truncated_body += "."

    new_answer = truncated_body
    if trailers:
        new_answer += f"\n{trailers}"

    logger.debug(
        "length_validator: truncated %d → %d sentence(s)",
        original_count,
        MAX_SENTENCES,
    )
    return LengthValidationResult(
        answer_text=new_answer,
        sentence_count=original_count,
        was_truncated=True,
    )
