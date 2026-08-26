"""
ingest.py — Data ingestion CLI for the Mutual Fund FAQ Assistant.

Usage
-----
    python scripts/ingest.py --all                    # ingest all 10 schemes
    python scripts/ingest.py --scheme icici-flexicap  # ingest one scheme
    python scripts/ingest.py --dry-run                # fetch+parse only, no vector store write
    python scripts/ingest.py --force-refresh          # re-ingest even if today's data exists
"""
import argparse
import logging
import sys
from pathlib import Path

# Ensure the project root is on sys.path so src.* imports work when
# the script is run directly (python scripts/ingest.py ...).
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


def _configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='{"time": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "msg": "%(message)s"}',
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mutual Fund FAQ Assistant — data ingestion CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--all",
        action="store_true",
        help="Ingest all 10 schemes.",
    )
    group.add_argument(
        "--scheme",
        metavar="SCHEME_ID",
        help="Ingest a single scheme by its identifier slug (e.g. icici-flexicap).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and parse only; do NOT write to the vector store.",
    )
    parser.add_argument(
        "--force-refresh",
        action="store_true",
        help="Re-ingest even if today's data already exists.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG-level logging.",
    )
    return parser.parse_args()


def _print_summary(results: list) -> None:
    """Print a human-readable summary of pipeline results."""
    sep = "-" * 65
    print(f"\n-- Ingestion Summary {sep[:45]}")
    for r in results:
        if r.skipped:
            status = "SKIP  (already ingested today)"
        elif r.success:
            status = f"OK    ({r.chunk_count} chunks)"
        else:
            status = f"ERROR {r.error}"
        print(f"  {r.scheme_identifier:<35} {status}")
    print(sep)
    ok = sum(1 for r in results if r.success and not r.skipped)
    sk = sum(1 for r in results if r.skipped)
    er = sum(1 for r in results if not r.success)
    total_chunks = sum(r.chunk_count for r in results if r.success)
    print(f"  Total: {ok} succeeded | {sk} skipped | {er} failed | {total_chunks} chunks written")
    print()


def main() -> None:
    args = parse_args()
    _configure_logging(args.verbose)

    from src.config.schemes import SCHEME_REGISTRY  # noqa: PLC0415 (after sys.path set)
    from src.ingestion.pipeline import run_pipeline  # noqa: PLC0415

    # Resolve scheme list
    if args.all:
        scheme_ids = list(SCHEME_REGISTRY.keys())
        print(f"[ingest] Mode: --all ({len(scheme_ids)} schemes)")
    else:
        scheme_id = args.scheme
        if scheme_id not in SCHEME_REGISTRY:
            valid = ", ".join(SCHEME_REGISTRY.keys())
            print(
                f"[ERROR] Unknown scheme identifier: '{scheme_id}'\n"
                f"Valid identifiers: {valid}",
                file=sys.stderr,
            )
            sys.exit(1)
        scheme_ids = [scheme_id]
        print(f"[ingest] Mode: --scheme {scheme_id}")

    if args.dry_run:
        print("[ingest] Flag: --dry-run (no vector store writes)")
    if args.force_refresh:
        print("[ingest] Flag: --force-refresh (re-ingest existing data)")

    print()

    try:
        results = run_pipeline(
            scheme_ids=scheme_ids,
            dry_run=args.dry_run,
            force_refresh=args.force_refresh,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Pipeline crashed: {exc}", file=sys.stderr)
        sys.exit(2)

    _print_summary(results)

    # Exit with non-zero code if any scheme errored
    if any(not r.success for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
