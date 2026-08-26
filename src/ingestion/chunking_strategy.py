"""
chunking_strategy.py — Post-normalization chunking strategy decision.

**Chunking strategy is NOT pre-decided.**

Once all scheme pages have been fetched, parsed, and normalized into clean
text, this module reviews the actual corpus and decides the optimal chunking
policy — before any chunking happens.

Decision basis:
  - Observed document length distribution
  - Structural consistency (headings / sections vs. flat text)
  - Density of short fact-like fields (expense ratio, exit load, etc.)
    vs. longer prose paragraphs
  - Duplication / boilerplate patterns across the 10 pages

Output: :class:`ChunkingPolicy` persisted to
  ``data/processed/chunking_policy.json``
"""
from __future__ import annotations

import json
import logging
import re
import statistics
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_PROCESSED_DIR = _PROJECT_ROOT / "data" / "processed"
_POLICY_PATH = _PROCESSED_DIR / "chunking_policy.json"

# ---------------------------------------------------------------------------
# ChunkingPolicy dataclass
# ---------------------------------------------------------------------------

@dataclass
class ChunkingPolicy:
    """
    Describes the chunking approach decided by :func:`decide_chunking_strategy`.

    Fields
    ------
    method:
        ``"recursive_character"`` — split on character count with overlap;
        ``"sentence_window"``     — group N sentences per chunk;
        ``"section_aware"``       — split on structural boundaries (headings/
                                    blank-line delimiters) then size-limit.
    chunk_size:
        Target chunk size in *characters* (relevant for ``recursive_character``
        and ``section_aware``).  ``None`` for ``sentence_window``.
    chunk_overlap:
        Overlap in characters between adjacent chunks.  ``None`` for
        ``sentence_window``.
    sentences_per_chunk:
        Number of sentences per chunk (only for ``sentence_window``).
    rationale:
        Human-readable explanation of why this policy was chosen.
    decided_at:
        ISO-8601 UTC timestamp of the decision.
    corpus_stats:
        Key corpus statistics used to drive the decision (stored for audit).
    """
    method: Literal["recursive_character", "sentence_window", "section_aware"]
    chunk_size: int | None
    chunk_overlap: int | None
    sentences_per_chunk: int | None
    rationale: str
    decided_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    corpus_stats: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Internal analysis helpers
# ---------------------------------------------------------------------------

# Heuristic keywords that signal short fact-like fields
_FACT_KEYWORDS = [
    "expense ratio", "exit load", "minimum sip", "minimum investment",
    "benchmark", "riskometer", "risk level", "fund category", "fund type",
    "nav", "aum", "fund size", "lock-in", "80c",
]

# Pattern that indicates a structural section boundary
_SECTION_HEADING_RE = re.compile(
    r"^([A-Z][A-Za-z\s&\-]{2,60})\s*$|^[#]{1,3}\s+.+$",
    re.MULTILINE,
)


def _compute_corpus_stats(texts: list[str]) -> dict[str, Any]:
    """Derive key statistics from the normalized corpus."""
    lengths = [len(t) for t in texts]
    word_counts = [len(t.split()) for t in texts]

    # Count fact-like lines
    fact_line_counts: list[int] = []
    prose_line_counts: list[int] = []
    section_counts: list[int] = []

    for text in texts:
        lines = text.splitlines()
        fact_lines = sum(
            1 for ln in lines
            if any(kw in ln.lower() for kw in _FACT_KEYWORDS)
        )
        fact_line_counts.append(fact_lines)
        prose_lines = sum(1 for ln in lines if len(ln.split()) > 15)
        prose_line_counts.append(prose_lines)
        sections = len(_SECTION_HEADING_RE.findall(text))
        section_counts.append(sections)

    return {
        "num_documents": len(texts),
        "char_length_min": min(lengths),
        "char_length_max": max(lengths),
        "char_length_mean": round(statistics.mean(lengths), 1),
        "char_length_stdev": round(statistics.stdev(lengths) if len(lengths) > 1 else 0, 1),
        "word_count_mean": round(statistics.mean(word_counts), 1),
        "avg_fact_lines_per_doc": round(statistics.mean(fact_line_counts), 1),
        "avg_prose_lines_per_doc": round(statistics.mean(prose_line_counts), 1),
        "avg_section_headings_per_doc": round(statistics.mean(section_counts), 1),
        "total_fact_lines": sum(fact_line_counts),
        "total_prose_lines": sum(prose_line_counts),
    }


