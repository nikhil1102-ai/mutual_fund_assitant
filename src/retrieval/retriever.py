"""
retriever.py — 5-step retrieval pipeline for Phase 2.

Given a natural-language query and optional scheme/AMC context, this module:

  1. Embeds the query → 384-dim vector
  2. Searches ChromaDB for TOP_K × 2 candidates
  3. Applies metadata filters (scheme_identifier, amc_name, faq_category)
  4. Discards chunks below the relevance threshold
  5. Returns up to TOP_K chunks sorted by score descending

Usage
-----
    from src.retrieval.retriever import Retriever

    retriever = Retriever()
    chunks = retriever.retrieve(
        query="What is the expense ratio of ICICI Prudential Flexicap Fund?",
        scheme_identifier="icici-flexicap",
    )
    # → list[RetrievedChunk], empty if nothing passes the threshold
"""
from __future__ import annotations

import logging
from typing import Optional

from src.config.settings import get_settings
from src.retrieval.embedder import Embedder, get_embedder
from src.retrieval.vector_store import RetrievedChunk, VectorStore

logger = logging.getLogger(__name__)


class Retriever:
    """
    Orchestrates the 5-step retrieval pipeline.

    Parameters
    ----------
    embedder:
        An :class:`~src.retrieval.embedder.Embedder` instance.  If ``None``,
        the module-level cached embedder is used.
    vector_store:
        A :class:`~src.retrieval.vector_store.VectorStore` instance.  If
        ``None``, a new store is created using the path from ``settings``.
    top_k:
        Maximum number of chunks to return.  Defaults to
        ``settings.vector_db_top_k``.
    relevance_threshold:
        Minimum cosine similarity for a chunk to be kept.  Defaults to
        ``settings.relevance_threshold``.
    """

    def __init__(
        self,
        embedder: Optional[Embedder] = None,
        vector_store: Optional[VectorStore] = None,
        top_k: Optional[int] = None,
        relevance_threshold: Optional[float] = None,
    ) -> None:
        settings = get_settings()
        self._embedder: Embedder = embedder or get_embedder(settings.embedding_model)
        self._vector_store: VectorStore = vector_store or VectorStore(
            path=settings.vector_db_path
        )
        self._top_k: int = top_k if top_k is not None else settings.vector_db_top_k
        self._threshold: float = (
            relevance_threshold
            if relevance_threshold is not None
            else settings.relevance_threshold
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def retrieve(
        self,
        query: str,
        scheme_identifier: Optional[str] = None,
        amc_name: Optional[str] = None,
        faq_category: Optional[str] = None,
    ) -> list[RetrievedChunk]:
        """
        Run the 5-step retrieval pipeline and return relevant chunks.

        Parameters
        ----------
        query:
            The raw user query string.
        scheme_identifier:
            If provided, restrict results to chunks from this scheme slug
            (e.g. ``"icici-flexicap"``).
        amc_name:
            If provided (and ``scheme_identifier`` is not), restrict results
            to chunks from this AMC.
        faq_category:
            If provided, *prefer* chunks with this FAQ category (post-filter
            soft preference — not a hard filter).

        Returns
        -------
        list[RetrievedChunk]
            Up to ``top_k`` chunks sorted by cosine similarity descending.
            Returns an empty list if no chunks meet the relevance threshold.
        """
        # ── Step 1: Embed query ───────────────────────────────────────────
        logger.debug("retriever: embedding query (%d chars)", len(query))
        query_vector = self._embedder.encode_single(query)

        # ── Step 2: Broad vector search ───────────────────────────────────
        candidate_count = self._top_k * 2
        # Push scheme_identifier filter into ChromaDB so the search is
        # scoped to this scheme from the start — avoids missing relevant
        # chunks when the global top-K is dominated by other schemes.
        chroma_where = None
        if scheme_identifier:
            chroma_where = {"scheme_identifier": scheme_identifier}
        elif amc_name:
            chroma_where = {"amc_name": amc_name}

        candidates = self._vector_store.query(
            embedding=query_vector,
            n_results=candidate_count,
            where=chroma_where,
        )
        logger.debug("retriever: %d candidate(s) from vector search", len(candidates))

        # ── Step 3: Metadata filter (Python-level for faq_category only) ──
        # scheme_identifier / amc_name are already applied in the ChromaDB
        # where-clause above; no need to re-filter here.

        # Soft preference for faq_category: sort matching chunks first
        if faq_category:
            matching = [c for c in candidates if c.faq_category == faq_category]
            others = [c for c in candidates if c.faq_category != faq_category]
            candidates = matching + others
            logger.debug(
                "retriever: faq_category='%s' — %d preferred, %d others",
                faq_category,
                len(matching),
                len(others),
            )

        # ── Step 4: Threshold filter ──────────────────────────────────────
        # cosine_distance > (1 - threshold) ↔ score < threshold
        before = len(candidates)
        candidates = [c for c in candidates if c.score >= self._threshold]
        logger.debug(
            "retriever: %d → %d chunk(s) after threshold filter (threshold=%.2f)",
            before,
            len(candidates),
            self._threshold,
        )

        # ── Step 5: Return top TOP_K sorted by score ──────────────────────
        candidates.sort(key=lambda c: c.score, reverse=True)
        result = candidates[: self._top_k]

        logger.info(
            "retriever: query='%s…' → %d chunk(s) returned (top score=%.3f)",
            query[:60],
            len(result),
            result[0].score if result else 0.0,
        )
        return result
