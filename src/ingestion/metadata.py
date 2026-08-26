"""
metadata.py — Chunk metadata tagging for the ingestion pipeline.

Every chunk produced by chunker.py must carry all 10 metadata fields
defined in the Phase 1 spec before it is handed off to the vector store.

FAQ-category auto-tagging uses keyword heuristics (no LLM call).
"""
from __future__ import annotations

import hashlib
import logging
import re
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# FAQ Category definitions
# ---------------------------------------------------------------------------

# Priority-ordered list of (category, trigger_keywords, use_word_boundary).
# When use_word_boundary=True, keywords are matched as whole words only.
_FAQ_CATEGORY_RULES: list[tuple[str, list[str], bool]] = [
    (
        "elss_lockin",
        ["lock-in", "lock in", "elss", "80c", "tax saver", "tax saving"],
        False,
    ),
    (
        "expense_ratio",
        ["expense ratio", "ter", "total expense ratio"],
        True,   # use word boundary so 'riskometer' (contains 'ter') doesn't match
    ),
    (
        "exit_load",
        ["exit load", "redemption charge", "exit charges"],
        False,
    ),
    (
        "minimum_investment",
        [
            "minimum sip", "minimum investment", "min sip",
            "min investment", "min lump", "minimum lump",
        ],
        False,
    ),
    (
        "riskometer",
        ["riskometer", "risk level", "very high risk", "high risk", "moderately high"],
        False,
    ),
    (
        "benchmark",
        ["benchmark", "nifty", "bse", "sensex", "index fund tracks"],
        False,
    ),
    (
        "scheme_objective",
        [
            "investment objective", "scheme objective",
            "fund objective", "the scheme seeks",
        ],
        False,
    ),
    (
        "statement_download",
        [
            "statement", "capital gains", "account statement",
            "cams", "kfintech", "download statement",
        ],
        False,
    ),
]

_FALLBACK_CATEGORY = "general"


# ---------------------------------------------------------------------------
# ChunkDocument dataclass  (the canonical chunk representation)
# ---------------------------------------------------------------------------

@dataclass
class ChunkDocument:
    """
    A single chunk ready to be stored in ChromaDB.

    All 10 fields are guaranteed to be present; ``faq_category`` is
    auto-tagged from keyword heuristics.
    """
    chunk_id: str           # UUID v4
    amc_name: str           # From schemes.py registry
    scheme_name: str        # From schemes.py registry
    scheme_identifier: str  # Slug (primary key in the scheme registry)
    faq_category: str       # Auto-tagged category (see _FAQ_CATEGORY_RULES)
    source_url: str         # Groww URL from schemes.py
    source_title: str       # Parsed <title> from the fetched page
    document_type: str      # Always "scheme_page"
    ingestion_date: str     # ISO-8601 date string (UTC)
    content_hash: str       # SHA-256 hex digest of the chunk text
    text: str               # The actual chunk content


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auto_tag_category(chunk_text: str) -> str:
    """
    Return the FAQ category for *chunk_text* based on keyword heuristics.

    Matching is case-insensitive.  When ``use_word_boundary`` is True for a
    rule, keywords are matched as whole words (e.g. ``\\bter\\b`` so that
    'riskometer' does not trigger the expense_ratio rule).
    Returns ``"general"`` if no rule matches.
    """
    lower = chunk_text.lower()
    for category, keywords, use_word_boundary in _FAQ_CATEGORY_RULES:
        for kw in keywords:
            if use_word_boundary:
                # Escape and wrap in word-boundary anchors
                pattern = r"\b" + re.escape(kw) + r"\b"
                if re.search(pattern, lower):
                    return category
            else:
                if kw in lower:
                    return category
    return _FALLBACK_CATEGORY


def _content_hash(text: str) -> str:
    """Return the SHA-256 hex digest of *text* (UTF-8 encoded)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _utc_date() -> str:
    """Return today's UTC date as an ISO-8601 date string (``YYYY-MM-DD``)."""
    return datetime.now(timezone.utc).date().isoformat()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def tag_metadata(
    chunk_text: str,
    scheme_identifier: str,
    amc_name: str,
    scheme_name: str,
    source_url: str,
    source_title: str,
    ingestion_date: Optional[str] = None,
) -> ChunkDocument:
    """
    Produce a fully-tagged :class:`ChunkDocument` for a single chunk.

    Parameters
    ----------
    chunk_text:
        The raw text content of the chunk.
    scheme_identifier:
        Scheme slug (e.g. ``"icici-flexicap"``).
    amc_name:
        Full AMC name (e.g. ``"ICICI Prudential Mutual Fund"``).
    scheme_name:
        Canonical scheme name (e.g. ``"ICICI Prudential Flexicap Fund – Direct Growth"``).
    source_url:
        Groww URL for the scheme.
    source_title:
        The ``<title>`` tag text from the fetched page.
    ingestion_date:
        Override the ingestion date (ISO-8601 ``YYYY-MM-DD``).  Defaults to
        today's UTC date.

    Returns
    -------
    ChunkDocument
        Fully-tagged chunk with all 10 metadata fields populated.
    """
    category = _auto_tag_category(chunk_text)

    doc = ChunkDocument(
        chunk_id=str(uuid.uuid4()),
        amc_name=amc_name,
        scheme_name=scheme_name,
        scheme_identifier=scheme_identifier,
        faq_category=category,
        source_url=source_url,
        source_title=source_title,
        document_type="scheme_page",
        ingestion_date=ingestion_date or _utc_date(),
        content_hash=_content_hash(chunk_text),
        text=chunk_text,
    )

    logger.debug(
        "metadata: tagged chunk_id=%s scheme=%s category=%s len=%d",
        doc.chunk_id,
        scheme_identifier,
        category,
        len(chunk_text),
    )

    return doc


def tag_all_chunks(
    chunks: list[str],
    scheme_identifier: str,
    amc_name: str,
    scheme_name: str,
    source_url: str,
    source_title: str,
    ingestion_date: Optional[str] = None,
) -> list[ChunkDocument]:
    """
    Tag an entire list of chunk texts for a single scheme.

    Parameters
    ----------
    chunks:
        List of raw chunk text strings (from chunker.py).
    scheme_identifier:
        Scheme slug.
    amc_name:
        Full AMC name.
    scheme_name:
        Canonical scheme name.
    source_url:
        Groww URL.
    source_title:
        Page ``<title>`` text.
    ingestion_date:
        Optional ingestion date override.

    Returns
    -------
    list[ChunkDocument]
        One :class:`ChunkDocument` per input chunk, in order.
    """
    date = ingestion_date or _utc_date()
    docs = [
        tag_metadata(
            chunk_text=chunk,
            scheme_identifier=scheme_identifier,
            amc_name=amc_name,
            scheme_name=scheme_name,
            source_url=source_url,
            source_title=source_title,
            ingestion_date=date,
        )
        for chunk in chunks
    ]
    logger.info(
        "metadata: tagged %d chunks for scheme '%s'", len(docs), scheme_identifier
    )
    return docs


def chunk_document_to_dict(doc: ChunkDocument) -> dict:
    """Convert a :class:`ChunkDocument` to a plain dict (JSON-serializable)."""
    return asdict(doc)
