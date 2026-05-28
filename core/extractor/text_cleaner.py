"""Text cleaning utilities — HTML stripping, whitespace normalization.

Per requirements section 6.4:
  - clean_text allows: HTML tag removal, whitespace cleanup, encoding normalization
  - clean_text forbids: summarization, paraphrase, LLM rewriting, content generation
"""

from __future__ import annotations

import html
import re

from bs4 import BeautifulSoup

from schemas.common import TextPair


# Patterns for whitespace normalization
_MULTI_SPACE = re.compile(r"\s{2,}")
_MULTI_NEWLINE = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"\s+$")
_LEADING_WS = re.compile(r"^\s+")


def clean_html(raw_html: str) -> str:
    """Strip HTML tags and decode entities, returning clean text."""
    if not raw_html:
        return ""

    # Try BeautifulSoup for robust cleaning
    try:
        soup = BeautifulSoup(raw_html, "lxml")
        # Remove script and style elements
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
    except Exception:
        # Fallback: basic tag stripping
        text = re.sub(r"<[^>]+>", " ", raw_html)
        text = html.unescape(text)

    return normalize_whitespace(text)


def normalize_whitespace(text: str) -> str:
    """Normalize whitespace: collapse multiple spaces, normalize newlines, trim."""
    if not text:
        return ""
    # Unescape HTML entities
    text = html.unescape(text)
    # Replace common HTML entities
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    # Collapse 3+ newlines first (before space collapse eats them)
    text = _MULTI_NEWLINE.sub("\n\n", text)
    # Collapse multiple horizontal whitespace (spaces, tabs) but NOT newlines
    text = re.sub(r"[ \t]{2,}", " ", text)
    # Strip leading/trailing whitespace on each line
    lines = [line.strip() for line in text.splitlines()]
    # Remove empty leading/trailing lines
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def extract_raw_and_clean(raw_html: str) -> TextPair:
    """Return both raw_text and clean_text from HTML source.

    raw_text: the full rendered text without additional cleaning
    clean_text: minimal formatting cleanup only (no summarization)
    """
    if not raw_html:
        return TextPair(raw_text="", clean_text="")

    try:
        soup = BeautifulSoup(raw_html, "lxml")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        raw = soup.get_text(separator="\n")
    except Exception:
        raw = re.sub(r"<[^>]+>", " ", raw_html)

    raw = raw.strip()
    clean = normalize_whitespace(raw)
    return TextPair(raw_text=raw, clean_text=clean)


def strip_html_tags(text: str) -> str:
    """Quick HTML tag stripping (lightweight, no BeautifulSoup)."""
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text)


def list_from_html(raw_html: str, separator: str = ",") -> list[str]:
    """Extract a list from HTML content, splitting on separator."""
    if not raw_html:
        return []
    clean = clean_html(raw_html)
    items = [item.strip() for item in clean.split(separator) if item.strip()]
    return items
