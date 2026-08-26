"""
test_scaffold.py — Phase 0 smoke tests.
Exit Criteria: ALL tests pass with zero errors.
Run with: pytest tests/test_scaffold.py -v
"""
import importlib
import os
import pathlib

import pytest


# ──────────────────────────────────────────────────────────────────────────────
# 1. All src/ sub-packages importable
# ──────────────────────────────────────────────────────────────────────────────

SUB_PACKAGES = [
    "src",
    "src.config",
    "src.ingestion",
    "src.query",
    "src.retrieval",
    "src.generation",
    "src.guardrails",
    "src.response",
    "src.api",
]


@pytest.mark.parametrize("package", SUB_PACKAGES)
def test_subpackage_importable(package):
    """Each src/ sub-package must be importable without errors."""
    mod = importlib.import_module(package)
    assert mod is not None, f"Failed to import {package}"


# ──────────────────────────────────────────────────────────────────────────────
# 2. All 10 schemes present in schemes.py with correct identifiers
# ──────────────────────────────────────────────────────────────────────────────

EXPECTED_IDENTIFIERS = [
    "icici-large-cap",
    "icici-flexicap",
    "icici-multicap",
    "icici-nifty-largemidcap-250",
    "icici-balanced-hybrid",
    "nippon-large-cap",
    "nippon-flexi-cap",
    "nippon-tax-saver-elss",
    "nippon-nifty-smallcap-250",
    "nippon-nifty-500-momentum-50",
]


def test_exactly_10_schemes():
    """SCHEME_REGISTRY must contain exactly 10 schemes."""
    from src.config.schemes import SCHEME_REGISTRY
    assert len(SCHEME_REGISTRY) == 10, (
        f"Expected 10 schemes, got {len(SCHEME_REGISTRY)}"
    )


@pytest.mark.parametrize("identifier", EXPECTED_IDENTIFIERS)
def test_scheme_identifier_present(identifier):
    """Each of the 10 required scheme identifiers must be a key in SCHEME_REGISTRY."""
    from src.config.schemes import SCHEME_REGISTRY
    assert identifier in SCHEME_REGISTRY, (
        f"Scheme '{identifier}' not found in SCHEME_REGISTRY"
    )


@pytest.mark.parametrize("identifier", EXPECTED_IDENTIFIERS)
def test_scheme_fields_non_empty(identifier):
    """Each scheme must have non-empty canonical_name, amc_name, identifier, and groww_url."""
    from src.config.schemes import SCHEME_REGISTRY
    scheme = SCHEME_REGISTRY[identifier]
    assert scheme.canonical_name.strip(), f"{identifier}: canonical_name is empty"
    assert scheme.amc_name.strip(), f"{identifier}: amc_name is empty"
    assert scheme.identifier == identifier, (
        f"{identifier}: identifier field mismatch: {scheme.identifier!r}"
    )
    assert scheme.groww_url.strip(), f"{identifier}: groww_url is empty"


# ──────────────────────────────────────────────────────────────────────────────
# 3. All 10 Groww URLs are non-empty strings starting with https://groww.in
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("identifier", EXPECTED_IDENTIFIERS)
def test_groww_url_format(identifier):
    """Each Groww URL must start with 'https://groww.in/mutual-funds/'."""
    from src.config.schemes import SCHEME_REGISTRY
    url = SCHEME_REGISTRY[identifier].groww_url
    assert url.startswith("https://groww.in/mutual-funds/"), (
        f"{identifier}: unexpected Groww URL format: {url!r}"
    )


# ──────────────────────────────────────────────────────────────────────────────
# 4. Alias map populated and reverse-lookup works
# ──────────────────────────────────────────────────────────────────────────────

ALIAS_SAMPLES = [
    ("ICICI Large Cap", "icici-large-cap"),
    ("ICICI Pru Flexicap", "icici-flexicap"),
    ("ICICI Multicap", "icici-multicap"),
    ("ICICI LargeMidcap 250", "icici-nifty-largemidcap-250"),
    ("ICICI Balanced Hybrid", "icici-balanced-hybrid"),
    ("Nippon Large Cap", "nippon-large-cap"),
    ("Nippon Flexi Cap", "nippon-flexi-cap"),
    ("Nippon ELSS", "nippon-tax-saver-elss"),
    ("Nippon Smallcap 250", "nippon-nifty-smallcap-250"),
    ("Nippon Momentum 50", "nippon-nifty-500-momentum-50"),
]


@pytest.mark.parametrize("alias,expected_id", ALIAS_SAMPLES)
def test_alias_resolution(alias, expected_id):
    """resolve_alias() must map every defined alias to the correct identifier."""
    from src.config.schemes import resolve_alias
    result = resolve_alias(alias)
    assert result == expected_id, (
        f"resolve_alias({alias!r}) returned {result!r}, expected {expected_id!r}"
    )


# ──────────────────────────────────────────────────────────────────────────────
# 5. Settings loads without error from environment (conftest sets env vars)
# ──────────────────────────────────────────────────────────────────────────────

def test_settings_loads():
    """Settings must instantiate without validation errors given env variables."""
    # Re-import to get a fresh instance after conftest has set env vars
    import importlib
    import src.config.settings as settings_mod
    importlib.reload(settings_mod)
    s = settings_mod.Settings()
    assert s.groq_api_key, "groq_api_key must not be empty"
    assert s.llm_model == "llama-3.3-70b-versatile"
    assert s.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"
    assert s.vector_db_top_k == 5
    assert s.relevance_threshold == 0.7
    assert s.chunk_size == 500
    assert s.chunk_overlap == 50
    assert s.api_rate_limit == 60


# ──────────────────────────────────────────────────────────────────────────────
# 6. Data directories exist
# ──────────────────────────────────────────────────────────────────────────────

DATA_DIRS = [
    "data/raw",
    "data/processed",
    "data/vectordb",
]


@pytest.mark.parametrize("dir_path", DATA_DIRS)
def test_data_directory_exists(dir_path):
    """Each data sub-directory must exist in the repository root."""
    p = pathlib.Path(dir_path)
    assert p.exists() and p.is_dir(), f"Expected directory '{dir_path}' to exist"
