"""微医 drug detail parser."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from core.parser.base_parser import BaseParser
from core.extractor.field_helpers import (
    extract_jsonld,
    extract_meta,
    extract_table,
    safe_extract,
    safe_extract_text,
    safe_extract_list,
)
from core.extractor.text_cleaner import clean_html
from schemas.common import FetchedPage, ParseResult, ProvenanceInfo
from schemas.drug import DrugEntity


class WeiyiDrugParser(BaseParser):
    """Parse drug detail pages from wedic.guahao.com."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if the page contains drug detail content."""
        if not page.html:
            return False
        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception:
            return False

        # URL-based check
        path = page.url.split("?")[0]
        if re.search(r"/drug/|/drug-", path):
            return True

        # Content-based heuristics
        indicators = [
            "药品",
            "适应症",
            "用法用量",
            "不良反应",
            "禁忌",
            "药物相互作用",
            "药品名称",
            "通用名",
            "商品名",
            "药理作用",
        ]
        text = soup.get_text()[:5000]
        matches = sum(1 for kw in indicators if kw in text)
        return matches >= 2

    def parse(self, page: FetchedPage) -> ParseResult:
        """Extract DrugEntity from the page."""
        soup = BeautifulSoup(page.html, "lxml")
        provenance = ProvenanceInfo(
            source_site="wedic.guahao.com",
            source_url=page.url,
        )
        warnings: list[str] = []

        # ── Drug name ────────────────────────────────────────────────────

        name = self._extract_drug_name(soup, page)
        if not name:
            return ParseResult(
                entity_type="drug",
                entity_data={},
                warnings=warnings,
                errors=["Could not extract drug name"],
                confidence=0.0,
            )

        # ── Properties table ─────────────────────────────────────────────

        props = self._extract_property_table(soup)

        # ── Section-based extraction ─────────────────────────────────────

        sections = self._extract_sections(soup)

        # ── Build entity ─────────────────────────────────────────────────

        drug = DrugEntity(
            standard_name=name,
            generic_name=props.get("通用名") or props.get("通用名称"),
            brand_names=self._split_list(props.get("商品名") or props.get("品牌名称")),
            indications=self._split_list(props.get("适应症") or sections.get("适应症")),
            dosage=props.get("用法用量") or sections.get("用法用量"),
            contraindications=self._split_list(props.get("禁忌") or sections.get("禁忌")),
            adverse_reactions=self._split_list(props.get("不良反应") or sections.get("不良反应")),
            precautions=self._split_list(props.get("注意事项") or sections.get("注意事项")),
            interactions=self._split_list(props.get("药物相互作用") or sections.get("药物相互作用")),
            related_diseases=self._split_list(props.get("相关疾病") or sections.get("相关疾病")),
            source_sites=["wedic.guahao.com"],
            source_urls=[page.url],
            field_provenance={},
        )

        return ParseResult(
            entity_type="drug",
            entity_data=drug.model_dump(),
            warnings=warnings,
            confidence=0.9,
        )

    # ── Private extraction helpers ───────────────────────────────────────

    @staticmethod
    def _extract_drug_name(soup: BeautifulSoup, page: FetchedPage) -> str | None:
        """Extract drug name from page."""
        selectors = [
            ".drug-name",
            ".drug-title",
            "h1",
            ".title",
            ".article-title",
            ".detail-title",
            "[class*='drug-name']",
            "[class*='drugName']",
            ".name",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                text = el.get_text(strip=True)
                if 2 <= len(text) <= 100:
                    return text

        # Fallback: JSON-LD
        jsonld = extract_jsonld(soup)
        if jsonld:
            for key in ("name", "headline"):
                val = jsonld.get(key)
                if val and isinstance(val, str) and 2 <= len(val) <= 100:
                    return val

        # Fallback: page title
        if page.title:
            title = page.title.strip()
            for suffix in ["_微医", "- 微医", "| 微医", "_药品百科"]:
                if suffix in title:
                    title = title[:title.index(suffix)]
            if 2 <= len(title) <= 100:
                return title.strip()

        return None

    @staticmethod
    def _extract_property_table(soup: BeautifulSoup) -> dict[str, str]:
        """Extract key-value properties from drug info tables."""
        result: dict[str, str] = {}

        # Method 1: .info-list or property list structure
        for row in soup.select(".info-list li, .info-list .item, .info-item, .drug-info .item"):
            label_el = row.select_one("label, .label, .key, dt, th, .attr-name")
            value_el = row.select_one("span, .value, .val, dd, td, .attr-value")
            if label_el and value_el:
                key = label_el.get_text(strip=True).rstrip(":：")
                val = clean_html(str(value_el))
                if key and val and len(key) < 20:
                    result[key] = val

        # Method 2: table structure
        if not result:
            result = extract_table(soup, ".info-list table, .drug-table, table.info, .info-table, .drug-info")

        # Method 3: dl/dt/dd
        if not result:
            for dl in soup.select("dl"):
                dts = dl.find_all("dt")
                dds = dl.find_all("dd")
                for dt, dd in zip(dts, dds):
                    key = dt.get_text(strip=True).rstrip(":：")
                    val = clean_html(str(dd))
                    if key and val and len(key) < 20:
                        result[key] = val

        return result

    @staticmethod
    def _extract_sections(soup: BeautifulSoup) -> dict[str, str]:
        """Extract content sections from drug detail page."""
        result: dict[str, str] = {}

        heading_map = {
            "适应症": "适应症", "适应症/功能主治": "适应症",
            "用法用量": "用法用量", "用法与用量": "用法用量",
            "不良反应": "不良反应", "药物不良反应": "不良反应",
            "禁忌": "禁忌", "禁忌症": "禁忌",
            "注意事项": "注意事项",
            "药物相互作用": "药物相互作用", "相互作用": "药物相互作用",
            "药理作用": "药理作用", "药理毒理": "药理作用",
            "相关疾病": "相关疾病",
            "药品名称": "药品名称",
        }

        headings = soup.select("h2, h3, h4, .section-title, .sub-title, strong.title")

        for heading_el in headings:
            heading_text = heading_el.get_text(strip=True)
            canonical_key = None
            for label, canonical in heading_map.items():
                if label in heading_text:
                    canonical_key = canonical
                    break

            if not canonical_key:
                continue

            content_parts = []
            sibling = heading_el.find_next_sibling()
            while sibling and sibling.name not in ("h2", "h3", "h4"):
                if sibling.name in ("div", "section", "p", "ul", "ol", "article"):
                    content_parts.append(str(sibling))
                sibling = sibling.find_next_sibling()

            if content_parts:
                text = clean_html("".join(content_parts))
                if text:
                    result[canonical_key] = text

        # Fallback: class-based sections
        section_selectors = {
            "适应症": [".drug-indication", ".indication", "#indication"],
            "用法用量": [".drug-dosage", ".dosage", "#dosage"],
            "不良反应": [".drug-adverse", ".adverse-reaction", "#adverse"],
            "禁忌": [".drug-contraindication", ".contraindication", "#contraindication"],
            "注意事项": [".drug-precaution", ".precaution", "#precaution"],
            "药物相互作用": [".drug-interaction", ".interaction", "#interaction"],
        }

        for field, selectors in section_selectors.items():
            if field not in result:
                for sel in selectors:
                    content = safe_extract(soup, sel)
                    if content:
                        result[field] = content
                        break

        return result

    @staticmethod
    def _split_list(text: str | None) -> list[str]:
        """Split a comma/newline-separated string into a list."""
        if not text:
            return []
        items = re.split(r"[，,、；;\n]+", text)
        return [item.strip() for item in items if item.strip()]
