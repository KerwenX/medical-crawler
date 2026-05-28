"""Parse disease detail pages from chunyuyisheng.com /pc/disease/{id}/

Typical page structure:
  - h1 or .disease-name: disease name
  - .disease-summary or .disease-intro: summary text
  - Info table with fields: 别名, 英文名, 就诊科室, 常见病因, 常见症状, 检查方式, 治疗方式
  - Sections with headings: 疾病介绍, 病因, 症状, 检查, 治疗, 预防, 用药
  - Related diseases sidebar or bottom list
"""

from __future__ import annotations

import re
from typing import Optional

from bs4 import BeautifulSoup, Tag

from core.parser.base_parser import BaseParser
from core.extractor.field_helpers import safe_extract, extract_table
from schemas.common import FetchedPage, ParseResult
from schemas.disease import DiseaseEntity


# ── Section heading labels ─────────────────────────────────────────────────

_SECTION_LABELS = {
    "summary": re.compile(r"疾病(介绍|概述|简介)"),
    "causes": re.compile(r"(病因|常见病因|致病原因|发病原因)"),
    "symptoms": re.compile(r"(症状|常见症状|临床表现|临床症状)"),
    "checks": re.compile(r"(检查|检查方式|辅助检查|诊断检查)"),
    "treatments": re.compile(r"(治疗|治疗方案|治疗方式|治疗方法)"),
    "prevention": re.compile(r"(预防|预防措施|日常预防)"),
    "medications": re.compile(r"用药"),
    "diagnosis": re.compile(r"诊断"),
    "complications": re.compile(r"并发症"),
    "risk_groups": re.compile(r"(易感人群|高发人群|好发人群)"),
}


