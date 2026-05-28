"""Drug detail parser for haodf.com /citiao/yaopin-*.htm pages.

Haodf drug page structure:
  h1 — drug name
  Property table — key-value pairs (通用名, 商品名, 适应症, 用法用量, 禁忌,
                    不良反应, 注意事项, 药物相互作用)
  Sections with h2/h3 headings — 适应症, 用法用量, 不良反应, 注意事项, 禁忌
  Related disease links at bottom
"""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from core.extractor.field_helpers import (
    extract_breadcrumb,
    safe_extract,
    safe_extract_text,
    safe_extract_list,
)
from core.extractor.text_cleaner import clean_html
from core.parser.base_parser import BaseParser
from schemas.common import FetchedPage, ParseResult, ProvenanceInfo
from schemas.drug import DrugEntity


_SECTION_HEADINGS: dict[str, str] = {
    "indications": "适应症",
    "dosage": "用法用量",
    "adverse_reactions": "不良反应",
    "precautions": "注意事项",
    "contraindications": "禁忌",
    "interactions": "药物相互作用",
}

_FIELD_LABELS: dict[str, str] = {
    "generic_name": "通用名",
    "brand_names": "商品名",
    "indications": "适应症",
    "dosage": "用法用量",
    "contraindications": "禁忌",
    "adverse_reactions": "不良反应",
    "precautions": "注意事项",
    "interactions": "药物相互作用",
}
_DRUG_URL_RE = re.compile(r"/citiao/yaopin-")