def _select_method_and_params(stats: dict[str, Any]) -> tuple[
    Literal["recursive_character", "sentence_window", "section_aware"],
    int | None,
    int | None,
    int | None,
    str,
]:
    """
    Apply decision rules to corpus statistics and return
    ``(method, chunk_size, chunk_overlap, sentences_per_chunk, rationale)``.

    Decision logic
    --------------
    1. If average section headings ≥ 5 AND average prose lines are low
       relative to fact lines → ``section_aware`` (respect page structure).

    2. Else if fact lines >> prose lines (ratio > 2:1) across all docs
       → ``sentence_window`` (short factual snippets need small windows).

    3. Otherwise → ``recursive_character`` with chunk_size derived from
       the mean document length / expected retrieval granularity.
    """
    n_sections = stats["avg_section_headings_per_doc"]
    fact_lines = stats["avg_fact_lines_per_doc"]
    prose_lines = stats["avg_prose_lines_per_doc"]
    mean_len = stats["char_length_mean"]

    # Rule 1: well-structured pages
    if n_sections >= 5 and prose_lines <= fact_lines:
        method: Literal["recursive_character", "sentence_window", "section_aware"] = "section_aware"
        # Target chunk ≈ 600 chars so each section chunk fits in a single passage
        chunk_size = 600
        chunk_overlap = 60
        sentences_per_chunk = None
        rationale = (
            f"The corpus shows {n_sections:.1f} structural section headings per document on average "
            f"and fact-dense content ({fact_lines:.1f} fact lines vs {prose_lines:.1f} prose lines). "
            f"Section-aware splitting respects page structure, keeping related fact fields together "
            f"(e.g. expense ratio + exit load within one 'Key Facts' section). "
            f"Chunk size {chunk_size} chars with {chunk_overlap} chars overlap."
        )

    # Rule 2: extremely fact-heavy, short prose
    elif fact_lines > 0 and (prose_lines / max(fact_lines, 1)) < 0.5:
        method = "sentence_window"
        chunk_size = None
        chunk_overlap = None
        sentences_per_chunk = 3
        rationale = (
            f"The corpus is fact-dense with very little long prose "
            f"({fact_lines:.1f} fact lines vs {prose_lines:.1f} prose lines per doc). "
            f"Sentence-window chunking with {sentences_per_chunk} sentences keeps individual "
            f"factual statements (expense ratio, exit load) within a single retrievable chunk."
        )

    # Rule 3: mixed / prose-heavy — recursive character split
    else:
        method = "recursive_character"
        # Tune chunk_size to ~15 % of mean document length, clamped to [400, 800]
        raw_size = int(mean_len * 0.15)
        chunk_size = max(400, min(800, raw_size))
        chunk_overlap = max(40, chunk_size // 10)
        sentences_per_chunk = None
        rationale = (
            f"Documents have mixed content (mean length {mean_len:.0f} chars, "
            f"{fact_lines:.1f} fact lines and {prose_lines:.1f} prose lines per doc). "
            f"Recursive character splitting with chunk_size={chunk_size} and "
            f"overlap={chunk_overlap} balances retrieval granularity against context richness."
        )

    return method, chunk_size, chunk_overlap, sentences_per_chunk, rationale


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def decide_chunking_strategy(processed_texts: list[str]) -> ChunkingPolicy:
    """
    Review the normalized corpus and decide the chunking policy.

    This function **must** be called only after all scheme pages have been
    fetched, parsed, and normalized — not before.

    Parameters
    ----------
    processed_texts:
        List of clean text strings from ``data/processed/*.txt``
        (one per scheme page).

    Returns
    -------
    ChunkingPolicy
        The decided policy, also persisted to
        ``data/processed/chunking_policy.json``.

    Raises
    ------
    ValueError
        If ``processed_texts`` is empty.
    """
    if not processed_texts:
        raise ValueError("processed_texts must not be empty — run fetch+parse first.")

    logger.info(
        "chunking_strategy: reviewing %d normalized documents …", len(processed_texts)
    )

    stats = _compute_corpus_stats(processed_texts)
    logger.info("chunking_strategy: corpus stats = %s", stats)

    method, chunk_size, chunk_overlap, sentences_per_chunk, rationale = _select_method_and_params(stats)

    policy = ChunkingPolicy(
        method=method,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        sentences_per_chunk=sentences_per_chunk,
        rationale=rationale,
        corpus_stats=stats,
    )

    logger.info(
        "chunking_strategy: decided method=%s, chunk_size=%s, overlap=%s",
        method, chunk_size, chunk_overlap,
    )

    _persist_policy(policy)
    return policy


def _persist_policy(policy: ChunkingPolicy) -> None:
    """Persist the chunking policy to ``data/processed/chunking_policy.json``."""
    _PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    policy_dict = asdict(policy)
    _POLICY_PATH.write_text(
        json.dumps(policy_dict, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("chunking_strategy: policy persisted → %s", _POLICY_PATH)


def load_policy() -> ChunkingPolicy:
    """
    Load the previously decided :class:`ChunkingPolicy` from disk.

    Raises
    ------
    FileNotFoundError
        If ``chunking_policy.json`` has not been generated yet (run
        ``decide_chunking_strategy`` first).
    """
    if not _POLICY_PATH.exists():
        raise FileNotFoundError(
            f"Chunking policy not found at '{_POLICY_PATH}'. "
            "Run the ingestion pipeline first."
        )
    data = json.loads(_POLICY_PATH.read_text(encoding="utf-8"))
    return ChunkingPolicy(**data)
