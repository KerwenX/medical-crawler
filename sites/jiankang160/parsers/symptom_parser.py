"""Symptom detail parser for jiankang160 (disease.91160.com).

Parses symptom detail pages into SymptomEntity.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from core.extractor.field_helpers import (
    safe_extract,
    safe_extract_text,
    safe_extract_list,
    extract_table,
)
from core.extractor.text_cleaner import clean_html, list_from_html
from core.parser.base_parser import BaseParser
from schemas.common import (
    FetchedPage,
    ParseResult,
    ProvenanceInfo,
    make_entity_id,
    utc_now_iso,
)


class Jiankang160SymptomParser(BaseParser):
    """Parse symptom detail pages from disease.91160.com.

    Typical page structure:
      - h1: symptom name
      - Description section
      - "常见于" or "可能疾病" list
      - "就诊科室" information
      - "常见检查" list
      - "常见伴随症状" related symptoms
    """

    def can_parse(self, page: FetchedPage) -> bool:
        if page.detected_page_type == "SYMPTOM_DETAIL":
            return True
        url = page.url.lower()
        return "/symptom/" in url or "symptom" in url

    def parse(self, page: FetchedPage) -> ParseResult:
        warnings: list[str] = []
        errors: list[str] = []

        if not page.html:
            return ParseResult(
                entity_type="symptom",
                entity_data={},
                errors=["Empty HTML content"],
            )

        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception as exc:
            return ParseResult(
                entity_type="symptom",
                entity_data={},
                errors=[f"BeautifulSoup parse failed: {exc}"],
            )

        source_url = page.url
        source_site = "jiankang160"

        def _provenance(field: str, confidence: float = 1.0) -> ProvenanceInfo:
            return ProvenanceInfo(
                source_site=source_site,
                source_url=source_url,
                confidence=confidence,
            )

        # ── Symptom name ─────────────────────────────────────────────────────
        standard_name = ""
        name_selectors = [
            "h1", ".symptom-name", ".title", ".symptom-title",
            ".detail-title", ".article-title", "h2",
        ]
        for sel in name_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                standard_name = el.get_text(strip=True)
                break

        if not standard_name:
            title_tag = soup.find("title")
            if title_tag:
                raw_title = title_tag.get_text(strip=True)
                for sep in (" — ", " - ", " | ", "｜", "_"):
                    if sep in raw_title:
                        standard_name = raw_title.split(sep)[0].strip()
                        break
                else:
                    standard_name = raw_title

        if not standard_name:
            errors.append("Could not extract symptom name")
            standard_name = "unknown_symptom"
            warnings.append("Symptom name not found; using fallback")

        # ── Aliases ──────────────────────────────────────────────────────────
        aliases: list[str] = []
        alias_el = soup.select_one(
            ".alias, .aliases, .bie-ming, " "td:-soup-contains('别名'), th:-soup-contains('别名')"
        )
        if alias_el:
            alias_text = alias_el.get_text(strip=True)
            alias_text = alias_text.replace("别名", "").replace("：", "").replace(":", "")
            for a in alias_text.split("、"):
                a = a.strip().rstrip("，,")
                if a and a != standard_name:
                    aliases.append(a)

        # ── Info table ───────────────────────────────────────────────────────
        info_table = self._extract_info_table(soup)

        # ── Description ──────────────────────────────────────────────────────
        description: str | None = None
        desc_selectors = [
            ".symptom-desc", ".description", ".detail-con p:first-of-type",
            ".symptom-intro", ".intro", "div:has(> h2:-soup-contains('概述'))",
            "div:has(> h3:-soup-contains('概述'))", "div:has(> h2:-soup-contains('症状描述'))",
        ]
        for sel in desc_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                description = clean_html(str(el))
                break

        if not description:
            s = self._field(info_table, "概述", "症状描述", "description")
            if s:
                description = s

        if not description:
            # Fallback: first meaningful paragraph in main content
            main_content = soup.select_one(
                ".detail-con, .content, .symptom-content, .article-content, .main-con"
            )
            if main_content:
                first_p = main_content.find("p")
                if first_p:
                    text = first_p.get_text(strip=True)
                    if len(text) > 10:
                        description = text

        if not description and not errors:
            warnings.append("Symptom description not found")

        # ── Possible diseases / 可能疾病 ──────────────────────────────────────
        possible_diseases = self._extract_list_from_section(
            soup, ["可能疾病", "常见于", "提示疾病", "相关疾病", "常见疾病", "disease", "possible"],
            self._field(info_table, "可能疾病", "常见于", "disease", "possible diseases", "possible")
        )

        # ── Departments / 就诊科室 ───────────────────────────────────────────
        departments: list[str] = []
        dept_raw = self._field(info_table, "就诊科室", "科室", "department")
        if dept_raw:
            departments = [d.strip() for d in dept_raw.replace("、", ",").split(",") if d.strip()]
        if not departments:
            departments = self._extract_list_from_section(
                soup, ["就诊科室", "科室", "department"], ""
            )

        # ── Related symptoms / 伴随症状 ───────────────────────────────────────
        related_symptoms = self._extract_list_from_section(
            soup, ["伴随症状", "相关症状", "常见伴随症状", "类似症状", "并发症状", "related", "accompanying"],
            self._field(info_table, "伴随症状", "相关症状", "related", "accompanying symptoms", "accompanying")
        )

        # ── Checks / 常见检查 ────────────────────────────────────────────────
        checks = self._extract_list_from_section(
            soup, ["常见检查", "检查项目", "检查建议", "相关检查", "check", "common"],
            self._field(info_table, "常见检查", "检查", "check", "common checks", "common")
        )

        # ── Source URLs ──────────────────────────────────────────────────────
        source_urls = [source_url]

        # ── Provenance ───────────────────────────────────────────────────────
        field_provenance: dict[str, list[ProvenanceInfo]] = {}
        for field in ["standard_name", "description", "possible_diseases",
                       "departments", "related_symptoms", "checks"]:
            field_provenance[field] = [_provenance(field)]

        # ── Build entity data ────────────────────────────────────────────────
        symptom_id = make_entity_id("sym")

        entity_data = {
            "entity_type": "symptom",
            "symptom_id": symptom_id,
            "standard_name": standard_name,
            "aliases": aliases,
            "description": description,
            "possible_diseases": possible_diseases,
            "departments": departments,
            "related_symptoms": related_symptoms,
            "checks": checks,
            "source_sites": [source_site],
            "source_urls": source_urls,
            "field_provenance": {k: [p.model_dump() for p in v] for k, v in field_provenance.items()},
            "updated_at": utc_now_iso(),
        }

        # ── Relations ────────────────────────────────────────────────────────
        relations: list[dict] = []
        for disease in possible_diseases:
            relations.append({
                "subject_id": symptom_id,
                "predicate": "symptom_may_indicate_disease",
                "object_id": f"dis_{disease}",
                "object_name": disease,
            })
        for dept in departments:
            relations.append({
                "subject_id": symptom_id,
                "predicate": "symptom_belongs_to_department",
                "object_id": f"dept_{dept}",
                "object_name": dept,
            })

        return ParseResult(
            entity_type="symptom",
            entity_data=entity_data,
            relations=relations,
            confidence=0.95,
            warnings=warnings,
            errors=errors,
        )

    # ── Helper methods ───────────────────────────────────────────────────────

    @staticmethod
    def _field(info: dict[str, str], *keys: str) -> str:
        """Look up a key in the info table with multiple fallback names."""
        for k in keys:
            v = info.get(k, "")
            if v:
                return v
        return ""

    @staticmethod
    def _extract_info_table(soup: BeautifulSoup) -> dict[str, str]:
        """Extract the attribute table from symptom pages."""
        table_selectors = [
            ".symptom-info table", ".info-table", ".detail-table",
            ".attr-table", ".symptom-attr table", "table.detail",
            ".info-box table", ".info-con table", ".symptom-base table",
            "table:has(td:-soup-contains('就诊科室'))", "table:has(td:-soup-contains('可能疾病'))",
        ]
        for sel in table_selectors:
            result = extract_table(soup, sel)
            if result:
                return result

        # Fallback: any table with key-value rows
        for table in soup.find_all("table"):
            result: dict[str, str] = {}
            rows = table.find_all("tr")
            for row in rows:
                cells = row.find_all(["th", "td"])
                if len(cells) >= 2:
                    key = cells[0].get_text(strip=True).rstrip(":：")
                    value = clean_html(str(cells[1]))
                    if key and value:
                        result[key] = value
            if len(result) >= 2:
                return result

        return {}

    @staticmethod
    def _extract_list_from_section(
        soup: BeautifulSoup,
        keywords: list[str],
        fallback_text: str = "",
    ) -> list[str]:
        """Extract a list from a section identified by keyword heading.

        Walks siblings after the heading until the next heading, then
        collects <li> and ;-split text content.
        """
        results: list[str] = []

        for kw in keywords:
            heading = soup.find(
                lambda tag: (
                    tag.name in ("h2", "h3", "h4", "strong", "b") and
                    kw in (tag.get_text(strip=True) or "")
                )
            )
            if not heading:
                heading = soup.select_one(
                    f".section-title:-soup-contains('{kw}'), "
                    f".tab-title:-soup-contains('{kw}')"
                )
            if not heading:
                continue

            content_elements: list = []
            for sibling in heading.next_siblings:
                if hasattr(sibling, "name") and sibling.name in ("h2", "h3", "h4"):
                    break
                if hasattr(sibling, "find_all"):
                    content_elements.append(sibling)

            for el in content_elements:
                for li in el.find_all("li"):
                    text = li.get_text(strip=True)
                    if text and text not in results:
                        results.append(text)

                for p_tag in el.find_all("p"):
                    text = p_tag.get_text(strip=True)
                    if text and len(text) > 1 and len(text) < 200 and text not in results:
                        results.append(text)

                text_content = el.get_text(separator="\n")
                for separator in ("；", ";"):
                    if separator in text_content:
                        for part in text_content.split(separator):
                            part = part.strip().lstrip("、,").strip()
                            if part and part not in results:
                                results.append(part)
                        break

            if results:
                break

        if not results and fallback_text:
            for sep in ("；", ";"):
                if sep in fallback_text:
                    results = [p.strip() for p in fallback_text.split(sep) if p.strip()]
                    break
            if not results:
                results = [fallback_text.strip()]

        return results