class HaodfDrugParser(BaseParser):
    """Parser for haodf.com drug detail pages."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if this page is a drug detail page."""
        return _DRUG_URL_RE.search(page.url) is not None

    def parse(self, page: FetchedPage) -> ParseResult:
        """Parse a drug detail page into a DrugEntity."""
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # ── Drug name ──────────────────────────────────────────────────────
        name = self._extract_name(soup)
        if not name:
            name = (page.h1_texts[0] if page.h1_texts else "")

        # ── Property table fields ──────────────────────────────────────────
        generic_name = self._extract_property_field(soup, "通用名")
        raw_brand = self._extract_property_field(soup, "商品名")
        raw_indications = self._extract_property_field(soup, "适应症")
        raw_dosage = self._extract_property_field(soup, "用法用量")
        raw_contraindications = self._extract_property_field(soup, "禁忌")
        raw_adverse = self._extract_property_field(soup, "不良反应")
        raw_precautions = self._extract_property_field(soup, "注意事项")
        raw_interactions = self._extract_property_field(soup, "药物相互作用")

        # ── Section-based fields (supplement property table) ───────────────
        sections = self._extract_sections(soup)

        section_indications = sections.get("indications", "")
        section_dosage = sections.get("dosage", "")
        section_adverse = sections.get("adverse_reactions", "")
        section_precautions = sections.get("precautions", "")
        section_contraindications = sections.get("contraindications", "")
        section_interactions = sections.get("interactions", "")

        # ── Merge property fields with section content ─────────────────────
        indications = self._merge_list(raw_indications, section_indications)
        dosage = section_dosage or raw_dosage
        adverse_reactions = self._merge_list(raw_adverse, section_adverse)
        precautions = self._merge_list(raw_precautions, section_precautions)
        contraindications = self._merge_list(raw_contraindications, section_contraindications)
        interactions = self._merge_list(raw_interactions, section_interactions)

        # ── Related diseases ───────────────────────────────────────────────
        related = self._extract_related_diseases(soup)

        # ── Provenance ────────────────────────────────────────────────────
        provenance = ProvenanceInfo(
            source_site="haodf.com",
            source_url=page.url,
        )

        # ── Build entity ───────────────────────────────────────────────────
        drug = DrugEntity(
            standard_name=name,
            generic_name=generic_name or None,
            brand_names=self._split_field(raw_brand, sep=r"[、，,]+"),
            indications=indications,
            dosage=dosage or None,
            contraindications=contraindications,
            adverse_reactions=adverse_reactions,
            precautions=precautions,
            interactions=interactions,
            related_diseases=related,
            source_sites=["haodf.com"],
            source_urls=[page.url],
            field_provenance=self._build_provenance(name, provenance),
        )

        entity_data = drug.model_dump()
        return ParseResult(
            entity_type="drug",
            entity_data=entity_data,
            warnings=warnings,
            confidence=0.9,
        )

    # ── extraction helpers ─────────────────────────────────────────────────

    def _extract_name(self, soup: BeautifulSoup) -> str:
        """Extract drug name from h1."""
        h1 = soup.find("h1")
        if h1:
            return clean_html(str(h1))
        return ""

    def _extract_property_field(self, soup: BeautifulSoup, label: str) -> str:
        """Extract a field value from the property table by label."""
        # Method 1: dt/dd pairs
        for dl in soup.find_all("dl"):
            dts = dl.find_all("dt")
            dds = dl.find_all("dd")
            for dt, dd in zip(dts, dds):
                dt_text = dt.get_text(strip=True).rstrip(":：")
                if label in dt_text or dt_text == label:
                    return clean_html(str(dd))

        # Method 2: th/td pairs in tables
        for table in soup.find_all("table"):
            for tr in table.find_all("tr"):
                cells = tr.find_all(["th", "td"])
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True).rstrip(":：")
                    if label in key or key == label:
                        return clean_html(str(cells[1]))

        # Method 3: li elements with label prefix
        for li in soup.find_all("li"):
            li_text = li.get_text(strip=True)
            clean_label = label.rstrip(":：")
            if clean_label in li_text:
                parts = re.split(rf"{re.escape(clean_label)}\s*[:：]?", li_text, maxsplit=1)
                if len(parts) > 1:
                    return parts[1].strip()

        # Method 4: info-list dd elements (same structure as disease)
        info_list = soup.select_one(".info-list, .disease-info .info-list")
        if info_list:
            for d_item in info_list.find_all(["dt", "li", "dd"]):
                text = d_item.get_text(strip=True)
                clean_label = label.rstrip(":：")
                if clean_label in text:
                    cleaned = clean_html(str(d_item))
                    parts = re.split(rf"{re.escape(clean_label)}\s*[:：]?", cleaned, maxsplit=1)
                    if len(parts) > 1:
                        return parts[1].strip()
                    return cleaned

        return ""

    def _extract_sections(self, soup: BeautifulSoup) -> dict[str, str]:
        """Extract content from h2/h3-headed sections."""
        result: dict[str, str] = {}
        reverse_map = {v: k for k, v in _SECTION_HEADINGS.items()}

        all_headings = soup.find_all(["h2", "h3"])
        for i, heading in enumerate(all_headings):
            heading_text = heading.get_text(strip=True)
            field_key = None
            for zh_label, key in reverse_map.items():
                if heading_text == zh_label or zh_label in heading_text:
                    field_key = key
                    break

            if field_key is None:
                continue

            parts: list[str] = []
            sibling = heading.next_sibling
            while sibling:
                if hasattr(sibling, "name") and sibling.name in ("h2", "h3"):
                    break
                text = self._element_text(sibling)
                if text:
                    parts.append(text)
                sibling = sibling.next_sibling

            content = "\n".join(parts).strip()
            if content:
                result[field_key] = clean_html(content)

        return result

    def _extract_related_diseases(self, soup: BeautifulSoup) -> list[str]:
        """Extract related disease links."""
        related: list[str] = []
        for heading in soup.find_all(["h2", "h3", "div", "strong"]):
            text = heading.get_text(strip=True)
            if "相关" in text and "疾病" in text:
                parent = heading.find_parent()
                if parent:
                    for a_tag in parent.find_all("a", href=True):
                        link_text = a_tag.get_text(strip=True)
                        href = a_tag["href"]
                        if link_text and "/citiao/jibing-" in href:
                            related.append(link_text)
                break
        return list(dict.fromkeys(related))

    # ── utility methods ─────────────────────────────────────────────────────

    def _element_text(self, elem: Any) -> str:
        """Get text from a BeautifulSoup element safely."""
        if elem is None:
            return ""
        if hasattr(elem, "get_text"):
            return elem.get_text(strip=True)
        return str(elem).strip()

    def _split_field(self, value: str, sep: str = r"[、，,\s]+") -> list[str]:
        """Split a field value by separator into deduplicated list."""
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

    def _merge_list(self, raw: str, section: str) -> list[str]:
        """Merge property field and section content into a unique list."""
        items: list[str] = []
        seen: set[str] = set()
        for source in (raw, section):
            if not source:
                continue
            for item in self._split_field(source):
                if item not in seen:
                    seen.add(item)
                    items.append(item)
        return items

    def _build_provenance(
        self, name: str, base: ProvenanceInfo
    ) -> dict[str, list[ProvenanceInfo]]:
        """Build field provenance for all extracted fields."""
        fields = [
            "standard_name", "generic_name", "brand_names",
            "indications", "dosage", "contraindications",
            "adverse_reactions", "precautions", "interactions",
            "related_diseases",
        ]
        return {f: [base] for f in fields}
