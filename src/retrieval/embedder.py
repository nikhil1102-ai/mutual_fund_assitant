"""
embedder.py — Sentence-Transformer embedding wrapper for Phase 2.

Wraps ``sentence-transformers/all-MiniLM-L6-v2`` to produce 384-dimensional
float vectors for both batch and single-text inputs.

Usage
-----
    from src.retrieval.embedder import Embedder

    embedder = Embedder()
    vector = embedder.encode_single("What is the expense ratio?")
    # → list[float] of length 384

    vectors = embedder.encode(["text 1", "text 2"])
    # → list[list[float]], each of length 384
"""
from __future__ import annotations

import logging
from functools import lru_cache

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
_EXPECTED_DIM = 384


class Embedder:
    """
    Thin wrapper around a ``SentenceTransformer`` model.

    Parameters
    ----------
    model_name:
        HuggingFace model identifier.  Defaults to
        ``sentence-transformers/all-MiniLM-L6-v2`` (384-dim, ~80 MB).
    """

    def __init__(self, model_name: str = _DEFAULT_MODEL) -> None:
        logger.info("embedder: loading model '%s' …", model_name)
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        logger.info("embedder: model loaded — expected dim=%d", _EXPECTED_DIM)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def encode(self, texts: list[str]) -> list[list[float]]:
        """
        Encode a batch of texts into 384-dim float vectors.

        Parameters
        ----------
        texts:
            List of raw text strings to encode.

        Returns
        -------
        list[list[float]]
            One 384-element float list per input text, in the same order.
        """
        if not texts:
            return []

        logger.debug("embedder: encoding %d text(s)", len(texts))
        raw = self.model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=False,
            normalize_embeddings=True,   # unit-length → cosine sim = dot product
        )
        vectors = raw.tolist()
        # Sanity-check dimension on first call
        if vectors and len(vectors[0]) != _EXPECTED_DIM:
            logger.warning(
                "embedder: unexpected vector dimension %d (expected %d)",
                len(vectors[0]),
                _EXPECTED_DIM,
            )
        return vectors

    def encode_single(self, text: str) -> list[float]:
        """
        Convenience wrapper — encode a single text into a 384-dim vector.

        Parameters
        ----------
        text:
            Raw text string.

        Returns
        -------
        list[float]
            384-element float list.
        """
        return self.encode([text])[0]


# ---------------------------------------------------------------------------
# Module-level singleton (lazy-initialised to avoid loading weights at
# import time during testing when it's not needed)
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def get_embedder(model_name: str = _DEFAULT_MODEL) -> Embedder:
    """
    Return a cached :class:`Embedder` instance for *model_name*.

    The first call loads the model weights; subsequent calls return the
    already-initialised instance immediately.
    """
    return Embedder(model_name=model_name)
