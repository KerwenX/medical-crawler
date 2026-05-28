"""Doctor profile parser for haodf.com /doctor/{id}.html pages.

Haodf doctor page structure:
  h1 — doctor name
  Doctor info — key-value pairs (医院, 科室, 职称, 擅长)
  Sections — 个人简介 (public profile text)
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from core.extractor.field_helpers import (
    extract_breadcrumb,
    safe_extract,
    safe_extract_text,
)
from core.extractor.text_cleaner import clean_html
from core.parser.base_parser import BaseParser
from schemas.common import FetchedPage, ParseResult
from schemas.doctor import DoctorEntity


_FIELD_LABELS: dict[str, str] = {
    "hospital": "医院",
    "department": "科室",
    "title": "职称",
    "specialties": "擅长",
}
_DOCTOR_URL_RE = re.compile(r"/doctor/")


class HaodfDoctorParser(BaseParser):
    """Parser for haodf.com doctor profile pages."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if this page is a doctor profile page."""
        return _DOCTOR_URL_RE.search(page.url) is not None

    def parse(self, page: FetchedPage) -> ParseResult:
        """Parse a doctor profile page into a DoctorEntity."""
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # ── Doctor name ────────────────────────────────────────────────────
        name = self._extract_name(soup)
        if not name:
            name = (page.h1_texts[0] if page.h1_texts else "")

        # ── Info fields ────────────────────────────────────────────────────
        hospital = self._extract_property_field(soup, _FIELD_LABELS["hospital"])
        department = self._extract_property_field(soup, _FIELD_LABELS["department"])
        title = self._extract_property_field(soup, _FIELD_LABELS["title"])
        specialties_raw = self._extract_property_field(soup, _FIELD_LABELS["specialties"])

        # ── Public profile ─────────────────────────────────────────────────
        public_profile = self._extract_profile(soup)

        # ── Build entity ───────────────────────────────────────────────────
        doctor = DoctorEntity(
            name=name,
            hospital=hospital or None,
            department=department or None,
            title=title or None,
            specialties=self._split_field(specialties_raw),
            public_profile=public_profile or None,
            source_site="haodf.com",
            source_url=page.url,
        )

        entity_data = doctor.model_dump()
        return ParseResult(
            entity_type="doctor",
            entity_data=entity_data,
            warnings=warnings,
            confidence=0.9,
        )

    # ── extraction helpers ─────────────────────────────────────────────────

    def _extract_name(self, soup: BeautifulSoup) -> str:
        """Extract doctor name from h1."""
        h1 = soup.find("h1")
        if h1:
            return clean_html(str(h1))

        # Fallback: .doctor-name or .doc-name
        name_el = soup.select_one(".doctor-name, .doc-name, .name")
        if name_el:
            return clean_html(str(name_el))

        return ""

    def _extract_property_field(self, soup: BeautifulSoup, label: str) -> str:
        """Extract a field value from doctor info section by label."""
        clean_label = label.rstrip(":：")

        # Method 1: Look for spans/divs with the label as text
        for elem in soup.find_all(["span", "div", "p", "li"]):
            text = elem.get_text(strip=True)
            if clean_label in text:
                # Try to find the value in the same container or next sibling
                # Remove label portion to get value
                cleaned = clean_html(str(elem))
                parts = re.split(rf"{re.escape(clean_label)}\s*[:：]?", cleaned, maxsplit=1)
                if len(parts) > 1 and parts[1].strip():
                    return parts[1].strip()

        # Method 2: dt/dd pairs
        for dl in soup.find_all("dl"):
            dts = dl.find_all("dt")
            dds = dl.find_all("dd")
            for dt, dd in zip(dts, dds):
                dt_text = dt.get_text(strip=True).rstrip(":：")
                if clean_label in dt_text or dt_text == clean_label:
                    return clean_html(str(dd))

        # Method 3: th/td pairs in tables
        for table in soup.find_all("table"):
            for tr in table.find_all("tr"):
                cells = tr.find_all(["th", "td"])
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True).rstrip(":：")
                    if clean_label in key or key == clean_label:
                        return clean_html(str(cells[1]))

        # Method 4: .doc-info style containers
        doc_info = soup.select_one(".doc-info, .doctor-info, .doctor-detail")
        if doc_info:
            for item in doc_info.find_all(["span", "div", "p"]):
                item_text = item.get_text(strip=True)
                if clean_label in item_text:
                    cleaned = clean_html(str(item))
                    parts = re.split(rf"{re.escape(clean_label)}\s*[:：]?", cleaned, maxsplit=1)
                    if len(parts) > 1 and parts[1].strip():
                        return parts[1].strip()
                    return cleaned

        return ""

    def _extract_profile(self, soup: BeautifulSoup) -> str:
        """Extract doctor's public profile from '个人简介' section or similar."""
        # Look for 个人简介 heading and collect following content
        for heading in soup.find_all(["h2", "h3", "strong"]):
            text = heading.get_text(strip=True)
            if "简介" in text or "介绍" in text:
                parts: list[str] = []
                sibling = heading.next_sibling
                while sibling:
                    if hasattr(sibling, "name") and sibling.name in ("h2", "h3"):
                        break
                    content = self._element_text(sibling)
                    if content:
                        parts.append(content)
                    sibling = sibling.next_sibling
                if parts:
                    return clean_html(" ".join(parts))

        # Fallback: look for .profile, .intro, .doctor-intro containers
        profile_div = soup.select_one(
            ".profile, .intro, .doctor-intro, .doctor-profile, .doc-desc, .description"
        )
        if profile_div:
            return clean_html(str(profile_div))

        return ""

    # ── utility methods ─────────────────────────────────────────────────────

    def _element_text(self, elem: Any) -> str:
        """Get text from a BeautifulSoup element safely."""
        if elem is None:
            return ""
        if hasattr(elem, "get_text"):
            return elem.get_text(strip=True)
        return str(elem).strip()

    def _split_field(self, value: str, sep: str = r"[、，,]+") -> list[str]:
        """Split a field by separator into a deduplicated list."""
        if not value:
            return []
        parts = re.split(sep, value)
        seen = set()
        result = []
        for p in parts:
            p = p.strip()
            if p and p not in seen:
                seen.add(p)
                result.append(p)
        return result
