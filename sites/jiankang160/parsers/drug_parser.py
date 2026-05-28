"""Drug detail parser for jiankang160 (disease.91160.com).

Parses drug detail pages into DrugEntity.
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


class Jiankang160DrugParser(BaseParser):
    """Parse drug detail pages from disease.91160.com.

    Typical page structure:
      - h1: drug name (brand name)
      - Generic name / 通用名
      - Indications / 适应症
      - Dosage / 用法用量
      - Contraindications / 禁忌
      - Adverse reactions / 不良反应
      - Precautions / 注意事项
      - Interactions / 药物相互作用
      - Related diseases / 相关疾病
    """

    def can_parse(self, page: FetchedPage) -> bool:
        if page.detected_page_type == "DRUG_DETAIL":
            return True
        url = page.url.lower()
        return any(kw in url for kw in ("/drug", "/medicine", "/yaopin"))

    def parse(self, page: FetchedPage) -> ParseResult:
        warnings: list[str] = []
        errors: list[str] = []

        if not page.html:
            return ParseResult(
                entity_type="drug",
                entity_data={},
                errors=["Empty HTML content"],
            )

        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception as exc:
            return ParseResult(
                entity_type="drug",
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

        # ── Drug name ────────────────────────────────────────────────────────
        standard_name = ""
        name_selectors = [
            "h1", ".drug-name", ".title", ".drug-title",
            ".detail-title", ".article-title", ".medicine-name",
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
            errors.append("Could not extract drug name")
            standard_name = "unknown_drug"
            warnings.append("Drug name not found; using fallback")

        # ── Info table ───────────────────────────────────────────────────────
        info_table = self._extract_info_table(soup)

        # ── Generic name / 通用名 ────────────────────────────────────────────
        generic_name: str | None = None
        generic_selectors = [".generic-name", ".common-name", ".drug-generic"]
        for sel in generic_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                generic_name = el.get_text(strip=True)
                break

        if not generic_name:
            generic_name = self._field(info_table, "通用名", "通用名称", "generic name", "generic")
        if not generic_name:
            generic_name = self._field(info_table, "英文名称", "英文名", "english name")
        if not generic_name:
            generic_name = self._field(info_table, "化学名", "化学成分", "chemical")

        # ── Brand names / 商品名 ─────────────────────────────────────────────
        brand_names: list[str] = []
        brand_raw = self._field(info_table, "商品名", "别名", "商品名称")
        if brand_raw:
            for sep in ("、", ","):
                items = [b.strip() for b in brand_raw.split(sep) if b.strip()]
                if len(items) > 1:
                    brand_names = [b for b in items if b != standard_name]
                    break
            if not brand_names:
                brand_names = [brand_raw.strip()]
                if brand_names[0] == standard_name:
                    brand_names = []

        # ── Indications / 适应症 ─────────────────────────────────────────────
        indications = self._extract_list_from_section(
            soup, ["适应症", "主治", "功能主治", "indication"],
            self._field(info_table, "适应症", "主治", "indication", "indications")
        )

        # ── Dosage / 用法用量 ────────────────────────────────────────────────
        dosage: str | None = None
        dosage_selectors = [".dosage", ".dosage-info", ".usage-dosage"]
        for sel in dosage_selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                dosage = clean_html(str(el))
                break

        if not dosage:
            dosage = self._field(info_table, "用法用量", "dosage", "usage")

        if not dosage:
            dosage = self._extract_text_from_section(soup, ["用法用量", "用量", "dosage"])

        # ── Contraindications / 禁忌 ─────────────────────────────────────────
        contraindications = self._extract_list_from_section(
            soup, ["禁忌", "禁忌症", "绝对禁忌", "contraindication"],
            self._field(info_table, "禁忌", "禁忌症", "contraindication", "contraindications")
        )

        # ── Adverse reactions / 不良反应 ─────────────────────────────────────
        adverse_reactions = self._extract_list_from_section(
            soup, ["不良反应", "副作用", "不良反应", "adverse"],
            self._field(info_table, "不良反应", "副作用", "adverse", "adverse reactions", "side effects")
        )

        # ── Precautions / 注意事项 ───────────────────────────────────────────
        precautions = self._extract_list_from_section(
            soup, ["注意事项", "注意", "使用注意", "precaution"],
            self._field(info_table, "注意事项", "precaution", "precautions")
        )

        # ── Interactions / 药物相互作用 ──────────────────────────────────────
        interactions = self._extract_list_from_section(
            soup, ["药物相互作用", "相互作用", "配伍禁忌", "interaction"],
            self._field(info_table, "药物相互作用", "相互作用", "interaction", "interactions")
        )

        # ── Related diseases / 相关疾病 ──────────────────────────────────────
        related_diseases = self._extract_list_from_section(
            soup, ["相关疾病", "适用疾病", "related"],
            self._field(info_table, "相关疾病", "适用疾病", "related", "related diseases")
        )

        # ── Source URLs ──────────────────────────────────────────────────────
        source_urls = [source_url]

        # ── Provenance ───────────────────────────────────────────────────────
        field_provenance: dict[str, list[ProvenanceInfo]] = {}
        for field in ["standard_name", "generic_name", "brand_names", "indications",
                       "dosage", "contraindications", "adverse_reactions",
                       "precautions", "interactions", "related_diseases"]:
            field_provenance[field] = [_provenance(field)]

        # ── Build entity data ────────────────────────────────────────────────
        drug_id = make_entity_id("drg")

        entity_data = {
            "entity_type": "drug",
            "drug_id": drug_id,
            "standard_name": standard_name,
            "generic_name": generic_name,
            "brand_names": brand_names,
            "indications": indications,
            "dosage": dosage,
            "contraindications": contraindications,
            "adverse_reactions": adverse_reactions,
            "precautions": precautions,
            "interactions": interactions,
            "related_diseases": related_diseases,
            "source_sites": [source_site],
            "source_urls": source_urls,
            "field_provenance": {k: [p.model_dump() for p in v] for k, v in field_provenance.items()},
            "updated_at": utc_now_iso(),
        }

        # ── Relations ────────────────────────────────────────────────────────
        relations: list[dict] = []
        for disease in related_diseases:
            relations.append({
                "subject_id": drug_id,
                "predicate": "drug_treats_disease",
                "object_id": f"dis_{disease}",
                "object_name": disease,
            })

        return ParseResult(
            entity_type="drug",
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
        """Extract the attribute table from drug pages."""
        table_selectors = [
            ".drug-info table", ".info-table", ".detail-table",
            ".attr-table", ".drug-attr table", "table.detail",
            ".info-box table", ".info-con table", ".drug-base table",
            "table:has(td:-soup-contains('通用名'))", "table:has(td:-soup-contains('适应症'))",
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