class DiseaseParser(BaseParser):
    """Parse disease detail pages from chunyu yisheng."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Return True if page looks like a disease detail page."""
        return "/pc/disease/" in page.url and page.detected_page_type in (
            "DISEASE_DETAIL",
            "disease_detail",
        )

    def parse(self, page: FetchedPage) -> ParseResult:
        """Extract DiseaseEntity from a disease detail page."""
        warnings: list[str] = []
        soup = BeautifulSoup(page.html, "lxml")

        # ── Disease name ───────────────────────────────────────────────
        name = self._extract_name(soup)
        if not name:
            return ParseResult(
                entity_type="disease",
                entity_data={},
                warnings=["Could not extract disease name"],
                errors=["No disease name found"],
                confidence=0.0,
            )

        # ── Aliases ────────────────────────────────────────────────────
        aliases = self._extract_aliases(soup)

        # ── Summary ────────────────────────────────────────────────────
        summary = self._extract_summary(soup)

        # ── Info table fields ──────────────────────────────────────────
        info = self._extract_info_table(soup)

        # ── Extract named sections ─────────────────────────────────────
        sections = self._extract_sections(soup)

        # ── Departments ───────────────────────────────────────────────
        departments = self._extract_departments(soup, info)

        # ── Related diseases ───────────────────────────────────────────
        related_diseases = self._extract_related_diseases(soup)

        # ── Assemble entity ────────────────────────────────────────────
        entity = DiseaseEntity(
            standard_name=name,
            aliases=aliases,
            summary=summary,
            causes=sections.get("causes", []),
            symptoms=sections.get("symptoms", []),
            checks=sections.get("checks", []),
            diagnosis=sections.get("diagnosis", []),
            treatments=sections.get("treatments", []),
            medications=sections.get("medications", []),
            departments=departments,
            prevention=sections.get("prevention", []),
            complications=sections.get("complications", []),
            related_diseases=related_diseases,
            risk_groups=sections.get("risk_groups", []),
            source_sites=[self.parser_name],
            source_urls=[page.url],
        )

        return ParseResult(
            entity_type="disease",
            entity_data=entity.model_dump(),
            warnings=warnings,
            confidence=1.0,
            additional_entities=self._build_check_treatment_entities(
                sections.get("checks", []),
                sections.get("treatments", []),
                name,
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

    # ── Private extraction helpers ─────────────────────────────────────────

    @staticmethod
    def _extract_name(soup: BeautifulSoup) -> str:
        """Extract disease name from h1, .disease-name, or page title."""
        for selector in ("h1", ".disease-name", ".disease-title", "h2.disease-name"):
            el = soup.select_one(selector)
            if el and el.get_text(strip=True):
                return el.get_text(strip=True)
        # Fallback: title tag
        title_tag = soup.find("title")
        if title_tag:
            title = title_tag.get_text(strip=True)
            # Remove site suffix
            for suffix in ("_春雨医生", "- 春雨医生", "| 春雨医生"):
                title = title.replace(suffix, "").strip()
            if title:
                return title
        return ""

    @staticmethod
    def _extract_aliases(soup: BeautifulSoup) -> list[str]:
        """Extract aliases from page metadata or info table."""
        # Try .alias or .disease-alias
        alias_el = soup.select_one(".alias, .disease-alias, .aliases")
        if alias_el:
            text = alias_el.get_text(strip=True)
            return _split_list_text(text)

        # Try meta keywords
        meta = soup.find("meta", attrs={"name": "keywords"})
        if meta and meta.get("content"):
            keywords = [k.strip() for k in meta["content"].split(",") if k.strip()]
            if len(keywords) > 1:
                return keywords[1:]

        return []

    @staticmethod
    def _extract_summary(soup: BeautifulSoup) -> Optional[str]:
        """Extract disease summary text."""
        for selector in (
            ".disease-summary",
            ".disease-intro",
            ".disease-desc",
            ".disease-description",
            ".disease-abstract",
            ".intro-text",
        ):
            text = safe_extract(soup, selector)
            if text:
                return text

        # Fallback: meta description
        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            return meta["content"].strip()

        return None

    @staticmethod
    def _extract_info_table(soup: BeautifulSoup) -> dict[str, str]:
        """Extract key-value pairs from the disease info table."""
        for selector in (
            ".disease-info-table",
            ".info-table",
            ".disease-table",
            ".disease-attr",
            "table",
        ):
            info = extract_table(soup, selector)
            if info:
                return info
        return {}

    def _extract_departments(
        self,
        soup: BeautifulSoup,
        info: dict[str, str],
    ) -> list[str]:
        """Extract hospital departments treating this disease."""
        # Try info table first
        for key in ("就诊科室", "科室", "挂号科室", "departments"):
            if key in info:
                return _split_list_text(info[key])

        # Try elements
        for selector in (".department", ".departments", ".keshi"):
            el = soup.select_one(selector)
            if el:
                return _split_list_text(el.get_text(strip=True))

        return []

    def _extract_sections(self, soup: BeautifulSoup) -> dict[str, list[str]]:
        """Extract named content sections from the page."""
        results: dict[str, list[str]] = {}

        for field, pattern in _SECTION_LABELS.items():
            content = self._find_section_content(soup, pattern)
            if content:
                results[field] = content

        return results

    @staticmethod
    def _find_section_content(
        soup: BeautifulSoup,
        heading_pattern: re.Pattern,
    ) -> list[str]:
        """Find a section by heading pattern and extract its content paragraphs."""
        # Find the heading element
        heading: Optional[Tag] = None
        for tag in soup.find_all(["h2", "h3", "h4", "strong", "b"]):
            text = tag.get_text(strip=True)
            if heading_pattern.search(text):
                heading = tag
                break

        if heading is None:
            return []

        # Collect text from sibling elements until next heading
        items: list[str] = []
        sibling = heading.find_next_sibling()
        while sibling:
            if isinstance(sibling, Tag):
                if sibling.name in ("h2", "h3", "h4"):
                    break
                text = sibling.get_text(strip=True)
                if text:
                    items.append(text)
            sibling = sibling.find_next_sibling()

        return items

    @staticmethod
    def _extract_related_diseases(soup: BeautifulSoup) -> list[str]:
        """Extract related diseases from sidebar or bottom area."""
        for selector in (
            ".related-disease a",
            ".related-diseases a",
            ".disease-related a",
            ".reco-disease a",
            ".similar-disease a",
        ):
            links = soup.select(selector)
            if links:
                return [a.get_text(strip=True) for a in links if a.get_text(strip=True)]

        # Try a wider sidebar approach
        sidebar = soup.select_one(".sidebar, .aside, .right-side, .related")
        if sidebar:
            return [a.get_text(strip=True) for a in sidebar.find_all("a") if a.get_text(strip=True)]

        return []


# ── Helpers ────────────────────────────────────────────────────────────────


def _split_list_text(text: str, sep: str = r"[,，、\s]+") -> list[str]:
    """Split text by separators and return non-empty items."""
    if not text:
        return []
    items = re.split(sep, text)
    return [item.strip() for item in items if item.strip()]


def _extract_list_items(element: Tag) -> list[str]:
    """Extract text from descendant <li> or <p> elements."""
    items: list[str] = []
    for tag in element.find_all(["li", "p"]):
        text = tag.get_text(strip=True)
        if text:
            items.append(text)
    if not items:
        text = element.get_text(strip=True)
        if text:
            items.append(text)
    return items
