"""
vector_store.py — ChromaDB wrapper for Phase 2.

Provides a clean interface over a persistent ChromaDB collection named
``"mutual_fund_faq"`` using cosine distance.

Public API
----------
    vs = VectorStore(path="./data/vectordb")
    vs.add_chunks(docs)          # Upsert ChunkDocuments
    vs.query(embedding, n=5)     # Return top-N RetrievedChunks
    vs.delete_by_scheme("...")   # Remove all chunks for one scheme
    vs.count()                   # Total chunk count in collection
    vs.health_check()            # True if the collection is reachable
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from src.ingestion.metadata import ChunkDocument

logger = logging.getLogger(__name__)

_COLLECTION_NAME = "mutual_fund_faq"


# ---------------------------------------------------------------------------
# Return type
# ---------------------------------------------------------------------------

@dataclass
class RetrievedChunk:
    """
    A chunk returned from a vector search, decorated with its relevance score.

    Attributes
    ----------
    chunk_id:
        UUID v4 string from the original :class:`~src.ingestion.metadata.ChunkDocument`.
    text:
        Raw chunk text content.
    score:
        Cosine similarity score in [0, 1] (higher = more similar).
        Computed as ``1 - cosine_distance`` from ChromaDB.
    metadata:
        All metadata fields stored alongside the chunk in ChromaDB (all string
        values, as ChromaDB requires scalar metadata).
    """
    chunk_id: str
    text: str
    score: float
    metadata: dict[str, str]

    # Convenience accessors -----------------------------------------------

    @property
    def scheme_identifier(self) -> str:
        return self.metadata.get("scheme_identifier", "")

    @property
    def amc_name(self) -> str:
        return self.metadata.get("amc_name", "")

    @property
    def faq_category(self) -> str:
        return self.metadata.get("faq_category", "")

    @property
    def source_url(self) -> str:
        return self.metadata.get("source_url", "")

    @property
    def source_title(self) -> str:
        return self.metadata.get("source_title", "")

    @property
    def ingestion_date(self) -> str:
        return self.metadata.get("ingestion_date", "")


# ---------------------------------------------------------------------------
# VectorStore
# ---------------------------------------------------------------------------

class VectorStore:
    """
    Persistent ChromaDB vector store for mutual fund FAQ chunks.

    Parameters
    ----------
    path:
        Filesystem path for the persistent ChromaDB storage directory.
        Defaults to ``"./data/vectordb"``.
    """

    def __init__(self, path: str = "./data/vectordb") -> None:
        # Always resolve to an absolute path so that the vector store points
        # at the exact same directory regardless of the current working
        # directory of the calling process (pre-deploy ingest vs. API
        # runtime may run from different working directories).
        resolved_path = str(Path(path).resolve())
        logger.info(
            "vector_store: initialising ChromaDB at '%s' (resolved from '%s')",
            resolved_path,
            path,
        )
        self._client = chromadb.PersistentClient(
            path=resolved_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(
            "vector_store: collection '%s' ready — %d chunk(s) stored",
            _COLLECTION_NAME,
            self._collection.count(),
        )

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------

    def add_chunks(self, chunks: list[ChunkDocument]) -> None:
        """
        Upsert a list of :class:`ChunkDocument` objects into ChromaDB.

        Uses ``upsert`` semantics — if a ``chunk_id`` already exists it is
        overwritten; otherwise a new entry is created.  This makes repeated
        ingestion runs idempotent when combined with
        :meth:`delete_by_scheme`.

        Parameters
        ----------
        chunks:
            List of fully-tagged chunk documents (output of Phase 1 pipeline).
        """
        if not chunks:
            logger.warning("vector_store: add_chunks called with empty list — nothing to do")
            return

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, str]] = []

        for doc in chunks:
            ids.append(doc.chunk_id)
            documents.append(doc.text)
            metadatas.append(
                {
                    "amc_name": doc.amc_name,
                    "scheme_name": doc.scheme_name,
                    "scheme_identifier": doc.scheme_identifier,
                    "faq_category": doc.faq_category,
                    "source_url": doc.source_url,
                    "source_title": doc.source_title,
                    "document_type": doc.document_type,
                    "ingestion_date": doc.ingestion_date,
                    "content_hash": doc.content_hash,
                }
            )

        self._collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )
        logger.info(
            "vector_store: upserted %d chunk(s) into collection '%s'",
            len(chunks),
            _COLLECTION_NAME,
        )

    def query(
        self,
        embedding: list[float],
        n_results: int = 10,
        where: Optional[dict] = None,
    ) -> list[RetrievedChunk]:
        """
        Query the vector store with a pre-computed embedding.

        Parameters
        ----------
        embedding:
            384-dim query vector (output of :class:`~src.retrieval.embedder.Embedder`).
        n_results:
            Maximum number of results to return.  Actual count may be fewer if
            the collection has less than ``n_results`` chunks.
        where:
            Optional ChromaDB metadata filter dict, e.g.
            ``{"scheme_identifier": "icici-flexicap"}``.

        Returns
        -------
        list[RetrievedChunk]
            Results sorted by cosine similarity descending (highest first).
        """
        effective_n = min(n_results, self._collection.count())
        if effective_n == 0:
            return []

        query_kwargs: dict = {
            "query_embeddings": [embedding],
            "n_results": effective_n,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            query_kwargs["where"] = where

        raw = self._collection.query(**query_kwargs)

        results: list[RetrievedChunk] = []
        ids = raw.get("ids", [[]])[0]
        documents = raw.get("documents", [[]])[0]
        metadatas = raw.get("metadatas", [[]])[0]
        distances = raw.get("distances", [[]])[0]

        for chunk_id, text, meta, distance in zip(ids, documents, metadatas, distances):
            # ChromaDB cosine distance ∈ [0, 2]; convert to similarity ∈ [-1, 1]
            score = max(0.0, 1.0 - distance)
            results.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    text=text,
                    score=score,
                    metadata=dict(meta),
                )
            )

        logger.debug(
            "vector_store: query returned %d candidate(s) (requested %d)",
            len(results),
            n_results,
        )
        return results

    def delete_by_scheme(self, scheme_identifier: str) -> None:
        """
        Remove all chunks whose ``scheme_identifier`` metadata matches.

        This is called before re-ingesting a scheme to avoid stale duplicates.

        Parameters
        ----------
        scheme_identifier:
            Scheme slug, e.g. ``"icici-flexicap"``.
        """
        try:
            self._collection.delete(where={"scheme_identifier": scheme_identifier})
            logger.info(
                "vector_store: deleted chunks for scheme '%s'", scheme_identifier
            )
        except Exception as exc:  # noqa: BLE001
            # ChromaDB raises if there are no matching docs — treat as no-op
            logger.debug(
                "vector_store: delete_by_scheme('%s') raised (may be empty): %s",
                scheme_identifier,
                exc,
            )

    def count(self) -> int:
        """Return the total number of chunks stored in the collection."""
        return self._collection.count()

    def health_check(self) -> bool:
        """
        Return ``True`` if the ChromaDB collection is reachable and queryable.

        This performs a lightweight ``.count()`` call and returns ``False`` if
        any exception is raised.
        """
        try:
            _ = self._collection.count()
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error("vector_store: health_check failed — %s", exc)
            return False
