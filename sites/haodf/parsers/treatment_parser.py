"""Treatment detail parser for haodf.com /citiao/zhiliao-* pages.

Haodf treatment page structure:
  h1 — treatment name
  .info-faculty — departments
  Sections under .content-left / .h-article:
    治疗介绍, 适应证, 相关疾病, 治疗准备, 禁忌, 风险, 营养与饮食, 注意事项
  Description page: /zhiliao-*/jieshao.html has structured sections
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
from schemas.treatment import TreatmentEntity


_TREATMENT_URL_RE = re.compile(r"/citiao/zhiliao-")


# Section heading labels for treatment detail sub-pages (/jieshao.html)
_SECTION_HEADINGS: dict[str, str] = {
    "description": "治疗介绍",
    "indications": "适应证",
    "related_diseases": "相关疾病",
    "preparation": "治疗准备",
    "contraindications": "禁忌",
    "risks": "风险",
    "diet": "营养与饮食",
    "precautions": "注意事项",
    "follow_up": "定期检查",
}


class HaodfTreatmentParser(BaseParser):
    """Parser for haodf.com treatment detail pages."""

    def can_parse(self, page: FetchedPage) -> bool:
        return _TREATMENT_URL_RE.search(page.url) is not None

    def parse(self, page: FetchedPage) -> ParseResult:
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # Treatment name from h1
        name = self._extract_name(soup)
        if not name:
            name = (page.h1_texts[0] if page.h1_texts else "")

        # Departments from .info-faculty
        departments = self._extract_departments(soup)

        # Check if this is the structured jieshao.html sub-page
        is_jieshao = "/jieshao.html" in page.url

        if is_jieshao:
            sections = self._extract_sections(soup)
            description = sections.get("description", "")
            indications = sections.get("indications", "")
            related = sections.get("related_diseases", "")
            preparation = sections.get("preparation", "")
            contraindications = sections.get("contraindications", "")
            risks = sections.get("risks", "")
            precautions = sections.get("precautions", "")
        else:
            # Main page: extract from .content-left / .h-article blocks
            description = self._extract_main_content(soup)
            indications = ""
            related = ""
            preparation = ""
            contraindications = ""
            risks = ""
            precautions = ""

        # Build applicable_diseases from indications + related
        diseases: list[str] = []
        if indications:
            diseases = self._split_lines(indications)
        elif related:
            diseases = self._split_lines(related)

        # Build method from preparation
        method = clean_html(preparation) if preparation else None

        # Build precautions from contraindications + risks + precautions
        all_precautions: list[str] = []
        for src in (contraindications, risks, precautions):
            if src:
                all_precautions.extend(self._split_lines(src))

        # Aliases can come from breadcrumb or alternative names in page
        aliases: list[str] = []

        # Provenance
        provenance = ProvenanceInfo(
            source_site="haodf.com",
            source_url=page.url,
        )

        treatment = TreatmentEntity(
            standard_name=name,
            aliases=aliases,
            description=description or None,
            applicable_diseases=diseases,
            method=method,
            precautions=all_precautions,
            source_sites=["haodf.com"],
            source_urls=[page.url],
            field_provenance=self._build_provenance(name, provenance),
        )

        entity_data = treatment.model_dump()
        return ParseResult(
            entity_type="treatment",
            entity_data=entity_data,
            warnings=warnings,
            confidence=0.85,
        )

    # ── extraction helpers ──────────────────────────────────────────────────

    def _extract_name(self, soup: BeautifulSoup) -> str:
        h1 = soup.find("h1")
        if h1:
            return clean_html(str(h1))
        return ""

    def _extract_departments(self, soup: BeautifulSoup) -> str:
        faculty = soup.select_one(".info-faculty")
        if faculty:
            text = faculty.get_text(strip=True)
            text = re.sub(r"^就诊科室[：:]\s*", "", text)
            return clean_html(text)
        return ""

    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """Extract main description from .content-left or .h-article blocks."""
        content_el = soup.select_one(".content-left")
        if not content_el:
            content_el = soup.select_one(".h-article")
        if not content_el:
            return ""

        # Collect paragraph text, skipping nested nav/header elements
        parts: list[str] = []
        for child in content_el.find_all(["p", "div", "section", "article"], recursive=True):
            if child.name == "div" and child.get("class"):
                classes = " ".join(child.get("class", []))
                if any(skip in classes for skip in ("nav", "header", "footer", "sidebar", "bread")):
                    continue
            text = child.get_text(strip=True)
            if text and len(text) > 10:
                parts.append(text)

        return clean_html("\n".join(parts))

    def _extract_sections(self, soup: BeautifulSoup) -> dict[str, str]:
        """Extract content from h2/h3-headed sections on jieshao.html."""
        result: dict[str, str] = {}
        reverse_map = {v: k for k, v in _SECTION_HEADINGS.items()}

        # First try: look for sections within .h-article or .content-left
        container = soup.select_one(".h-article, .content-left")
        if not container:
            container = soup

        all_headings = container.find_all(["h2", "h3", "strong"])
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
                if hasattr(sibling, "name") and sibling.name in ("h2", "h3", "strong"):
                    # Check if this sibling is another known heading
                    sib_text = sibling.get_text(strip=True)
                    is_known = any(zh in sib_text for zh in reverse_map)
                    if is_known:
                        break
                text = self._element_text(sibling)
                if text:
                    parts.append(text)
                sibling = sibling.next_sibling

            content = "\n".join(parts).strip()
            if content:
                result[field_key] = content

        return result

    # ── utility methods ─────────────────────────────────────────────────────

    def _element_text(self, elem: Any) -> str:
        if elem is None:
            return ""
        if hasattr(elem, "get_text"):
            return elem.get_text(strip=True)
        return str(elem).strip()

    def _split_lines(self, text: str) -> list[str]:
        if not text:
            return []
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        cleaned = []
        for line in lines:
            cleaned_line = re.sub(r"^\d+[\.\、\)）]\s*", "", line).strip()
            if cleaned_line:
                cleaned.append(cleaned_line)
        return list(dict.fromkeys(cleaned))

    def _build_provenance(
        self, name: str, base: ProvenanceInfo
    ) -> dict[str, list[ProvenanceInfo]]:
        fields = [
            "standard_name", "aliases", "description",
            "applicable_diseases", "method", "precautions",
        ]
        return {f: [base] for f in fields}
