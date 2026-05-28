"""微医 (wedic.guahao.com) spider — URL discovery and page type classification."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from core.scheduler.scheduler import BaseSpider
from core.parser.base_parser import BaseParser
from schemas.common import FetchedPage, PageTypeEnum, UrlItem

from sites.weiyi.parsers.disease_parser import WeiyiDiseaseParser
from sites.weiyi.parsers.drug_parser import WeiyiDrugParser
from sites.weiyi.parsers.doctor_parser import WeiyiDoctorParser


# ── URL pattern constants ───────────────────────────────────────────────────

DISEASE_DETAIL_RE = re.compile(r"/word/\d+$")
DRUG_DETAIL_RE = re.compile(r"/word/drug/\d+$|/drug/\d+$|/word/drug-\d+|/word/\d+-drug")
DOCTOR_DETAIL_RE = re.compile(r"/word/doctor/\d+$|/doctor/\d+$|/word/doctor-\d+")
INDEX_RE = re.compile(r"^/?$")
NAV_RE = re.compile(r"/nav/")
LIST_RE = re.compile(r"/word/index|/word/list|/word/category|/word/\w+/index")
PAGINATION_RE = re.compile(r"[?&]page=\d+|/\d+/page/\d+")

# Deny patterns applied on top of site config
_EXTRA_DENY_PATTERNS = [
    re.compile(r"/login"),
    re.compile(r"/register"),
    re.compile(r"/user/"),
    re.compile(r"/account"),
    re.compile(r"/share"),
    re.compile(r"/comment"),
    re.compile(r"/pay"),
    re.compile(r"/order"),
]

# Allowed path prefixes (from site config)
_ALLOW_PREFIXES = ["/word/", "/nav/"]


class WeiyiSpider(BaseSpider):
    """Spider for 微医 medical encyclopedia (wedic.guahao.com)."""

    site_name = "weiyi"

    def __init__(self):
        self._disease_parser = WeiyiDiseaseParser()
        self._drug_parser = WeiyiDrugParser()
        self._doctor_parser = WeiyiDoctorParser()

    # ── abstract method impls ────────────────────────────────────────────

    def discover_seeds(self) -> list[str]:
        """Return initial seed URLs: the homepage."""
        base = self.site_config.base_url if self.site_config else "https://wedic.guahao.com"
        return [base.rstrip("/") + "/"]

    def discover_links(self, page: FetchedPage) -> list[UrlItem]:
        """Extract child URLs from a fetched page with priorities and types.

        Strategy:
        1. Parse all <a href> tags from the HTML.
        2. Resolve relative URLs against the page URL.
        3. Keep only URLs matching allowed path prefixes (/word/, /nav/).
        4. Classify by URL pattern and assign priority.
        """
        if not page.html:
            return []

        results: list[UrlItem] = []
        base = self.site_config.base_url if self.site_config else "https://wedic.guahao.com"

        try:
            soup = BeautifulSoup(page.html, "lxml")
        except Exception:
            return []

        seen = set()
        for a_tag in soup.find_all("a", href=True):
            href = a_tag.get("href", "").strip()
            if not href:
                continue

            # Resolve relative URLs
            try:
                absolute = urljoin(page.final_url or page.url, href)
            except Exception:
                continue

            # Only keep URLs on the same domain
            domain = self.site_config.allowed_domains if self.site_config else []
            parsed = urlparse(absolute)
            if domain and parsed.netloc not in domain:
                continue

            path = parsed.path
            if not path:
                path = "/"

            # Normalize: strip trailing slash for matching (but keep "/" as-is)
            normalized = path.rstrip("/") if path != "/" else path

            # Skip already-seen URLs
            if absolute in seen:
                continue
            seen.add(absolute)

            # Filter: must start with an allowed prefix or be the homepage
            if normalized != "/" and not any(normalized.startswith(p) for p in _ALLOW_PREFIXES):
                continue

            # Deny check
            if any(p.search(normalized) for p in _EXTRA_DENY_PATTERNS):
                continue

            # Classify page type
            pt = self._classify_url(normalized)
            priority = self._priority_for(pt)

            results.append(UrlItem(
                url=absolute,
                canonical_url=absolute.split("?")[0],
                page_type=pt,
                priority=priority,
                depth=0,
                parent_url=page.url,
            ))

        return results

    def preliminary_page_type(self, url: str) -> PageTypeEnum:
        """Fast page type guess from URL pattern alone."""
        try:
            path = urlparse(url).path.rstrip("/")
        except Exception:
            return PageTypeEnum.UNKNOWN
        if not path:
            path = "/"
        return self._classify_url(path)

    def get_parsers(self) -> dict[PageTypeEnum, BaseParser]:
        """Return mapping of page_type -> parser instances."""
        return {
            PageTypeEnum.DISEASE_DETAIL: self._disease_parser,
            PageTypeEnum.DRUG_DETAIL: self._drug_parser,
            PageTypeEnum.DOCTOR_DETAIL: self._doctor_parser,
        }

    # ── helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _classify_url(path: str) -> PageTypeEnum:
        """Classify a URL path into a PageTypeEnum."""
        if INDEX_RE.match(path):
            return PageTypeEnum.INDEX
        if DISEASE_DETAIL_RE.search(path):
            return PageTypeEnum.DISEASE_DETAIL
        if DRUG_DETAIL_RE.search(path):
            return PageTypeEnum.DRUG_DETAIL
        if DOCTOR_DETAIL_RE.search(path):
            return PageTypeEnum.DOCTOR_DETAIL
        if NAV_RE.search(path):
            return PageTypeEnum.LIST
        if LIST_RE.search(path):
            return PageTypeEnum.LIST
        if PAGINATION_RE.search(path):
            return PageTypeEnum.PAGINATION
        if path.startswith("/word/"):
            return PageTypeEnum.UNKNOWN
        return PageTypeEnum.UNKNOWN

    @staticmethod
    def _priority_for(pt: PageTypeEnum) -> int:
        """Assign a numeric priority (lower = higher priority)."""
        _prio = {
            PageTypeEnum.DISEASE_DETAIL: 0,
            PageTypeEnum.DRUG_DETAIL: 0,
            PageTypeEnum.DOCTOR_DETAIL: 1,
            PageTypeEnum.INDEX: 1,
            PageTypeEnum.LIST: 2,
            PageTypeEnum.PAGINATION: 2,
        }
        return _prio.get(pt, 9)
