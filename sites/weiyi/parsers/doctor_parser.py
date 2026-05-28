"""微医 doctor profile parser."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from core.parser.base_parser import BaseParser
from core.extractor.field_helpers import (
    extract_jsonld,
    extract_table,
    safe_extract,
    safe_extract_text,
    safe_extract_list,
)
from core.extractor.text_cleaner import clean_html
from schemas.common import FetchedPage, ParseResult, ProvenanceInfo
from schemas.doctor import DoctorEntity


class WeiyiDoctorParser(BaseParser):
    """Parse doctor profile pages from wedic.guahao.com."""

    def can_parse(self, page: FetchedPage) -> bool:
        """Check if the page contains doctor profile content."""
        if not page.html:
            return False
        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception:
            return False

        # URL-based check
        path = page.url.split("?")[0]
        if re.search(r"/doctor/|/doctor-", path):
            return True

        # Content-based heuristics
        indicators = [
            "医生",
            "职称",
            "擅长",
            "医院",
            "科室",
            "简介",
            "出诊",
            "预约",
        ]
        text = soup.get_text()[:5000]
        matches = sum(1 for kw in indicators if kw in text)
        return matches >= 3

    def parse(self, page: FetchedPage) -> ParseResult:
        """Extract DoctorEntity from the page."""
        soup = BeautifulSoup(page.html, "lxml")
        provenance = ProvenanceInfo(
            source_site="wedic.guahao.com",
            source_url=page.url,
        )
        warnings: list[str] = []

        # ── Doctor name ──────────────────────────────────────────────────

        name = self._extract_doctor_name(soup, page)
        if not name:
            return ParseResult(
                entity_type="doctor",
                entity_data={},
                warnings=warnings,
                errors=["Could not extract doctor name"],
                confidence=0.0,
            )

        # ── Doctor info ──────────────────────────────────────────────────

        hospital = self._extract_hospital(soup)
        department = self._extract_department(soup)
        title = self._extract_title(soup)
        specialties = self._extract_specialties(soup)
        profile = self._extract_profile(soup)

        # ── Build entity ─────────────────────────────────────────────────

        doctor = DoctorEntity(
            name=name,
            hospital=hospital,
            department=department,
            title=title,
            specialties=specialties,
            public_profile=profile,
            source_site="wedic.guahao.com",
            source_url=page.url,
        )

        return ParseResult(
            entity_type="doctor",
            entity_data=doctor.model_dump(),
            warnings=warnings,
            confidence=0.9,
        )

    # ── Private extraction helpers ───────────────────────────────────────

    @staticmethod
    def _extract_doctor_name(soup: BeautifulSoup, page: FetchedPage) -> str | None:
        """Extract doctor name from page."""
        selectors = [
            ".doctor-name",
            ".doc-name",
            "h1",
            ".name",
            ".title",
            "[class*='doctor-name']",
            "[class*='doctorName']",
            "[class*='docName']",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el and el.get_text(strip=True):
                text = el.get_text(strip=True)
                if 2 <= len(text) <= 50:
                    return text

        # Fallback: JSON-LD
        jsonld = extract_jsonld(soup)
        if jsonld:
            for key in ("name", "headline"):
                val = jsonld.get(key)
                if val and isinstance(val, str) and 2 <= len(val) <= 50:
                    return val

        # Fallback: page title
        if page.title:
            title = page.title.strip()
            for suffix in ["_微医", "- 微医", "| 微医", "医生_-", "医生_"]:
                if suffix in title:
                    title = title[:title.index(suffix)]
            if "医生" in title:
                # Try to extract just the name from "XXX医生" format
                name_match = re.match(r"(.+?)医生", title)
                if name_match:
                    return name_match.group(1).strip()
            if 2 <= len(title) <= 50:
                return title.strip()

        return None

    @staticmethod
    def _extract_hospital(soup: BeautifulSoup) -> str | None:
        """Extract hospital name."""
        selectors = [
            ".hospital-name",
            ".hospital",
            "[class*='hospital']",
            ".org-name",
            ".work-unit",
            ".info-item .value",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                text = el.get_text(strip=True)
                if text and len(text) >= 2:
                    return text

        # Fallback: label-based search
        for label_el in soup.select(".info-item label, .info-label, .label, th, dt"):
            label_text = label_el.get_text(strip=True)
            if any(kw in label_text for kw in ["医院", "工作单位", "执业机构"]):
                value_el = label_el.find_next("span") or label_el.find_next("td") or label_el.find_next("dd")
                if value_el:
                    val = value_el.get_text(strip=True)
                    if val and len(val) >= 2:
                        return val

        return None

    @staticmethod
    def _extract_department(soup: BeautifulSoup) -> str | None:
        """Extract department name."""
        selectors = [
            ".department",
            ".dept-name",
            "[class*='department']",
            "[class*='deptName']",
            ".section",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                text = el.get_text(strip=True)
                if text and len(text) >= 2:
                    return text

        # Fallback: label-based search
        for label_el in soup.select(".info-item label, .info-label, .label, th, dt"):
            label_text = label_el.get_text(strip=True)
            if any(kw in label_text for kw in ["科室", "所在科室", "就诊科室"]):
                value_el = label_el.find_next("span") or label_el.find_next("td") or label_el.find_next("dd")
                if value_el:
                    val = value_el.get_text(strip=True)
                    if val and len(val) >= 2:
                        return val

        return None

    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str | None:
        """Extract professional title (职称)."""
        selectors = [
            ".title",
            ".doctor-title",
            ".professional-title",
            "[class*='title']",
            "[class*='professional']",
            ".position",
            ".zhicheng",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                text = el.get_text(strip=True)
                if text and any(kw in text for kw in ["主任", "副主任", "主治", "医师", "教授"]):
                    return text

        # Fallback: label-based search
        for label_el in soup.select(".info-item label, .info-label, .label, th, dt"):
            label_text = label_el.get_text(strip=True)
            if any(kw in label_text for kw in ["职称", "职务", "头衔"]):
                value_el = label_el.find_next("span") or label_el.find_next("td") or label_el.find_next("dd")
                if value_el:
                    val = value_el.get_text(strip=True)
                    if val:
                        return val

        return None

    @staticmethod
    def _extract_specialties(soup: BeautifulSoup) -> list[str]:
        """Extract doctor specialties (擅长方向)."""
        selectors = [
            ".specialties",
            ".specialty",
            "[class*='specialty']",
            ".expertise",
            ".good-at",
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                text = clean_html(str(el))
                if text:
                    return _split_text(text)

        # Fallback: label-based search
        for label_el in soup.select(".info-item label, .info-label, .label, th, dt"):
            label_text = label_el.get_text(strip=True)
            if any(kw in label_text for kw in ["擅长", "擅长方向", "专业擅长", "擅长领域"]):
                value_el = label_el.find_next("span") or label_el.find_next("td") or label_el.find_next("dd")
                if value_el:
                    val = clean_html(str(value_el))
                    if val:
                        return _split_text(val)

        return []

    @staticmethod
    def _extract_profile(soup: BeautifulSoup) -> str | None:
        """Extract doctor public profile / introduction."""
        selectors = [
            ".profile",
            ".doctor-intro",
            ".introduction",
            ".intro",
            ".desc",
            ".description",
            "[class*='profile']",
            "[class*='intro']",
            "[class*='introduction']",
            ".about",
            ".bio",
        ]
        for sel in selectors:
            section = soup.select_one(sel)
            if section:
                text = clean_html(str(section))
                # Accept content with reasonable length
                if text and len(text) >= 10:
                    return text

        # Fallback: look for heading + following content
        for heading in soup.select("h2, h3, h4, strong"):
            heading_text = heading.get_text(strip=True)
            if any(kw in heading_text for kw in ["简介", "个人简介", "医生介绍", "详细介绍"]):
                content_parts = []
                sibling = heading.find_next_sibling()
                while sibling and sibling.name not in ("h2", "h3", "h4"):
                    if sibling.name in ("div", "section", "p", "ul", "ol", "article"):
                        content_parts.append(str(sibling))
                    sibling = sibling.find_next_sibling()
                if content_parts:
                    text = clean_html("".join(content_parts))
                    if text and len(text) >= 10:
                        return text

        return None


def _split_text(text: str) -> list[str]:
    """Split specialty text into individual items."""
    items = re.split(r"[，,、；;\n]+", text)
    return [item.strip() for item in items if item.strip()]
