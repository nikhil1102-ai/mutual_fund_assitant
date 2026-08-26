"""
parser.py — BeautifulSoup4-based HTML parser for Groww scheme pages.

Strategy (two-pass):

Pass 1 — JSON-LD structured data (schema.org):
  Groww embeds FAQPage, Product, and WebPage JSON-LD blocks in every scheme
  page.  These contain clean, already-structured fund Q&A pairs (expense
  ratio, NAV, exit load, AUM, SIP amounts, etc.) without any navigation noise.
  This is our primary extraction target.

Pass 2 — DOM content extraction:
  Falls back to BeautifulSoup text extraction on the main content wrapper
  (``pw14MainWrapper`` / ``layout-container``) after stripping Groww-specific
  noise regions (nav dropdowns, footer, comparison tables, cookie banners).

Output files:
  data/raw/<scheme_identifier>.html          — original fetched HTML
  data/processed/<scheme_identifier>.txt    — cleaned plain text (both passes)
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path helpers
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_RAW_DIR = _PROJECT_ROOT / "data" / "raw"
_PROCESSED_DIR = _PROJECT_ROOT / "data" / "processed"

# ---------------------------------------------------------------------------
# Groww-specific noise selectors to remove before DOM text extraction
# ---------------------------------------------------------------------------

_NOISE_SELECTORS = [
    # Standard semantic noise
    "nav", "header",
    "footer",
    "script", "style", "noscript",

    # Groww navigation dropdown menus
    "[class*='dropdownUI_']",
    "[class*='navBar']",
    "[class*='NavBar']",
    "[class*='topBar']",
    "[class*='TopBar']",
    "[class*='headerSection']",

    # Footer sections
    "[class*='footerTopSection']",
    "[class*='footerBottom']",
    "[class*='FooterTop']",

    # App download / banner
    "[class*='AppBanner']",
    "[class*='appBanner']",
    "[class*='downloadSection']",

    # Cookie / consent
    "[class*='cookie']", "[id*='cookie']",
    "[class*='consent']", "[id*='consent']",

    # Related / similar / compare sections
    "[class*='compareSimilar']",
    "[class*='similarFund']",
    "[class*='SimilarFund']",
    "[class*='relatedFund']",

    # Return calculator widget
    "[class*='returnCalculator']",
    "[class*='ReturnCalculator']",

    # SEO / blog bottom sections
    "[class*='SeoBottom']",
    "[class*='seoBottom']",

    # Breadcrumb (redundant text)
    "[class*='breadcrumb']",
    "[class*='Breadcrumb']",

    # Promotional / marketing chips
    "[class*='chip']",
]

# ---------------------------------------------------------------------------
# Pass 1: JSON-LD extraction
# ---------------------------------------------------------------------------

def _extract_jsonld_text(soup: BeautifulSoup) -> str:
    """
    Extract clean text from all schema.org JSON-LD blocks embedded in the page.

    Prioritises FAQPage (most content-rich), then Product (name/description),
    then WebPage (description).

    Returns a structured plain-text block ready to be appended to the
    processed content.
    """
    lines: list[str] = []

    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string
        if not raw:
            continue
        try:
            # JSON-LD may contain non-BMP chars; encode/decode safely
            data = json.loads(raw.encode("utf-8", errors="replace").decode("utf-8"))
        except (json.JSONDecodeError, ValueError):
            continue

        schema_type = data.get("@type", "")

        if schema_type == "FAQPage":
            entities = data.get("mainEntity", [])
            if entities:
                lines.append("== Fund FAQ ==")
            for entity in entities:
                question = entity.get("name", "").strip()
                answer_raw = entity.get("acceptedAnswer", {}).get("text", "")
                # Strip any embedded HTML tags from the answer
                answer = BeautifulSoup(
                    answer_raw.encode("utf-8", errors="replace").decode("utf-8"),
                    "html.parser",
                ).get_text(separator=" ", strip=True)
                if question and answer:
                    lines.append(f"Q: {question}")
                    lines.append(f"A: {answer}")
                    lines.append("")

        elif schema_type == "Product":
            name = data.get("name", "").strip()
            desc = data.get("description", "").strip()
            if name:
                lines.append(f"Fund Name: {name}")
            if desc:
                lines.append(f"Description: {desc}")
            lines.append("")

        elif schema_type == "WebPage":
            desc = data.get("description", "").strip()
            if desc:
                lines.append(f"Page Description: {desc}")
                lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Pass 2: DOM text fallback
# ---------------------------------------------------------------------------

def _remove_noise(soup: BeautifulSoup) -> None:
    """Remove Groww navigation, footer, and promotional noise in-place."""
    for selector in _NOISE_SELECTORS:
        for tag in soup.select(selector):
            tag.decompose()


def _extract_main_content_text(soup: BeautifulSoup) -> str:
    """
    Extract plain text from Groww's main content wrapper.

    Groww wraps all page body content in div.pw14MainWrapper (or
    div.layout-container).  We target that after noise removal.
    """
    # Try to find the main content wrapper
    main: Optional[Tag] = (
        soup.find("div", class_="pw14MainWrapper")
        or soup.find("div", class_=lambda c: c and "layout-container" in c)
        or soup.find("main")
        or soup.find("body")
    )
    if main is None:
        main = soup

    raw_text = main.get_text(separator="\n")
    lines: list[str] = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if len(stripped) >= 3:
            lines.append(stripped)

    # Collapse runs of blank lines
    cleaned: list[str] = []
    prev_blank = False
    for line in lines:
        is_blank = not line
        if is_blank and prev_blank:
            continue
        cleaned.append(line)
        prev_blank = is_blank

    return "\n".join(cleaned)


# ---------------------------------------------------------------------------
# Normalization
# ---------------------------------------------------------------------------

def _normalize_text(text: str) -> str:
    """Collapse multiple spaces; remove non-printable chars; cap blank lines."""
    text = re.sub(r"[^\S\n\t ]+", " ", text)
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_title(soup: BeautifulSoup) -> str:
    tag = soup.find("title")
    return tag.get_text(separator=" ", strip=True) if tag else ""


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------

def _persist(
    scheme_identifier: str,
    html: str,
    clean_text: str,
) -> tuple[Path, Path]:
    _RAW_DIR.mkdir(parents=True, exist_ok=True)
    _PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    raw_html_path = _RAW_DIR / f"{scheme_identifier}.html"
    processed_txt_path = _PROCESSED_DIR / f"{scheme_identifier}.txt"

    raw_html_path.write_text(html, encoding="utf-8")
    processed_txt_path.write_text(clean_text, encoding="utf-8")

    logger.info("parser: saved raw HTML  → %s", raw_html_path)
    logger.info("parser: saved clean txt → %s", processed_txt_path)
    return raw_html_path, processed_txt_path


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_html(html: str, scheme_identifier: str) -> dict:
    """
    Parse raw HTML from a Groww scheme page.

    Two-pass extraction:
    1. JSON-LD structured data (FAQPage / Product) — primary, noise-free
    2. DOM text fallback from main content wrapper

    Parameters
    ----------
    html:               Raw HTML fetched from Groww.
    scheme_identifier:  Scheme slug (e.g. ``"icici-flexicap"``).

    Returns
    -------
    dict with keys:
        ``scheme_identifier``, ``page_title``, ``clean_text``,
        ``raw_html_path``, ``processed_txt_path``
    """
    # Encode/decode to strip any surrogate chars before passing to BS4
    html_safe = html.encode("utf-8", errors="replace").decode("utf-8")
    soup = BeautifulSoup(html_safe, "html.parser")

    page_title = _extract_title(soup)
    logger.info("parser: page title = %r", page_title)

    # ── Pass 1: JSON-LD ──────────────────────────────────────────────────────
    jsonld_text = _extract_jsonld_text(soup)
    logger.info(
        "parser: JSON-LD extracted %d chars for '%s'",
        len(jsonld_text),
        scheme_identifier,
    )

    # ── Pass 2: DOM fallback (after noise removal) ───────────────────────────
    _remove_noise(soup)
    dom_text = _extract_main_content_text(soup)

    # Combine: JSON-LD first (highest quality), then DOM remainder
    combined = (jsonld_text + "\n\n" + dom_text).strip() if jsonld_text else dom_text
    clean_text = _normalize_text(combined)

    logger.info(
        "parser: %d chars clean text for scheme '%s'",
        len(clean_text),
        scheme_identifier,
    )

    raw_html_path, processed_txt_path = _persist(
        scheme_identifier=scheme_identifier,
        html=html,
        clean_text=clean_text,
    )

    return {
        "scheme_identifier": scheme_identifier,
        "page_title": page_title,
        "clean_text": clean_text,
        "raw_html_path": str(raw_html_path),
        "processed_txt_path": str(processed_txt_path),
    }


def load_processed_text(scheme_identifier: str) -> Optional[str]:
    """Load previously persisted clean text, or None if not found."""
    path = _PROCESSED_DIR / f"{scheme_identifier}.txt"
    return path.read_text(encoding="utf-8") if path.exists() else None
