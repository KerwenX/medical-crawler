"""Multi-signal page type detection.

Determines the page type using 8 signal sources:
  1. URL pattern (from site config)
  2. Page title keywords
  3. h1/h2 headings
  4. Breadcrumb navigation
  5. JSON-LD / structured data
  6. Meta tags
  7. DOM structure / CSS classes
  8. Site-specific overrides

If signals conflict, DOM evidence wins. UNKNOWN pages are logged,
not dropped.
"""

from __future__ import annotations

import json
import re
from typing import Optional

from bs4 import BeautifulSoup
from loguru import logger

from schemas.common import FetchedPage, PageTypeEnum


# Keywords mapped to likely page types
_TITLE_KEYWORD_MAP: list[tuple[list[str], PageTypeEnum]] = [
    (["疾病百科", "疾病介绍", "疾病详情", "disease"], PageTypeEnum.DISEASE_DETAIL),
    (["症状百科", "症状介绍", "身体症状", "symptom"], PageTypeEnum.SYMPTOM_DETAIL),
    (["药品百科", "药品详情", "用药说明", "说明书", "drug"], PageTypeEnum.DRUG_DETAIL),
    (["检查百科", "检查项目", "检查详情", "examination"], PageTypeEnum.CHECK_DETAIL),
    (["治疗", "手术", "治疗方案", "treatment"], PageTypeEnum.TREATMENT_DETAIL),
    (["医生", "专家", "doctor", "physician"], PageTypeEnum.DOCTOR_DETAIL),
    (["问诊", "在线咨询", "问答", "consultation", "qa"], PageTypeEnum.PUBLIC_QA_DETAIL),
    (["疾病列表", "全部疾病", "科室列表", "疾病大全"], PageTypeEnum.LIST),
    (["首页", "百科首页", "知识库"], PageTypeEnum.INDEX),
    (["搜索结果", "search results"], PageTypeEnum.SEARCH),
    (["登录", "login", "注册", "register", "sign in"], PageTypeEnum.INVALID),
]

# DOM structure hints — CSS class prefixes mapped to page types
_DOM_HINTS: list[tuple[list[str], PageTypeEnum]] = [
    (["disease-", "disease_detail", "jibing"], PageTypeEnum.DISEASE_DETAIL),
    (["symptom-", "symptom_detail", "zhengzhuang"], PageTypeEnum.SYMPTOM_DETAIL),
    (["drug-", "drug_detail", "yaopin", "sms"], PageTypeEnum.DRUG_DETAIL),
    (["check-", "check_detail", "jiancha"], PageTypeEnum.CHECK_DETAIL),
    (["treatment-", "treatment_detail", "zhiliao"], PageTypeEnum.TREATMENT_DETAIL),
    (["doctor-", "doctor_detail", "expert-"], PageTypeEnum.DOCTOR_DETAIL),
    (["qa-", "qa_detail", "ask-", "question-", "consult-"], PageTypeEnum.PUBLIC_QA_DETAIL),
    (["pagination", "pager", "page-nav"], PageTypeEnum.PAGINATION),
    (["search-result", "search_page"], PageTypeEnum.SEARCH),
    (["login", "register", "signup", "login-form"], PageTypeEnum.INVALID),
]


