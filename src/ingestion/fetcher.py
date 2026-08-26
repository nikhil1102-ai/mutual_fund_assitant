"""
fetcher.py — HTTP fetcher for Groww scheme pages.

Attempt plain requests.get first.  On failure or empty body, fall back to
Selenium headless Chrome.  Raises IngestionError after all retries are exhausted.

Retry policy: exponential backoff — 2 s, 4 s, 8 s between attempts.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------

class IngestionError(Exception):
    """Raised when a URL cannot be fetched after all retries."""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_MIN_CONTENT_LENGTH = 200  # bytes — shorter bodies are treated as empty/failed


def _fetch_with_requests(url: str, timeout: int = 15) -> Optional[str]:
    """
    Try a plain requests.get.
    Returns HTML string on success, None on failure or suspiciously short body.
    """
    try:
        response = requests.get(url, headers=_HEADERS, timeout=timeout)
        response.raise_for_status()
        html = response.text
        if len(html) < _MIN_CONTENT_LENGTH:
            logger.debug("requests: body too short (%d bytes) for %s", len(html), url)
            return None
        return html
    except Exception as exc:  # noqa: BLE001 — catch all network-level failures
        logger.debug("requests failed for %s: %s", url, exc)
        return None


def _fetch_with_selenium(url: str, wait_seconds: int = 5) -> Optional[str]:
    """
    Fall back to Selenium headless Chrome.
    Returns page source on success, None on failure.

    Selenium / chromedriver must be installed and on PATH.
    """
    try:
        from selenium import webdriver  # noqa: PLC0415
        from selenium.webdriver.chrome.options import Options  # noqa: PLC0415
        from selenium.webdriver.chrome.service import Service  # noqa: PLC0415
        from selenium.common.exceptions import WebDriverException  # noqa: PLC0415

        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument(f"user-agent={_HEADERS['User-Agent']}")

        driver = webdriver.Chrome(options=options)
        try:
            driver.get(url)
            time.sleep(wait_seconds)  # allow JS rendering
            html = driver.page_source
        finally:
            driver.quit()

        if len(html) < _MIN_CONTENT_LENGTH:
            logger.debug("selenium: body too short (%d bytes) for %s", len(html), url)
            return None
        return html

    except Exception as exc:  # noqa: BLE001
        logger.debug("selenium failed for %s: %s", url, exc)
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_url(url: str, retries: int = 3) -> str:
    """
    Fetch *url* and return the raw HTML string.

    Strategy
    --------
    1. Try ``requests.get`` with up to *retries* attempts.
    2. If requests consistently fails or returns an empty body, try Selenium once.
    3. Raise :class:`IngestionError` if both strategies are exhausted.

    Backoff schedule: 2 s → 4 s → 8 s between consecutive attempts.

    Parameters
    ----------
    url:
        The URL to fetch.
    retries:
        Number of request attempts before switching to Selenium (default 3).

    Returns
    -------
    str
        Raw HTML content of the page.

    Raises
    ------
    IngestionError
        When neither requests nor Selenium can retrieve a usable response.
    """
    backoff_seconds = [2, 4, 8]

    # ── Phase 1: plain requests ──────────────────────────────────────────────
    for attempt in range(1, retries + 1):
        logger.info("fetcher: requests attempt %d/%d → %s", attempt, retries, url)
        html = _fetch_with_requests(url)
        if html:
            logger.info("fetcher: requests succeeded on attempt %d", attempt)
            return html

        if attempt < retries:
            delay = backoff_seconds[min(attempt - 1, len(backoff_seconds) - 1)]
            logger.info("fetcher: backing off %d s before retry", delay)
            time.sleep(delay)

    # ── Phase 2: Selenium fallback ───────────────────────────────────────────
    logger.warning("fetcher: requests exhausted, falling back to Selenium for %s", url)
    html = _fetch_with_selenium(url)
    if html:
        logger.info("fetcher: Selenium succeeded for %s", url)
        return html

    raise IngestionError(
        f"Failed to fetch '{url}' after {retries} requests attempts and 1 Selenium attempt."
    )
