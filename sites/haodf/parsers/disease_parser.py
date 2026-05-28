"""Disease detail parser for haodf.com /citiao/jibing-*.htm pages.

Haodf disease page structure:
  h1 — disease name
  Property table — key-value pairs (别称, 发病部位, 就诊科室, 常见症状, etc.)
  Sections with h2/h3 headings — 概述, 病因, 症状, 检查, 治疗, 预防, 用药, 并发症, etc.
  Related diseases list at bottom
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
from schemas.disease import DiseaseEntity


# ── Section heading patterns ────────────────────────────────────────────────

_SECTION_HEADINGS: dict[str, str] = {
    "summary": "概述",
    "causes": "病因",
    "symptoms": "症状",
    "checks": "检查",
    "diagnosis": "诊断",
    "treatments": "治疗",
    "prevention": "预防",
    "medications": "用药",
    "complications": "并发症",
    "risk_groups": "易感人群",
}

_FIELD_LABELS: dict[str, str] = {
    "aliases": "别称",
    "departments": "就诊科室",
    "symptoms": "常见症状",
}
_DISEASE_URL_RE = re.compile(r"/citiao/jibing-")


class HaodfDiseaseParser(BaseParser):
    """Parser for haodf.com disease detail pages."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if this page is a disease detail page."""
        return _DISEASE_URL_RE.search(page.url) is not None

    def parse(self, page: FetchedPage) -> ParseResult:
        """Parse a disease detail page into a DiseaseEntity."""
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # ── Disease name ───────────────────────────────────────────────────
        name = self._extract_name(soup)
        if not name:
            name = (page.h1_texts[0] if page.h1_texts else "")

        # ── Property table fields ──────────────────────────────────────────
        aliases = self._extract_property_field(soup, _FIELD_LABELS["aliases"])
        departments = self._extract_property_field(soup, _FIELD_LABELS["departments"])
        symptoms_raw = self._extract_property_field(soup, _FIELD_LABELS["symptoms"])

        # ── Section-based fields ───────────────────────────────────────────
        sections = self._extract_sections(soup)

        summary = sections.get("summary", "")
        causes = sections.get("causes", "")
        symptoms_section = sections.get("symptoms", "")
        checks = sections.get("checks", "")
        diagnosis = sections.get("diagnosis", "")
        treatments = sections.get("treatments", "")
        medications = sections.get("medications", "")
        prevention = sections.get("prevention", "")
        complications = sections.get("complications", "")
        risk_groups = sections.get("risk_groups", "")

        # ── Related diseases ───────────────────────────────────────────────
        related = self._extract_related_diseases(soup)

        # ── Provenance ────────────────────────────────────────────────────
        provenance = ProvenanceInfo(
            source_site="haodf.com",
            source_url=page.url,
        )

        # ── Build entity ───────────────────────────────────────────────────
        disease = DiseaseEntity(
            standard_name=name,
            aliases=self._split_field(aliases, sep=r"[、，,]"),
            departments=self._split_field(departments, sep=r"[、，,\s]+"),
            summary=summary or None,
            causes=self._split_field(causes, sep="\n"),
            symptoms=self._merge_symptom_lists(symptoms_raw, symptoms_section),
            checks=self._split_section_lines(checks),
            diagnosis=self._split_section_lines(diagnosis),
            treatments=self._split_section_lines(treatments),
            medications=self._split_section_lines(medications),
            prevention=self._split_section_lines(prevention),
            complications=self._split_section_lines(complications),
            related_diseases=related,
            risk_groups=self._split_section_lines(risk_groups),
            source_sites=["haodf.com"],
            source_urls=[page.url],
            field_provenance=self._build_provenance(name, provenance),
        )

        entity_data = disease.model_dump()
        return ParseResult(
            entity_type="disease",
            entity_data=entity_data,
            warnings=warnings,
            confidence=0.9,
            additional_entities=self._build_check_treatment_entities(
                checks, treatments, name
            ),
        )

    # ── additional entities ───────────────────────────────────────────────

    @staticmethod
    def _build_check_treatment_entities(
        checks: list[str], treatments: list[str], disease_name: str,
    ) -> list[dict]:
        additional: list[dict] = []
        for ck in checks:
            if ck:
                additional.append({
                    "entity_type": "check", "standard_name": ck,
                    "applicable_diseases": [disease_name],
                })
        for tr in treatments:
            if tr:
                additional.append({
                    "entity_type": "treatment", "standard_name": tr,
                    "applicable_diseases": [disease_name],
                })
        return additional

    # ── extraction helpers ─────────────────────────────────────────────────

    def _extract_name(self, soup: BeautifulSoup) -> str:
        """Extract the disease name from h1 or disease info area."""
        # Try h1 first
        h1 = soup.find("h1")
        if h1:
            return clean_html(str(h1))

        # Try .disease-info h1
        info_h1 = soup.select_one(".disease-info h1")
        if info_h1:
            return clean_html(str(info_h1))

        return ""

    def _extract_property_field(self, soup: BeautifulSoup, label: str) -> str:
        """Extract a field value from the property table by label."""
        # Method 1: Look for dt/dd or th/td with matching label text
        for row in soup.find_all(["tr", "dl"]):
            # <dt>label</dt><dd>value</dd>
            dts = row.find_all("dt")
            dds = row.find_all("dd")
            for dt, dd in zip(dts, dds):
                dt_text = dt.get_text(strip=True).rstrip(":：")
                if label in dt_text or dt_text == label:
                    return clean_html(str(dd))

            # <th>label</th><td>value</td>
            ths = row.find_all("th")
            tds = row.find_all("td")
            for th, td in zip(ths, tds):
                th_text = th.get_text(strip=True).rstrip(":：")
                if label in th_text or th_text == label:
                    return clean_html(str(td))

        # Method 2: .info-list dd elements
        info_list = soup.select_one(".info-list, .disease-info .info-list")
        if info_list:
            for d_item in info_list.find_all(["dt", "li", "dd"]):
                text = d_item.get_text(strip=True)
                clean_label = label.rstrip(":：")
                if clean_label in text:
                    # Try to get the value after the label
                    value_part = text.split(clean_label, 1)
                    if len(value_part) > 1:
                        raw = value_part[1].lstrip(":：")
                        return clean_html(raw)

        # Method 3: table.disease-info tr
        table = soup.select_one("table.disease-info")
        if table:
            for tr in table.find_all("tr"):
                cells = tr.find_all(["th", "td"])
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True).rstrip(":：")
                    if label in key or key == label:
                        return clean_html(str(cells[1]))

        # Method 4: .detail li elements
        detail = soup.select_one(".disease-info .detail, .detail")
        if detail:
            for li in detail.find_all("li"):
                li_text = li.get_text(strip=True)
                clean_label = label.rstrip(":：")
                cleaned_li = clean_html(str(li))
                if clean_label in li_text or clean_label in cleaned_li:
                    # Extract value after the label
                    parts = re.split(rf"{re.escape(clean_label)}\s*[:：]?", cleaned_li, maxsplit=1)
                    if len(parts) > 1:
                        return parts[1].strip()
                    return cleaned_li

        return ""

    def _extract_sections(self, soup: BeautifulSoup) -> dict[str, str]:
        """Extract content from h2/h3-headed sections."""
        result: dict[str, str] = {}

        # Build reverse mapping: zh_label -> field_key
        reverse_map = {v: k for k, v in _SECTION_HEADINGS.items()}

        all_headings = soup.find_all(["h2", "h3"])
        for i, heading in enumerate(all_headings):
            heading_text = heading.get_text(strip=True)
            # Try exact match first, then partial
            field_key = None
            for zh_label, key in reverse_map.items():
                if heading_text == zh_label or zh_label in heading_text:
                    field_key = key
                    break

            if field_key is None:
                continue

            # Collect content until next h2/h3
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

        # If summary section not found by heading, try div-based approach
        if "summary" not in result:
            summary_div = soup.select_one(".disease-intro, .intro, .summary")
            if summary_div:
                result["summary"] = clean_html(str(summary_div))

        return result

    def _extract_related_diseases(self, soup: BeautifulSoup) -> list[str]:
        """Extract related disease links from the bottom of the page."""
        related: list[str] = []

        # Look for "相关疾病" section
        for heading in soup.find_all(["h2", "h3", "div", "strong"]):
            text = heading.get_text(strip=True)
            if "相关" in text and "疾病" in text:
                # Find links near this heading
                parent = heading.find_parent()
                if parent:
                    for a_tag in parent.find_all("a", href=True):
                        link_text = a_tag.get_text(strip=True)
                        href = a_tag["href"]
                        if link_text and "/citiao/jibing-" in href:
                            related.append(link_text)
                break

        return list(dict.fromkeys(related))  # dedup preserving order

    # ── utility methods ─────────────────────────────────────────────────────

    def _element_text(self, elem: Any) -> str:
        """Get the text of a BeautifulSoup element safely."""
        if elem is None:
            return ""
        if hasattr(elem, "get_text"):
            return elem.get_text(strip=True)
        return str(elem).strip()

    def _split_field(self, value: str, sep: str = r"[、，,\s]+") -> list[str]:
        """Split a field value by separator into a deduplicated list."""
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

    def _split_section_lines(self, text: str) -> list[str]:
        """Split section text into non-empty non-duplicate lines."""
        if not text:
            return []
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        # Remove numbering prefixes like 1. 2. etc.
        cleaned = []
        for line in lines:
            cleaned_line = re.sub(r"^\d+[\.\、\)）]\s*", "", line).strip()
            if cleaned_line:
                cleaned.append(cleaned_line)
        return list(dict.fromkeys(cleaned))

    def _merge_symptom_lists(self, raw_symptoms: str, section_symptoms: str) -> list[str]:
        """Merge symptoms from property table and section content."""
        symptoms: list[str] = []
        seen: set[str] = set()

        for source in (raw_symptoms, section_symptoms):
            if not source:
                continue
            items = self._split_field(source, sep=r"[、，,\n]+")
            for item in items:
                item = item.strip()
                if item and item not in seen:
                    seen.add(item)
                    symptoms.append(item)

        return symptoms

    def _build_provenance(
        self, name: str, base: ProvenanceInfo
    ) -> dict[str, list[ProvenanceInfo]]:
        """Build field provenance for all extracted fields."""
        fields = [
            "standard_name", "aliases", "departments", "summary",
            "causes", "symptoms", "checks", "diagnosis", "treatments",
            "medications", "prevention", "complications",
            "related_diseases", "risk_groups",
        ]
        return {f: [base] for f in fields}
