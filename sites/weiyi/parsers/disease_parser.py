"""微医 disease detail parser — /word/{id} pages."""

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
from schemas.common import FetchedPage, ParseResult, ProvenanceInfo, SourceName
from schemas.disease import DiseaseEntity


class WeiyiDiseaseParser(BaseParser):
    """Parse disease detail pages from wedic.guahao.com/word/{id}."""

    # ── BaseParser interface ─────────────────────────────────────────────

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if the page contains disease detail content."""
        if not page.html:
            return False
        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception:
            return False

        # Heuristic: look for disease-specific content markers
        indicators = [
            soup.select_one(".disease-name"),
            soup.select_one("h1"),
            soup.select_one(".info-list"),
            soup.select_one("[class*='disease']"),
            soup.select_one("[class*='disease-overview']"),
            soup.select_one(".article-detail"),
        ]
        return any(el is not None for el in indicators)

    def parse(self, page: FetchedPage) -> ParseResult:
        """Extract DiseaseEntity from the page."""
        soup = BeautifulSoup(page.html, "lxml")
        provenance = ProvenanceInfo(
            source_site="wedic.guahao.com",
            source_url=page.url,
        )
        warnings: list[str] = []

        # ── Disease name ─────────────────────────────────────────────────

        name = self._extract_disease_name(soup, page)
        if not name:
            return ParseResult(
                entity_type="disease",
                entity_data={},
                warnings=warnings,
                errors=["Could not extract disease name"],
                confidence=0.0,
            )

        # ── Basic properties (from info-list / table) ────────────────────

        aliases = self._extract_aliases(soup)
        properties = self._extract_property_table(soup)

        # ── Section-based extraction ─────────────────────────────────────

        sections = self._extract_sections(soup)

        # ── Build entity ─────────────────────────────────────────────────

        source_names = [SourceName(name=name, source_site="wedic.guahao.com", source_url=page.url)]

        checks_list = (
            self._split_list(properties.get("检查"))
            or self._split_list(sections.get("检查"))
        )
        treatments_list = (
            self._split_list(properties.get("治疗"))
            or self._split_list(sections.get("治疗"))
        )

        disease = DiseaseEntity(
            standard_name=name,
            aliases=aliases,
            source_names=source_names,
            summary=properties.get("概述") or sections.get("概述") or sections.get("疾病概述"),
            causes=self._split_list(properties.get("病因"))
                   or self._split_list(sections.get("病因")),
            symptoms=self._split_list(properties.get("症状"))
                     or self._split_list(sections.get("症状")),
            checks=checks_list,
            treatments=treatments_list,
            medications=self._split_list(properties.get("药品"))
                        or self._split_list(sections.get("用药")),
            departments=self._split_list(properties.get("科室"))
                        or self._split_list(properties.get("就诊科室")),
            prevention=self._split_list(properties.get("预防"))
                       or self._split_list(sections.get("预防")),
            complications=self._split_list(properties.get("并发症"))
                          or self._split_list(sections.get("并发症")),
            related_diseases=self._split_list(sections.get("相关疾病")),
            risk_groups=self._split_list(properties.get("人群"))
                        or self._split_list(properties.get("易感人群")),
            source_sites=["wedic.guahao.com"],
            source_urls=[page.url],
            field_provenance={},
        )

        return ParseResult(
            entity_type="disease",
            entity_data=disease.model_dump(),
            warnings=warnings,
            confidence=0.9,
            additional_entities=self._build_check_treatment_entities(
                checks_list, treatments_list, name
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

    # ── Private extraction helpers ───────────────────────────────────────

    @staticmethod
    def _extract_disease_name(soup: BeautifulSoup, page: FetchedPage) -> str | None:
        """Extract disease name from multiple possible locations."""
        selectors = [
            ".disease-name",
            ".dis-name",
            "h1",
            ".title",
            ".article-title",
            ".detail-title",
            "[class*='disease-name']",
            "[class*='disName']",
            ".name",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                text = el.get_text(strip=True)
                # Sanity check: name should be 2-30 chars, mostly Chinese
                if 2 <= len(text) <= 100:
                    return text

        # Fallback: use the first h1 in jsonld
        jsonld = extract_jsonld(soup)
        if jsonld:
            for key in ("name", "headline", "title"):
                val = jsonld.get(key)
                if val and isinstance(val, str) and 2 <= len(val) <= 100:
                    return val

        # Fallback: use page title
        if page.title:
            # Strip common suffixes
            title = page.title.strip()
            for suffix in ["_微医", "- 微医", "| 微医", "_疾病百科", "- 疾病百科"]:
                if suffix in title:
                    title = title[:title.index(suffix)]
            if 2 <= len(title) <= 100:
                return title.strip()

        return None

    @staticmethod
    def _extract_aliases(soup: BeautifulSoup) -> list[str]:
        """Extract disease aliases / alternative names."""
        aliases = []

        # From info-list / property rows
        for label_el in soup.select(".info-item label, .info-label, .label, th"):
            label_text = label_el.get_text(strip=True)
            if "别名" in label_text or "又称" in label_text or "英文" in label_text:
                # Get adjacent value
                value_el = label_el.find_next("span") or label_el.find_next("td")
                if not value_el:
                    value_el = label_el.parent.find("td") or label_el.parent.find("span")
                if value_el:
                    val = value_el.get_text(strip=True).replace("：", "").replace(":", "")
                    if val:
                        aliases.append(val)

        # From meta
        meta_alias = extract_meta(soup, "keywords")
        if meta_alias:
            # keywords often contain disease name + aliases
            parts = [p.strip() for p in meta_alias.split(",") if p.strip()]
            for p in parts:
                if p not in aliases and len(p) >= 2:
                    aliases.append(p)

        return list(dict.fromkeys(aliases))  # dedup preserving order

    @staticmethod
    def _extract_property_table(soup: BeautifulSoup) -> dict[str, str]:
        """Extract key-value properties from info-list or property tables."""
        result: dict[str, str] = {}

        # Method 1: .info-list rows with label-value structure
        for row in soup.select(".info-list li, .info-list .item, .info-item"):
            label_el = row.select_one("label, .label, .key, dt, th")
            value_el = row.select_one("span, .value, .val, dd, td")
            if label_el and value_el:
                key = label_el.get_text(strip=True).rstrip(":：")
                val = clean_html(str(value_el))
                if key and val and len(key) < 20:
                    result[key] = val

        # Method 2: table-based extraction
        if not result:
            result = extract_table(soup, ".info-list table, .property-table, table.info, .info-table")

        # Method 3: dl/dt/dd structure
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
        """Extract content sections with heading-based navigation.

        Weiyi pages typically have content organized under headings like:
        疾病概述, 病因, 症状, 检查, 治疗, 预防, 用药指导, 相关疾病, etc.
        """
        result: dict[str, str] = {}

        # Common heading labels we care about, mapped to standardized field names
        heading_map = {
            "疾病概述": "概述", "概述": "概述", "疾病简介": "概述",
            "病因": "病因", "常见病因": "病因", "发病原因": "病因",
            "症状": "症状", "常见症状": "症状", "临床表现": "症状",
            "检查": "检查", "检查项目": "检查", "常见检查": "检查",
            "治疗": "治疗", "治疗方式": "治疗", "治疗方法": "治疗",
            "预防": "预防", "预防措施": "预防", "日常预防": "预防",
            "用药": "用药", "用药指导": "用药", "常用药品": "用药",
            "并发症": "并发症", "常见并发症": "并发症",
            "相关疾病": "相关疾病",
            "易感人群": "人群", "高危人群": "人群",
            "就诊科室": "科室", "科室": "科室",
            "诊断": "诊断", "诊断方法": "诊断",
        }

        # Find all h2/h3/h4 tags (section headings)
        headings = soup.select("h2, h3, h4, .section-title, .sub-title, strong.title")

        for i, heading_el in enumerate(headings):
            heading_text = heading_el.get_text(strip=True)
            # Match against known labels
            canonical_key = None
            for label, canonical in heading_map.items():
                if label in heading_text:
                    canonical_key = canonical
                    break

            if not canonical_key:
                continue

            # Collect all content until the next heading
            content_parts = []
            sibling = heading_el.find_next_sibling()
            while sibling and sibling.name not in ("h2", "h3", "h4"):
                if sibling.name in ("div", "section", "p", "ul", "ol", "article"):
                    content_parts.append(str(sibling))
                elif sibling.name == "br":
                    content_parts.append("\n")
                elif sibling.name == "span":
                    content_parts.append(str(sibling))
                sibling = sibling.find_next_sibling()

            if content_parts:
                text = clean_html("".join(content_parts))
                if text:
                    result[canonical_key] = text

        # Fallback: class-based sections
        section_selectors = {
            "概述": [".disease-overview", ".overview", ".disease-desc", "#overview"],
            "病因": [".disease-cause", ".cause", "#cause"],
            "症状": [".disease-symptom", ".symptom", "#symptom"],
            "检查": [".disease-check", ".check", "#check"],
            "治疗": [".disease-treatment", ".treatment", "#treatment"],
            "预防": [".disease-prevention", ".prevention", "#prevention"],
            "用药": [".disease-medication", ".medication", "#medication"],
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
