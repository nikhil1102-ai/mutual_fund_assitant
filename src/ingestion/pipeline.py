"""
pipeline.py — Ingestion pipeline orchestrator.

Orchestrates the full Phase 1 ingestion flow for one or more schemes:

  fetch → parse (normalize) → decide_chunking_strategy → chunk → tag → save

The ``dry_run`` flag suppresses vector store writes but still persists
``data/raw/<id>.html``, ``data/processed/<id>.txt``, and
``data/processed/<id>.json`` so the artefacts can be inspected.

Usage (from scripts/ingest.py)
-------------------------------
    from src.ingestion.pipeline import run_pipeline
    run_pipeline(scheme_ids=[\"icici-flexicap\"], dry_run=True)
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from src.config.schemes import SCHEME_REGISTRY, SchemeDefinition
from src.ingestion.fetcher import IngestionError, fetch_url
from src.ingestion.parser import parse_html
from src.ingestion.chunking_strategy import ChunkingPolicy, decide_chunking_strategy
from src.ingestion.chunker import chunk_text
from src.ingestion.metadata import ChunkDocument, tag_all_chunks

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_PROCESSED_DIR = _PROJECT_ROOT / "data" / "processed"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_existing_text(scheme_identifier: str) -> Optional[str]:
    """Return already-processed text for a scheme if the file exists."""
    path = _PROCESSED_DIR / f"{scheme_identifier}.txt"
    return path.read_text(encoding="utf-8") if path.exists() else None


def _save_chunks_json(scheme_identifier: str, docs: list[ChunkDocument]) -> Path:
    """Persist tagged chunk documents as JSON to data/processed/<id>.json."""
    _PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = _PROCESSED_DIR / f"{scheme_identifier}.json"
    payload = [asdict(doc) for doc in docs]
    out_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("pipeline: saved %d chunks → %s", len(docs), out_path)
    return out_path


def _today_exists(scheme_identifier: str) -> bool:
    """Return True if a processed JSON already exists for this scheme today."""
    from datetime import datetime, timezone  # noqa: PLC0415
    today = datetime.now(timezone.utc).date().isoformat()
    path = _PROCESSED_DIR / f"{scheme_identifier}.json"
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data and data[0].get("ingestion_date") == today:
            return True
    except (json.JSONDecodeError, IndexError, KeyError):
        pass
    return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class PipelineResult:
    """Summary of a completed pipeline run for a single scheme."""
    def __init__(
        self,
        scheme_identifier: str,
        success: bool,
        chunk_count: int = 0,
        error: Optional[str] = None,
        skipped: bool = False,
    ):
        self.scheme_identifier = scheme_identifier
        self.success = success
        self.chunk_count = chunk_count
        self.error = error
        self.skipped = skipped

    def __repr__(self) -> str:
        if self.skipped:
            return f"PipelineResult({self.scheme_identifier!r}, skipped=True)"
        if not self.success:
            return f"PipelineResult({self.scheme_identifier!r}, error={self.error!r})"
        return f"PipelineResult({self.scheme_identifier!r}, chunks={self.chunk_count})"


def run_pipeline(
    scheme_ids: Optional[list[str]] = None,
    dry_run: bool = False,
    force_refresh: bool = False,
) -> list[PipelineResult]:
    """
    Run the full ingestion pipeline for the given scheme identifiers.

    Parameters
    ----------
    scheme_ids:
        List of scheme identifier slugs to ingest.  Pass ``None`` or an empty
        list to ingest **all 10** schemes from the registry.
    dry_run:
        If ``True``, fetches, parses, chunks, and tags — but does **not**
        write to the vector store.  Artefact files (HTML, TXT, JSON) are still
        saved.
    force_refresh:
        If ``True``, re-ingest even if today's processed data already exists.

    Returns
    -------
    list[PipelineResult]
        One result per requested scheme, in order.
    """
    if not scheme_ids:
        scheme_ids = list(SCHEME_REGISTRY.keys())

    logger.info(
        "pipeline: starting run for %d scheme(s) [dry_run=%s, force_refresh=%s]",
        len(scheme_ids),
        dry_run,
        force_refresh,
    )

    # ── Step 1: Fetch & parse all schemes ────────────────────────────────────
    parsed_data: dict[str, dict] = {}   # scheme_id → parse_html result
    fetch_errors: dict[str, str] = {}   # scheme_id → error message

    for sid in scheme_ids:
        scheme: Optional[SchemeDefinition] = SCHEME_REGISTRY.get(sid)
        if scheme is None:
            fetch_errors[sid] = f"Unknown scheme identifier '{sid}'"
            logger.error("pipeline: %s", fetch_errors[sid])
            continue

        # Skip if already ingested today (unless --force-refresh)
        if not force_refresh and _today_exists(sid):
            logger.info("pipeline: scheme '%s' already ingested today — skipping", sid)
            parsed_data[sid] = {"skipped": True}
            continue

        logger.info("pipeline: fetching '%s' from %s", sid, scheme.groww_url)
        try:
            html = fetch_url(scheme.groww_url)
        except IngestionError as exc:
            fetch_errors[sid] = str(exc)
            logger.error("pipeline: fetch failed for '%s': %s", sid, exc)
            continue

        logger.info("pipeline: parsing '%s'", sid)
        parse_result = parse_html(html, sid)
        parsed_data[sid] = parse_result

    # ── Step 2: Decide chunking strategy (post-normalization) ─────────────
    processed_texts = [
        v["clean_text"]
        for v in parsed_data.values()
        if isinstance(v, dict) and "clean_text" in v
    ]

    policy: Optional[ChunkingPolicy] = None
    if processed_texts:
        logger.info(
            "pipeline: deciding chunking strategy on %d normalized texts …",
            len(processed_texts),
        )
        policy = decide_chunking_strategy(processed_texts)
    else:
        logger.warning("pipeline: no new texts to chunk — all skipped or errored.")

    # ── Step 3: Chunk → tag → save (per scheme) ───────────────────────────
    results: list[PipelineResult] = []

    for sid in scheme_ids:
        if sid in fetch_errors:
            results.append(PipelineResult(sid, success=False, error=fetch_errors[sid]))
            continue

        if parsed_data.get(sid, {}).get("skipped"):
            results.append(PipelineResult(sid, success=True, skipped=True))
            continue

        scheme = SCHEME_REGISTRY[sid]
        parse_result = parsed_data[sid]
        clean_text: str = parse_result["clean_text"]
        page_title: str = parse_result.get("page_title", "")

        # Chunk
        try:
            chunks = chunk_text(clean_text, policy=policy)
        except Exception as exc:  # noqa: BLE001
            msg = f"Chunking failed: {exc}"
            logger.error("pipeline: %s for scheme '%s'", msg, sid)
            results.append(PipelineResult(sid, success=False, error=msg))
            continue

        if not chunks:
            msg = "Chunking produced zero chunks"
            logger.warning("pipeline: %s for scheme '%s'", msg, sid)
            results.append(PipelineResult(sid, success=False, error=msg))
            continue

        # Tag metadata
        docs = tag_all_chunks(
            chunks=chunks,
            scheme_identifier=sid,
            amc_name=scheme.amc_name,
            scheme_name=scheme.canonical_name,
            source_url=scheme.groww_url,
            source_title=page_title,
        )

        # Persist JSON artefact
        _save_chunks_json(sid, docs)

        # Write to vector store (unless dry_run)
        if not dry_run:
            try:
                _write_to_vector_store(sid, docs)
            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "pipeline: vector store write failed for '%s': %s", sid, exc
                )
                # Don't fail the whole result — artefact is still saved
                results.append(
                    PipelineResult(
                        sid,
                        success=False,
                        chunk_count=len(docs),
                        error=f"VectorStore write error: {exc}",
                    )
                )
                continue

        results.append(PipelineResult(sid, success=True, chunk_count=len(docs)))
        logger.info(
            "pipeline: scheme '%s' → %d chunks [dry_run=%s]", sid, len(docs), dry_run
        )

    # Summary
    success_count = sum(1 for r in results if r.success and not r.skipped)
    skip_count = sum(1 for r in results if r.skipped)
    error_count = sum(1 for r in results if not r.success)
    logger.info(
        "pipeline: finished — %d succeeded, %d skipped, %d errored",
        success_count,
        skip_count,
        error_count,
    )

    return results


def _write_to_vector_store(scheme_identifier: str, docs: list[ChunkDocument]) -> None:
    """
    Write tagged chunks to ChromaDB.

    Phase 2 will fully implement this function via
    ``src.retrieval.vector_store.VectorStore``.
    For Phase 1, this is a forward-compatible stub that imports
    VectorStore only when actually called (avoids import errors if
    Phase 2 is not yet installed).
    """
    try:
        from src.retrieval.vector_store import VectorStore  # noqa: PLC0415
        from src.config.settings import get_settings  # noqa: PLC0415
        settings = get_settings()
        vs = VectorStore(path=settings.vector_db_path)
        vs.delete_by_scheme(scheme_identifier)  # Remove stale data
        vs.add_chunks(docs)
        logger.info(
            "pipeline: wrote %d chunks to ChromaDB for scheme '%s'",
            len(docs),
            scheme_identifier,
        )
    except ImportError:
        logger.warning(
            "pipeline: VectorStore not available (Phase 2 not implemented yet). "
            "Skipping ChromaDB write for scheme '%s'.",
            scheme_identifier,
        )
