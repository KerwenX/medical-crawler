"""健康160 (disease.91160.com) site spider.

Implements BaseSpider for the jiankang160 medical encyclopedia site.
Covers entity types: disease, symptom, drug, check.
"""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from core.scheduler.scheduler import BaseSpider
from schemas.common import FetchedPage, PageTypeEnum, UrlItem
from schemas.common import PAGE_TYPE_PRIORITY, DEFAULT_DENY_PATTERNS
from core.parser.base_parser import BaseParser
from sites.jiankang160.parsers.disease_parser import Jiankang160DiseaseParser
from sites.jiankang160.parsers.symptom_parser import Jiankang160SymptomParser
from sites.jiankang160.parsers.drug_parser import Jiankang160DrugParser
from sites.jiankang160.parsers.check_parser import Jiankang160CheckParser


class Jiankang160Spider(BaseSpider):
    """Spider for https://disease.91160.com — health160 medical encyclopedia."""

    site_name: str = "jiankang160"

    # ── URL pattern matchers ────────────────────────────────────────────────

    _PATTERN_DISEASE = re.compile(r"/list\.html\?id=")
    _PATTERN_INDEX = re.compile(r"/index\.html")
    _PATTERN_LIST = re.compile(r"/list\.html")
    _PATTERN_SYMPTOM = re.compile(r"/symptom|/detail/")
    _PATTERN_DRUG = re.compile(r"/drug|/medicine|/yaopin")
    _PATTERN_CHECK = re.compile(r"/check|/examination|/jiancha")
    _PATTERN_LIST_ID = re.compile(r"/list\.html\?id=(\d+)")

    # ── allow / deny ────────────────────────────────────────────────────────

    @property
    def _allow_patterns(self) -> list[re.Pattern]:
        patterns = getattr(self.site_config, "allow_patterns", None) or []
        return [re.compile(p) for p in patterns]

    @property
    def _deny_patterns(self) -> list[re.Pattern]:
        patterns = getattr(self.site_config, "deny_patterns", None) or DEFAULT_DENY_PATTERNS
        return [re.compile(p) for p in patterns]

    @property
    def _allowed_domains(self) -> list[str]:
        return getattr(self.site_config, "allowed_domains", None) or ["91160.com", "disease.91160.com"]

    def _is_allowed_url(self, url: str) -> bool:
        """Check if a URL should be crawled based on domain, allow, and deny patterns."""
        parsed = urlparse(url)
        domain = parsed.netloc.lower() or parsed.hostname or ""

        # Domain check
        if not any(domain == d or domain.endswith("." + d) for d in self._allowed_domains):
            return False

        path_query = parsed.path
        if parsed.query:
            path_query += "?" + parsed.query

        # Deny check first
        for pat in self._deny_patterns:
            if pat.search(path_query):
                return False

        # Allow check
        if self._allow_patterns:
            for pat in self._allow_patterns:
                if pat.search(path_query):
                    return True
            return False

        return True

    # ── Abstract method implementations ─────────────────────────────────────

    def discover_seeds(self) -> list[str]:
        """Return initial seed URLs from site config."""
        seeds = getattr(self.site_config, "seed_urls", None)
        if seeds:
            return list(seeds)
        base = getattr(self.site_config, "base_url", "https://disease.91160.com")
        return [f"{base.rstrip('/')}/index.html"]

    def preliminary_page_type(self, url: str) -> PageTypeEnum:
        """Fast page type guess from URL pattern alone."""
        path = urlparse(url).path
        query = urlparse(url).query
        full = path + ("?" + query if query else "")

        if self._PATTERN_INDEX.search(full):
            return PageTypeEnum.INDEX
        if self._PATTERN_DRUG.search(full):
            return PageTypeEnum.DRUG_DETAIL
        if self._PATTERN_SYMPTOM.search(full):
            return PageTypeEnum.SYMPTOM_DETAIL
        if self._PATTERN_CHECK.search(full):
            return PageTypeEnum.CHECK_DETAIL
        if self._PATTERN_LIST_ID.search(full):
            # /list.html?id=0 or /list.html?id=123
            m = self._PATTERN_LIST_ID.search(full)
            if m and m.group(1) == "0":
                return PageTypeEnum.LIST
            return PageTypeEnum.DISEASE_DETAIL
        if self._PATTERN_LIST.search(full):
            return PageTypeEnum.LIST
        return PageTypeEnum.UNKNOWN

    def discover_links(self, page: FetchedPage) -> list[UrlItem]:
        """Extract child URLs from a fetched page with priorities and types."""
        if not page.html:
            return []

        base_url = getattr(self.site_config, "base_url", "https://disease.91160.com")
        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception:
            return []

        links: list[str] = []
        seen = set()

        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].strip()
            if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                continue

            absolute = urljoin(base_url, href)
            absolute = absolute.split("#")[0].rstrip("/")

            if absolute in seen:
                continue
            seen.add(absolute)

            if self._is_allowed_url(absolute):
                links.append(absolute)

        items: list[UrlItem] = []
        for link in links:
            pt = self.preliminary_page_type(link)
            priority = PAGE_TYPE_PRIORITY.get(pt, 9)
            items.append(UrlItem(
                url=link,
                page_type=pt,
                priority=priority,
                depth=page.detected_page_type.value if hasattr(page, "detected_page_type") else 0,
            ))
        return items

    def get_parsers(self) -> dict[PageTypeEnum, BaseParser]:
        """Return mapping of page_type -> parser instances."""
        return {
            PageTypeEnum.DISEASE_DETAIL: Jiankang160DiseaseParser(),
            PageTypeEnum.SYMPTOM_DETAIL: Jiankang160SymptomParser(),
            PageTypeEnum.DRUG_DETAIL: Jiankang160DrugParser(),
            PageTypeEnum.CHECK_DETAIL: Jiankang160CheckParser(),
        }
