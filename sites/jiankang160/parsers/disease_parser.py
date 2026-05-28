"""Disease detail parser for jiankang160 (disease.91160.com).

Parses /list.html?id={id} pages into DiseaseEntity.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from core.extractor.field_helpers import (
    safe_extract,
    safe_extract_text,
    safe_extract_list,
    extract_table,
)
from core.extractor.text_cleaner import clean_html
from core.parser.base_parser import BaseParser
from schemas.common import (
    FetchedPage,
    ParseResult,
    ProvenanceInfo,
    SourceName,
    make_entity_id,
    utc_now_iso,
)


class Jiankang160DiseaseParser(BaseParser):
    """Parse disease detail pages from disease.91160.com.

    Typical page structure:
      - h1 or .title: disease standard_name
      - .detail-con or .disease-info: main content area
      - Info table: key-value rows (别名, 英文名称, 就诊科室, 发病部位, etc.)
      - Tabbed sections: 概述, 病因, 症状, 检查, 治疗, 预防, 用药
      - Sidebar: sibling/related diseases
    """

    _can_parse_keywords = ("disease", "jibing", "疾病", "list.html")

    def can_parse(self, page: FetchedPage) -> bool:
        url = page.url.lower()
        if "/list.html?id=" in url:
            return True
        return False

    def parse(self, page: FetchedPage) -> ParseResult:
        warnings: list[str] = []
        errors: list[str] = []

        if not page.html:
            return ParseResult(
                entity_type="disease",
                entity_data={},
                errors=["Empty HTML content"],
            )

        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception as exc:
            return ParseResult(
                entity_type="disease",
                entity_data={},
                errors=[f"BeautifulSoup parse failed: {exc}"],
            )

        # ── Source tracking ──────────────────────────────────────────────────
        source_url = page.url
        source_site = "jiankang160"

        def _provenance(field: str, confidence: float = 1.0) -> ProvenanceInfo:
            return ProvenanceInfo(
                source_site=source_site,
                source_url=source_url,
                confidence=confidence,
            )

        # ── Disease name ─────────────────────────────────────────────────────
        standard_name = ""
        name_selectors = [
            "h1", ".disease-name", ".title", ".disease-title",
            ".detail-title", ".article-title", "h2",
        ]
        for sel in name_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                standard_name = el.get_text(strip=True)
                break

        if not standard_name:
            # Try title tag
            title_tag = soup.find("title")
            if title_tag:
                raw_title = title_tag.get_text(strip=True)
                # Strip site suffix like " — 健康160" or " - 91160"
                for sep in (" — ", " - ", " | ", "｜", "_"):
                    if sep in raw_title:
                        standard_name = raw_title.split(sep)[0].strip()
                        break
                else:
                    standard_name = raw_title

        if not standard_name:
            errors.append("Could not extract disease name")
            standard_name = "unknown"
            warnings.append("Disease name not found; using fallback")

        # ── Aliases ──────────────────────────────────────────────────────────
        aliases: list[str] = []

        alias_el = soup.select_one(
            ".alias, .aliases, .bie-ming, .other-name, "
            "td:-soup-contains('别名'), th:-soup-contains('别名')"
        )
        if alias_el:
            alias_text = alias_el.get_text(strip=True)
            alias_text = alias_text.replace("别名", "").replace("：", "").replace(":", "")
            for a in alias_text.split("、"):
                a = a.strip().rstrip("，,")
                if a and a != standard_name:
                    aliases.append(a)

        # ── Info table extraction ────────────────────────────────────────────
        info_table = self._extract_info_table(soup)

        # ── Summary / 概述 ───────────────────────────────────────────────────
        summary: str | None = None
        summary_sel = soup.select_one(
            ".gaishu, .overview, .summary, .disease-intro, .disease-desc, "
            ".info-intro, .disease-summary, .detail-summary, "
            "div:has(> h2:-soup-contains('概述')), div:has(> h3:-soup-contains('概述')), "
            "div:has(> h2:-soup-contains('简介')), div:has(> h3:-soup-contains('简介'))"
        )
        if summary_sel:
            summary = clean_html(str(summary_sel))
        if not summary:
            s = self._field(info_table, "概述", "简介", "overview", "introduction", "summary")
            if s:
                summary = s

        # ── Causes / 病因 ────────────────────────────────────────────────────
        causes = self._extract_list_from_section(
            soup, ["病因", "发病原因", "致病原因", "cause"],
            self._field(info_table, "发病原因", "病因", "cause")
        )
        if not causes:
            fallback = self._field(info_table, "病因", "cause")
            if fallback:
                causes = [c.strip() for c in fallback.replace("；", ";").split(";") if c.strip()]

        # ── Symptoms / 症状 ──────────────────────────────────────────────────
        symptoms = self._extract_list_from_section(
            soup, ["症状", "常见症状", "临床表现", "典型症状", "symptom"],
            self._field(info_table, "常见症状", "症状", "symptom")
        )

        # ── Checks / 检查 ────────────────────────────────────────────────────
        checks = self._extract_list_from_section(
            soup, ["检查", "实验室检查", "辅助检查", "检查项目", "check"],
            self._field(info_table, "检查", "检查项目", "check")
        )

        # ── Diagnosis / 诊断 ─────────────────────────────────────────────────
        diagnosis = self._extract_list_from_section(
            soup, ["诊断", "诊断标准", "鉴别诊断", "diagnosis"],
            self._field(info_table, "诊断", "diagnosis")
        )

        # ── Treatments / 治疗 ────────────────────────────────────────────────
        treatments = self._extract_list_from_section(
            soup, ["治疗", "治疗方法", "治疗方案", "treatment"],
            self._field(info_table, "治疗", "治疗方法", "treatment")
        )

        # ── Medications / 用药 ───────────────────────────────────────────────
        medications = self._extract_list_from_section(
            soup, ["用药", "药物治疗", "常见用药", "药品", "medication"],
            self._field(info_table, "用药", "药物治疗", "medication")
        )

        # ── Departments / 科室 ───────────────────────────────────────────────
        departments: list[str] = []
        dept_raw = self._field(info_table, "就诊科室", "科室", "department")
        if dept_raw:
            departments = [d.strip() for d in dept_raw.replace("、", ",").split(",") if d.strip()]
        if not departments:
            departments = self._extract_list_from_section(
                soup, ["就诊科室", "科室", "department"],
                ""
            )

        # ── Prevention / 预防 ────────────────────────────────────────────────
        prevention = self._extract_list_from_section(
            soup, ["预防", "预防措施", "prevention"],
            self._field(info_table, "预防", "预防措施", "prevention")
        )

        # ── Complications / 并发症 ───────────────────────────────────────────
        complications = self._extract_list_from_section(
            soup, ["并发症", "并发症候", "complication"],
            self._field(info_table, "并发症", "complication")
        )

        # ── Related diseases ─────────────────────────────────────────────────
        related_diseases: list[str] = []

        # From sidebar / sibling list
        related_containers = soup.select(
            ".related-disease, .sibling-disease, .related-list, "
            ".disease-related, .similar-disease, .relate-disease"
        )
        for container in related_containers:
            for a_tag in container.find_all("a"):
                text = a_tag.get_text(strip=True)
                if text and text != standard_name and text not in related_diseases:
                    related_diseases.append(text)

        # From info table
        related_raw = self._field(info_table, "相关疾病", "关联疾病", "related")
        if related_raw:
            for item in related_raw.replace("、", ",").split(","):
                item = item.strip()
                if item and item != standard_name and item not in related_diseases:
                    related_diseases.append(item)

        # ── Risk groups / 易感人群 ────────────────────────────────────────────
        risk_groups: list[str] = []
        risk_raw = self._field(info_table, "易感人群", "多发人群", "好发人群", "risk")
        if risk_raw:
            risk_groups = [r.strip() for r in risk_raw.replace("、", ",").split(",") if r.strip()]
        if not risk_groups:
            risk_groups = self._extract_list_from_section(
                soup, ["易感人群", "多发人群", "好发人群", "risk"],
                ""
            )

        # ── Source names/URLs ────────────────────────────────────────────────
        source_names: list[SourceName] = []
        for alias in aliases:
            source_names.append(SourceName(
                name=alias,
                source_site=source_site,
                source_url=source_url,
            ))
        source_names.append(SourceName(
            name=standard_name,
            source_site=source_site,
            source_url=source_url,
        ))

        source_urls = [source_url]

        # ── Provenance ───────────────────────────────────────────────────────
        field_provenance: dict[str, list[ProvenanceInfo]] = {}
        for field in ["standard_name", "summary", "symptoms", "causes", "checks",
                       "diagnosis", "treatments", "medications", "departments",
                       "prevention", "complications", "related_diseases", "risk_groups"]:
            field_provenance[field] = [_provenance(field)]

        # ── Build entity data ────────────────────────────────────────────────
        disease_id = make_entity_id("dis")

        entity_data = {
            "entity_type": "disease",
            "disease_id": disease_id,
            "standard_name": standard_name,
            "aliases": aliases,
            "source_names": [sn.model_dump() for sn in source_names],
            "summary": summary,
            "causes": causes,
            "symptoms": symptoms,
            "checks": checks,
            "diagnosis": diagnosis,
            "treatments": treatments,
            "medications": medications,
            "departments": departments,
            "prevention": prevention,
            "complications": complications,
            "related_diseases": related_diseases,
            "risk_groups": risk_groups,
            "source_sites": [source_site],
            "source_urls": source_urls,
            "field_provenance": {k: [p.model_dump() for p in v] for k, v in field_provenance.items()},
            "updated_at": utc_now_iso(),
        }

        # ── Relations ────────────────────────────────────────────────────────
        relations: list[dict] = []
        for dept in departments:
            relations.append({
                "subject_id": disease_id,
                "predicate": "disease_belongs_to_department",
                "object_id": f"dept_{dept}",
                "object_name": dept,
            })
        for sym in symptoms:
            relations.append({
                "subject_id": disease_id,
                "predicate": "disease_has_symptom",
                "object_id": f"sym_{sym}",
                "object_name": sym,
            })
        for chk in checks:
            relations.append({
                "subject_id": disease_id,
                "predicate": "disease_has_check",
                "object_id": f"chk_{chk}",
                "object_name": chk,
            })
        for related in related_diseases:
            relations.append({
                "subject_id": disease_id,
                "predicate": "disease_related_to_disease",
                "object_id": f"dis_{related}",
                "object_name": related,
            })

        additional = self._build_check_treatment_entities(
            checks, treatments, standard_name
        )

        return ParseResult(
            entity_type="disease",
            entity_data=entity_data,
            relations=relations,
            additional_entities=additional,
            confidence=0.95,
            warnings=warnings,
            errors=errors,
        )

    # ── additional entities ───────────────────────────────────────────────

    @staticmethod
    def _build_check_treatment_entities(
        checks: list[str], treatments: list[str], disease_name: str,
    ) -> list[dict]:
        additional_ents: list[dict] = []
        for ck in checks:
            if ck:
                additional_ents.append({
                    "entity_type": "check", "standard_name": ck,
                    "applicable_diseases": [disease_name],
                })
        for tr in treatments:
            if tr:
                additional_ents.append({
                    "entity_type": "treatment", "standard_name": tr,
                    "applicable_diseases": [disease_name],
                })
        return additional_ents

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
        """Extract the info/attribute table found on disease detail pages.

        Tries multiple common table selectors and returns a key-value dict.
        """
        table_selectors = [
            ".disease-info table", ".info-table", ".disease-table",
            ".detail-table", ".info-box table", ".attr-table",
            ".disease-attr table", "table.detail", ".info-con table",
            ".introduction table", ".disease-base table",
            "table:has(td:-soup-contains('别名'))", "table:has(td:-soup-contains('就诊科室'))",
        ]
        for sel in table_selectors:
            result = extract_table(soup, sel)
            if result:
                return result

        # Fallback: find any table with key-value structure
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
        """Extract a list of items from a section identified by keyword heading.

        Walks siblings after the heading (at the heading's own level) until
        the next heading, then collects <li> and ;-split text content.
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
                    f".tab-title:-soup-contains('{kw}'), "
                    f".tab:-soup-contains('{kw}')"
                )
            if not heading:
                continue

            # Collect content blocks following this heading until next heading
            content_elements: list = []
            for sibling in heading.next_siblings:
                if hasattr(sibling, "name") and sibling.name in ("h2", "h3", "h4"):
                    break
                if hasattr(sibling, "find_all"):
                    content_elements.append(sibling)

            for el in content_elements:
                # Extract <li> items
                for li in el.find_all("li"):
                    text = li.get_text(strip=True)
                    if text and text not in results:
                        results.append(text)

                # Extract paragraph text (short ones only to avoid noise)
                for p_tag in el.find_all("p"):
                    text = p_tag.get_text(strip=True)
                    if text and len(text) > 1 and len(text) < 200 and text not in results:
                        results.append(text)

                # Semicolon-split in plain text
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
