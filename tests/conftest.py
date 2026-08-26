"""
conftest.py — Shared pytest fixtures for all test suites.
"""
import os
import pytest
from dotenv import load_dotenv


def pytest_configure(config):
    # Load .env BEFORE any test module is imported so that real credentials
    # are already in os.environ when test_api.py calls
    # os.environ.setdefault("GROQ_API_KEY", "test-key-placeholder").
    # setdefault is a no-op if the key is already set, so the live key wins
    # for integration tests; the placeholder still covers unit-test / CI runs
    # where no .env exists.
    load_dotenv(override=False)

    config.addinivalue_line(
        "markers",
        "integration: marks tests that require a live GROQ_API_KEY and populated ChromaDB (deselect with -m 'not integration')",
    )


@pytest.fixture(scope="session", autouse=True)
def set_test_env(tmp_path_factory):
    """
    Ensure a minimal .env is available so Settings() can be instantiated
    in tests without a real GROQ_API_KEY.
    """
    env_vars = {
        "GROQ_API_KEY": "test-key-placeholder",
        "LLM_MODEL": "llama-3.3-70b-versatile",
        "EMBEDDING_MODEL": "sentence-transformers/all-MiniLM-L6-v2",
        "VECTOR_DB_PATH": "./data/vectordb",
        "VECTOR_DB_TOP_K": "5",
        "RELEVANCE_THRESHOLD": "0.7",
        "CHUNK_SIZE": "500",
        "CHUNK_OVERLAP": "50",
        "API_RATE_LIMIT": "60",
    }
    for key, value in env_vars.items():
        os.environ.setdefault(key, value)
