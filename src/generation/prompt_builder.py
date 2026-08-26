"""
prompt_builder.py — Phase 4: LLM Prompt Assembly

Assembles the system prompt (containing all 7 STRICT RULES) and the
user-facing message (containing the injected context chunks) in the
format expected by the Groq chat-completion API.
"""
from __future__ import annotations

import re

from src.retrieval.vector_store import RetrievedChunk

# ──────────────────────────────────────────────────────────────────────────────
# System prompt — 7 STRICT RULES
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a facts-only mutual fund information assistant.
You answer questions about exactly 10 mutual fund schemes from
ICICI Prudential Mutual Fund and Nippon India Mutual Fund.

STRICT RULES:
1. Answer ONLY using the information in the provided context chunks.
2. Do NOT use your pretrained knowledge to fill in missing information.
3. If the EXACT figure (NAV, exit load, expense ratio, AUM, etc.) appears in the
   context — even as a number like ₹22.40 or 0.88% — you MUST state it directly.
   Only respond "I could not verify this information from the available approved
   sources." when the figure is genuinely absent from ALL context chunks.
4. Keep your answer to a maximum of 3 sentences.
5. Do NOT provide investment advice, recommendations, or opinions.
6. Do NOT compare, rank, or predict performance between schemes.
7. Do NOT repeat or store any personally identifiable information.
8. Do NOT include any URLs, hyperlinks, source citations, or "Last updated"
   dates in your answer. The UI already shows the source link separately.

IMPORTANT: The context chunks contain real fund data (NAV, exit load, expense
ratio, AUM, minimum SIP, benchmark, etc.). Read all chunks carefully and quote
the exact figures you find. Do NOT say you cannot find information if it is
visible anywhere in the context."""

# Regex to strip bare http(s) URLs from chunk text before sending to LLM
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)

# Patterns that indicate a source/date line appended by the LLM.
# Intentionally broad — matches 'Source:' with ANY trailing content
# (URL, plain text, or empty) and 'Last updated...' in any form.
_SOURCE_LINE_RE = re.compile(
    r"Source:\s*\S*"  # "Source: https://..." or "Source: mf.nippon..."
    r"|Last\s+updated\s+from\s+sources?:.*"  # "Last updated from sources: ..."
    r"|Last\s+updated:.*",                   # "Last updated: ..."
    re.IGNORECASE,
)


# ──────────────────────────────────────────────────────────────────────────────
# Context injection helpers
# ──────────────────────────────────────────────────────────────────────────────

def _format_chunk(index: int, chunk: RetrievedChunk, max_chars: int = 1200) -> str:
    """
    Format a single retrieved chunk into the numbered source block:

        [Source {i}: {source_title} | {ingestion_date}]
        {chunk_content}

    ``max_chars`` limits each chunk's text to prevent 413 Request-Too-Large
    errors from the upstream LLM API (default 1200 chars ≈ ~300 tokens).
    Raised from 400 to 1200 so complete FAQ Q&A pairs — which contain exact
    fund figures such as NAV, exit load, AUM, and expense ratio — are fully
    passed to the LLM without truncation.
    """
    source_title = chunk.source_title or "Mutual Fund Scheme Page"
    ingestion_date = chunk.ingestion_date or "unknown"
    # Strip URLs from chunk text — the LLM has a tendency to parrot any
    # URLs it sees in the context and append them as "Source:" citations.
    text = _URL_RE.sub("", chunk.text).strip()
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0] + "…"  # truncate on word boundary
    return (
        f"[Source {index}: {source_title} | {ingestion_date}]\n"
        f"{text}"
    )


def _build_context(chunks: list[RetrievedChunk]) -> str:
    """
    Concatenate all formatted chunks into a single context block,
    separated by blank lines.
    """
    return "\n\n".join(_format_chunk(i + 1, chunk) for i, chunk in enumerate(chunks))


def clean_answer(raw: str) -> str:
    """
    Post-process the raw LLM answer to remove any source citations or
    "Last updated" date lines the model appended despite instructions.

    Uses two passes:
      1. Inline regex — removes ``Source: ...`` and ``Last updated...``
         patterns wherever they appear in a sentence.
      2. Line filter — drops any line that is *only* citation noise
         (e.g. a standalone "Source: https://..." line).
    """
    # Pass 1: remove inline occurrences
    cleaned = _SOURCE_LINE_RE.sub("", raw)

    # Pass 2: drop lines that became empty or whitespace-only after pass 1,
    # or lines that still start with citation keywords (belt-and-suspenders).
    _CITATION_LINE_START = re.compile(
        r"^\s*(source:|last\s+updated)", re.IGNORECASE
    )
    lines = cleaned.splitlines()
    kept = [
        line for line in lines
        if line.strip() and not _CITATION_LINE_START.match(line)
    ]
    cleaned = " ".join(kept)  # re-join as single paragraph

    # Collapse multiple spaces left by substitutions
    cleaned = re.sub(r" {2,}", " ", cleaned).strip()
    return cleaned


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def build_prompt(
    user_query: str,
    chunks: list[RetrievedChunk],
    scheme_name: str = "",
    amc_name: str = "",
) -> list[dict]:
    """
    Assemble the messages list for a Groq chat-completion call.

    Parameters
    ----------
    user_query:
        The validated user query (already passed through Phase 3).
    chunks:
        Retrieved chunks from the vector store (Phase 2).  May be empty
        if no chunks passed the relevance threshold — the system prompt
        instructs the LLM to return the standard fallback string in that case.
    scheme_name:
        Canonical name of the resolved scheme (for grounding context).
    amc_name:
        AMC name of the resolved scheme (for grounding context).

    Returns
    -------
    list[dict]
        A two-element messages list::

            [
                {"role": "system", "content": <system_prompt>},
                {"role": "user",   "content": <user_message>},
            ]

        Ready to be passed to ``groq.chat.completions.create(messages=...)``.
    """
    # Build the user message: optional scheme header + context + question
    context_block = _build_context(chunks) if chunks else "(No context chunks retrieved.)"

    scheme_header = ""
    if scheme_name and amc_name:
        scheme_header = f"Scheme: {scheme_name} | AMC: {amc_name}\n\n"
    elif scheme_name:
        scheme_header = f"Scheme: {scheme_name}\n\n"

    user_message = (
        f"{scheme_header}"
        f"CONTEXT:\n{context_block}\n\n"
        f"QUESTION: {user_query}"
    )

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
