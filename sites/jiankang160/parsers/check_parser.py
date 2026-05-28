"""Check / Examination detail parser for jiankang160 (disease.91160.com).

Parses check/examination detail pages into CheckEntity.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from core.extractor.field_helpers import (
    safe_extract,
    safe_extract_text,
    extract_table,
)
from core.extractor.text_cleaner import clean_html
from core.parser.base_parser import BaseParser
from schemas.common import (
    FetchedPage,
    ParseResult,
    ProvenanceInfo,
    make_entity_id,
    utc_now_iso,
)


class Jiankang160CheckParser(BaseParser):
    """Parse check/examination detail pages from disease.91160.com.

    Typical page structure:
      - h1: check name
      - Aliases / 别名
      - Purpose / description / 检查目的
      - Applicable diseases / 适用疾病
      - Applicable symptoms / 适用症状
      - Preparation / 检查前准备
      - Procedure / 检查过程
      - Result interpretation / 指标解释 / 正常值
      - Precautions / 注意事项
    """

    def can_parse(self, page: FetchedPage) -> bool:
        if page.detected_page_type == "CHECK_DETAIL":
            return True
        url = page.url.lower()
        return any(kw in url for kw in ("/check", "/examination", "/jiancha"))

    def parse(self, page: FetchedPage) -> ParseResult:
        warnings: list[str] = []
        errors: list[str] = []

        if not page.html:
            return ParseResult(
                entity_type="check",
                entity_data={},
                errors=["Empty HTML content"],
            )

        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception as exc:
            return ParseResult(
                entity_type="check",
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

        # ── Check name ───────────────────────────────────────────────────────
        standard_name = ""
        name_selectors = [
            "h1", ".check-name", ".title", ".check-title",
            ".detail-title", ".article-title", ".exam-name",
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
            errors.append("Could not extract check name")
            standard_name = "unknown_check"
            warnings.append("Check name not found; using fallback")

        # ── Aliases ──────────────────────────────────────────────────────────
        aliases: list[str] = []
        alias_el = soup.select_one(
            ".alias, .aliases, .bie-ming, "
            "td:-soup-contains('别名'), th:-soup-contains('别名')"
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

        # ── Purpose / description / 检查目的 ─────────────────────────────────
        purpose: str | None = None
        purpose_selectors = [
            ".check-purpose", ".purpose", ".check-intro", ".exam-desc",
            "div:has(> h2:-soup-contains('检查目的'))", "div:has(> h3:-soup-contains('检查目的'))",
            "div:has(> h2:-soup-contains('概述'))", "div:has(> h3:-soup-contains('概述'))",
        ]
        for sel in purpose_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                purpose = clean_html(str(el))
                break

        if not purpose:
            purpose = self._field(info_table, "检查目的", "概述", "purpose")
        if not purpose:
            purpose = self._field(info_table, "检查意义", "临床意义")

        # ── Applicable diseases / 适用疾病 ──────────────────────────────────
        applicable_diseases = self._extract_list_from_section(
            soup, ["适用疾病", "相关疾病", "疾病", "applicable disease"],
            self._field(info_table, "适用疾病", "相关疾病", "applicable disease")
        )

        # ── Applicable symptoms / 适用症状 ──────────────────────────────────
        applicable_symptoms = self._extract_list_from_section(
            soup, ["适用症状", "相关症状", "检查症状", "applicable symptom"],
            self._field(info_table, "适用症状", "相关症状", "applicable symptom")
        )

        # ── Preparation / 检查前准备 ────────────────────────────────────────
        preparation: str | None = None
        prep_selectors = [".preparation", ".check-prep", ".exam-prep"]
        for sel in prep_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                preparation = clean_html(str(el))
                break

        if not preparation:
            preparation = self._field(info_table, "检查前准备", "注意事项", "preparation")

        if not preparation:
            preparation = self._extract_text_from_section(
                soup, ["检查前准备", "准备", "注意事项", "preparation"]
            )

        # ── Procedure / 检查过程 ────────────────────────────────────────────
        procedure: str | None = None
        proc_selectors = [".procedure", ".check-procedure", ".exam-process"]
        for sel in proc_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                procedure = clean_html(str(el))
                break

        if not procedure:
            procedure = self._field(info_table, "检查过程", "检查方法", "procedure")

        if not procedure:
            procedure = self._extract_text_from_section(
                soup, ["检查过程", "检查方法", "操作步骤", "procedure"]
            )

        # ── Result interpretation / 指标解释 ────────────────────────────────
        result_interpretation: str | None = None
        result_selectors = [
            ".result-interpretation", ".result", ".normal-values",
            ".interpretation", ".check-result",
        ]
        for sel in result_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                result_interpretation = clean_html(str(el))
                break

        if not result_interpretation:
            result_interpretation = self._field(
                info_table, "指标解释", "结果解读", "正常值", "interpretation"
            )

        if not result_interpretation:
            result_interpretation = self._extract_text_from_section(
                soup, ["指标解释", "结果解读", "正常值", "参考值", "interpretation"]
            )

        # ── Precautions / 注意事项 (separate from preparation) ──────────────
        precautions = self._extract_list_from_section(
            soup, ["注意事项", "注意", "precaution"],
            ""
        )

        # ── Source URLs ──────────────────────────────────────────────────────
        source_urls = [source_url]

        # ── Provenance ───────────────────────────────────────────────────────
        field_provenance: dict[str, list[ProvenanceInfo]] = {}
        for field in ["standard_name", "aliases", "purpose", "applicable_diseases",
                       "applicable_symptoms", "preparation", "procedure",
                       "result_interpretation", "precautions"]:
            field_provenance[field] = [_provenance(field)]

        # ── Build entity data ────────────────────────────────────────────────
        check_id = make_entity_id("chk")

        entity_data = {
            "entity_type": "check",
            "check_id": check_id,
            "standard_name": standard_name,
            "aliases": aliases,
            "purpose": purpose,
            "applicable_diseases": applicable_diseases,
            "applicable_symptoms": applicable_symptoms,
            "preparation": preparation,
            "procedure": procedure,
            "result_interpretation": result_interpretation,
            "precautions": precautions,
            "source_sites": [source_site],
            "source_urls": source_urls,
            "field_provenance": {k: [p.model_dump() for p in v] for k, v in field_provenance.items()},
            "updated_at": utc_now_iso(),
        }

        # ── Relations ────────────────────────────────────────────────────────
        relations: list[dict] = []
        for disease in applicable_diseases:
            relations.append({
                "subject_id": check_id,
                "predicate": "check_applies_to_disease",
                "object_id": f"dis_{disease}",
                "object_name": disease,
            })
        for sym in applicable_symptoms:
            relations.append({
                "subject_id": check_id,
                "predicate": "check_applies_to_symptom",
                "object_id": f"sym_{sym}",
                "object_name": sym,
            })

        return ParseResult(
            entity_type="check",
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
        """Extract the attribute table from check pages."""
        table_selectors = [
            ".check-info table", ".info-table", ".detail-table",
            ".attr-table", ".check-attr table", "table.detail",
            ".info-box table", ".info-con table", ".check-base table",
            "table:has(td:-soup-contains('别名'))", "table:has(td:-soup-contains('检查目的'))",
        ]
        for sel in table_selectors:
            result = extract_table(soup, sel)
            if result:
                return result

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

    @staticmethod
    def _extract_text_from_section(
        soup: BeautifulSoup,
        keywords: list[str],
    ) -> str | None:
        """Extract text content from a section identified by keyword heading.

        Walks siblings after the heading until the next heading, collects
        text from the first meaningful content block.
        """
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

            for sibling in heading.next_siblings:
                if hasattr(sibling, "name") and sibling.name in ("h2", "h3", "h4"):
                    break
                if hasattr(sibling, "get_text"):
                    text = clean_html(str(sibling))
                    if text and len(text) > 5:
                        return text
        return None