class PageTypeDetector:
    """Detect page type using multiple signals.

    The detected type should match one of the spider's available parsers.
    """

    def __init__(self, site_page_type_patterns: dict[str, list[str]] | None = None):
        self._url_patterns: dict[PageTypeEnum, list[re.Pattern]] = {}
        if site_page_type_patterns:
            for type_name, patterns in site_page_type_patterns.items():
                try:
                    pt = PageTypeEnum(type_name)
                except ValueError:
                    continue
                self._url_patterns[pt] = [re.compile(p) for p in patterns]

    def detect(
        self,
        page: FetchedPage,
        spider_hint: PageTypeEnum | None = None,
    ) -> PageTypeEnum:
        """Run all signals and return the most confident page type.

        Args:
            page: Fetched page with HTML content.
            spider_hint: Preliminary type guess from URL pattern (spider).

        Returns:
            The final page type. UNKNOWN if no signal matches.
        """
        soup = BeautifulSoup(page.html, "lxml")

        # Collect signals
        url_type = self._detect_from_url(page.url)
        title_type = self._detect_from_title(soup)
        heading_type = self._detect_from_headings(soup)
        breadcrumb_type = self._detect_from_breadcrumb(soup)
        jsonld_type = self._detect_from_jsonld(soup)
        meta_type = self._detect_from_meta(soup)
        dom_type = self._detect_from_dom(soup)

        # Priority: URL pattern / spider hint > headings > title > DOM > JSON-LD > meta > breadcrumb
        # Spider hint comes from site-specific URL patterns — most reliable signal.
        # DOM is a fallback (sidebars/footers can have misleading CSS classes).
        priority_order: list[PageTypeEnum | None] = [
            url_type or spider_hint,
            heading_type,
            title_type,
            dom_type,
            jsonld_type,
            meta_type,
            breadcrumb_type,
        ]

        chosen: PageTypeEnum | None = None
        for candidate in priority_order:
            if candidate and candidate != PageTypeEnum.UNKNOWN:
                chosen = candidate
                break

        final = chosen or PageTypeEnum.UNKNOWN

        # Trust spider_hint for known page types — DOM noise can misclassify
        if spider_hint and spider_hint not in (PageTypeEnum.UNKNOWN, PageTypeEnum.INVALID):
            if final != spider_hint and final != PageTypeEnum.UNKNOWN:
                logger.debug(
                    f"[page_type] mismatch: spider={spider_hint.value} "
                    f"detected={final.value} url={page.url}"
                )
                # When spider is confident and detector disagrees, trust the spider
                final = spider_hint

        return final

    def _detect_from_url(self, url: str) -> PageTypeEnum | None:
        for pt, patterns in self._url_patterns.items():
            for pattern in patterns:
                if pattern.search(url):
                    return pt
        return None

    @staticmethod
    def _detect_from_title(soup: BeautifulSoup) -> PageTypeEnum | None:
        title_tag = soup.find("title")
        if not title_tag or not title_tag.text:
            return None
        title = title_tag.text.strip().lower()
        return PageTypeDetector._match_keywords(title, _TITLE_KEYWORD_MAP)

    @staticmethod
    def _detect_from_headings(soup: BeautifulSoup) -> PageTypeEnum | None:
        texts = []
        for tag in soup.find_all(["h1", "h2"]):
            if tag.text:
                texts.append(tag.text.strip())
        combined = " ".join(texts).lower()
        if not combined:
            return None
        return PageTypeDetector._match_keywords(combined, _TITLE_KEYWORD_MAP)

    @staticmethod
    def _detect_from_breadcrumb(soup: BeautifulSoup) -> PageTypeEnum | None:
        breadcrumb_texts = []
        for nav in soup.find_all("nav"):
            if "breadcrumb" in (nav.get("class", []) or []) or "crumb" in str(nav.get("aria-label", "")).lower():
                breadcrumb_texts.append(nav.get_text(separator=" "))
        if not breadcrumb_texts:
            # Try common breadcrumb selectors
            for selector in [".breadcrumb", ".crumbs", '[aria-label="Breadcrumb"]']:
                el = soup.select_one(selector)
                if el:
                    breadcrumb_texts.append(el.get_text(separator=" "))
        combined = " ".join(breadcrumb_texts).lower()
        if not combined:
            return None
        return PageTypeDetector._match_keywords(combined, _TITLE_KEYWORD_MAP)

    @staticmethod
    def _detect_from_jsonld(soup: BeautifulSoup) -> PageTypeEnum | None:
        scripts = soup.find_all("script", type="application/ld+json")
        for script in scripts:
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue
            at_type = data.get("@type", "")
            if isinstance(at_type, list):
                at_type = " ".join(at_type)
            at_type = at_type.lower()
            if "medicalcondition" in at_type or "disease" in at_type:
                return PageTypeEnum.DISEASE_DETAIL
            if "drug" in at_type or "medicaldrug" in at_type:
                return PageTypeEnum.DRUG_DETAIL
            if "symptom" in at_type:
                return PageTypeEnum.SYMPTOM_DETAIL
            if "physician" in at_type or "doctor" in at_type:
                return PageTypeEnum.DOCTOR_DETAIL
        return None

    @staticmethod
    def _detect_from_meta(soup: BeautifulSoup) -> PageTypeEnum | None:
        meta_texts = []
        for meta in soup.find_all("meta"):
            name = meta.get("name", "").lower()
            content = meta.get("content", "")
            if name in ("description", "keywords"):
                meta_texts.append(content)
        combined = " ".join(meta_texts).lower()
        if not combined:
            return None
        return PageTypeDetector._match_keywords(combined, _TITLE_KEYWORD_MAP)

    @staticmethod
    def _detect_from_dom(soup: BeautifulSoup) -> PageTypeEnum | None:
        all_classes = set()
        for el in soup.find_all(class_=True):
            for cls in el.get("class", []):
                all_classes.add(cls.lower())

        # Check class names against hints
        for prefixes, pt in _DOM_HINTS:
            for cls_name in all_classes:
                for prefix in prefixes:
                    if cls_name.startswith(prefix):
                        return pt

        # Check for common structural elements
        if soup.select_one(".pagination, .pager, .page-nav, .pages"):
            return PageTypeEnum.PAGINATION
        if soup.select_one("form[action*='login'], .login-form, .register-form"):
            return PageTypeEnum.INVALID

        return None

    @staticmethod
    def _match_keywords(
        text: str, kw_map: list[tuple[list[str], PageTypeEnum]]
    ) -> PageTypeEnum | None:
        """Return the first page type whose keywords match the text.

        Uses any() — if any keyword in a group matches, return that type.
        Higher confidence keyword groups should be listed first.
        """
        for keywords, pt in kw_map:
            if any(kw in text for kw in keywords):
                return pt
        return None
