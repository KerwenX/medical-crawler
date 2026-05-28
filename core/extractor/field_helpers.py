"""Field extraction helpers — reusable utilities for parsers.

Common extraction patterns that site-specific parsers can reuse:
  - extract_meta(soup, name) — meta tag content
  - extract_jsonld(soup) — JSON-LD structured data
  - extract_breadcrumb(soup) — breadcrumb trail
  - extract_sections_by_css(soup, selector_map) — bulk CSS-based extraction
  - safe_extract(soup, selector) — safe single-element extraction
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from bs4 import BeautifulSoup, Tag

from core.extractor.text_cleaner import clean_html


def extract_meta(soup: BeautifulSoup, name: str) -> str | None:
    """Extract content from a <meta> tag by name or property."""
    for attr in ("name", "property"):
        tag = soup.find("meta", attrs={attr: name})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return None


def extract_meta_all(soup: BeautifulSoup) -> dict[str, str]:
    """Extract all meta tags into a dict."""
    result = {}
    for meta in soup.find_all("meta"):
        key = meta.get("name") or meta.get("property")
        value = meta.get("content")
        if key and value:
            result[key] = value.strip()
    return result


def extract_jsonld(soup: BeautifulSoup) -> dict[str, Any] | None:
    """Extract the first JSON-LD structured data block."""
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        if not script.string:
            continue
        try:
            data = json.loads(script.string)
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            continue
    return None


def extract_jsonld_all(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """Extract all JSON-LD blocks from the page."""
    results = []
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        if not script.string:
            continue
        try:
            data = json.loads(script.string)
            if isinstance(data, dict):
                results.append(data)
        except (json.JSONDecodeError, TypeError):
            continue
    return results


def extract_breadcrumb(soup: BeautifulSoup) -> list[str]:
    """Extract breadcrumb trail as a list of text items."""
    items = []

    # Method 1: nav[aria-label="Breadcrumb"] or nav.breadcrumb
    nav = soup.find("nav", attrs={"aria-label": re.compile(r"breadcrumb", re.I)})
    if not nav:
        nav = soup.find("nav", class_=re.compile(r"breadcrumb|crumb", re.I))

    if nav:
        for a in nav.find_all("a"):
            text = a.get_text(strip=True)
            if text:
                items.append(text)
        # Include current page (non-link text)
        last = nav.get_text(separator="|").split("|")[-1].strip()
        if last and last not in items:
            items.append(last)
        return items

    # Method 2: .breadcrumb > a structure
    breadcrumb_el = soup.select_one(".breadcrumb, .crumbs, .breadcrumb-nav")
    if breadcrumb_el:
        for a in breadcrumb_el.find_all("a"):
            text = a.get_text(strip=True)
            if text:
                items.append(text)
        return items

    return items


def extract_sections_by_css(
    soup: BeautifulSoup, selector_map: dict[str, str]
) -> dict[str, str]:
    """Bulk extract text content using CSS selectors.

    Args:
        soup: Parsed BeautifulSoup object.
        selector_map: Dict of {field_name: css_selector}.

    Returns:
        Dict of {field_name: cleaned_text}. Missing elements → empty string.
    """
    result = {}
    for field_name, selector in selector_map.items():
        el = soup.select_one(selector)
        if el:
            result[field_name] = clean_html(str(el))
        else:
            result[field_name] = ""
    return result


def safe_extract(soup: BeautifulSoup, selector: str) -> str:
    """Safely extract and clean text from a single CSS selector."""
    el = soup.select_one(selector)
    if not el:
        return ""
    return clean_html(str(el))


def safe_extract_text(soup: BeautifulSoup, selector: str) -> str:
    """Safely extract text (no cleaning) from a single CSS selector."""
    el = soup.select_one(selector)
    if not el:
        return ""
    return el.get_text(strip=True)


def safe_extract_list(soup: BeautifulSoup, selector: str) -> list[str]:
    """Extract text from multiple matching elements as a list."""
    elements = soup.select(selector)
    return [clean_html(str(el)) for el in elements if el.get_text(strip=True)]


def extract_table(soup: BeautifulSoup, selector: str) -> dict[str, str]:
    """Extract key-value pairs from an HTML table (th→td, or label→value)."""
    table = soup.select_one(selector)
    if not table:
        return {}

    result = {}
    rows = table.find_all("tr")
    for row in rows:
        cells = row.find_all(["th", "td"])
        if len(cells) >= 2:
            key = cells[0].get_text(strip=True).rstrip(":：")
            value = clean_html(str(cells[1]))
            if key and value:
                result[key] = value

    return result
