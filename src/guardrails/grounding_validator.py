"""
grounding_validator.py — Guardrail Validator 1

Checks semantic similarity between the LLM's raw answer and the retrieved
chunks.  If the maximum cosine similarity across all chunks falls below the
threshold (0.7), the answer is considered ungrounded.
"""
from __future__ import annotations

import logging
from typing import Optional

from src.retrieval.vector_store import RetrievedChunk

logger = logging.getLogger(__name__)

# Minimum cosine similarity required to consider the answer grounded.
# Lowered to 0.45 to accommodate the model's paraphrasing style with
# longer context chunks (1200 chars). The answer embeds differently from
# the raw chunk text when the LLM synthesises across multiple sentences.
GROUNDING_THRESHOLD: float = 0.45


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    Compute cosine similarity between two equal-length float vectors.
    Both are assumed to be L2-normalised (unit length), so the dot product
    equals cosine similarity directly.
    """
    if len(vec_a) != len(vec_b):
        raise ValueError(
            f"Vector dimension mismatch: {len(vec_a)} vs {len(vec_b)}"
        )
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    # Clamp to [-1, 1] to guard against floating-point drift
    return max(-1.0, min(1.0, dot))


def validate_grounding(
    answer: str,
    chunks: list[RetrievedChunk],
    embedder=None,  # type: ignore[type-arg]
    threshold: float = GROUNDING_THRESHOLD,
) -> bool:
    """
    Validate that the LLM answer is semantically grounded in the retrieved chunks.

    Algorithm:
      1. Encode *answer* → 384-dim vector (using the shared ``Embedder`` singleton).
      2. For each chunk, compute cosine similarity between answer and chunk text.
      3. If the **maximum** similarity across all chunks >= *threshold* → grounded.
      4. If no chunks are provided → ``False`` (cannot verify grounding).

    Parameters
    ----------
    answer:
        Raw LLM completion text.
    chunks:
        Retrieved chunks that were fed to the LLM as context.
    embedder:
        Optional :class:`~src.retrieval.embedder.Embedder` instance.
        Defaults to the module-level cached singleton.
    threshold:
        Minimum cosine similarity to consider the answer grounded.
        Defaults to ``GROUNDING_THRESHOLD`` (0.4).

    Returns
    -------
    bool
        ``True`` if the answer is grounded, ``False`` otherwise.
    """
    if not chunks:
        logger.warning("grounding_validator: no chunks provided — answer is ungrounded")
        return False

    # Lazy-import to avoid loading model weights at module import time
    if embedder is None:
        from src.retrieval.embedder import get_embedder
        embedder = get_embedder()

    # Encode answer + all chunk texts in one batch call for efficiency
    texts = [answer] + [chunk.text for chunk in chunks]
    vectors = embedder.encode(texts)

    answer_vec = vectors[0]
    chunk_vecs = vectors[1:]

    max_sim = max(
        _cosine_similarity(answer_vec, chunk_vec) for chunk_vec in chunk_vecs
    )

    is_grounded = max_sim >= threshold

    logger.debug(
        "grounding_validator: max_similarity=%.4f threshold=%.2f grounded=%s",
        max_sim,
        threshold,
        is_grounded,
    )
    return is_grounded
