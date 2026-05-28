"""好大夫 (haodf.com) site spider.

Crawl strategy:
  - Seed from disease/drug index pages and QA listing pages.
  - Follow letter-based listing pages to discover detail pages.
  - Follow pagination on listing pages.
  - On detail pages, discover related entity links.
"""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from core.scheduler.scheduler import BaseSpider
from core.parser.base_parser import BaseParser
from schemas.common import (
    FetchedPage,
    PageTypeEnum,
    PAGE_TYPE_PRIORITY,
    UrlItem,
)

from sites.haodf.parsers.disease_parser import HaodfDiseaseParser
from sites.haodf.parsers.drug_parser import HaodfDrugParser
from sites.haodf.parsers.doctor_parser import HaodfDoctorParser
from sites.haodf.parsers.qa_parser import HaodfQaParser
from sites.haodf.parsers.treatment_parser import HaodfTreatmentParser

# ── URL pattern helpers ──────────────────────────────────────────────────────

_DISEASE_DETAIL_RE = re.compile(r"/citiao/jibing-")
_DRUG_DETAIL_RE = re.compile(r"/citiao/yaopin-")
_VACCINE_DETAIL_RE = re.compile(r"/citiao/yimiao-")
_CHECK_DETAIL_RE = re.compile(r"/citiao/jiancha-")
_TREATMENT_DETAIL_RE = re.compile(r"/citiao/zhiliao-")
_DOCTOR_DETAIL_RE = re.compile(r"/doctor/")
_QA_DETAIL_RE = re.compile(r"/bingcheng/")
_DISEASE_LIST_RE = re.compile(r"/citiao/list-jibing")
_DRUG_LIST_RE = re.compile(r"/citiao/list-yaopin")
_INDEX_RE = re.compile(r"/citiao/list\.html?$")

ALLOW_LIST_PATHS = ("/citiao/list-jibing", "/citiao/list-yaopin", "/citiao/list.html",
                    "/citiao/list", "/bingcheng/list")


class HaodfSpider(BaseSpider):
    """Spider for haodf.com medical encyclopedia and QA content."""

    site_name = "haodf"

    def __init__(self):
        self._disease_parser = HaodfDiseaseParser()
        self._drug_parser = HaodfDrugParser()
        self._doctor_parser = HaodfDoctorParser()
        self._qa_parser = HaodfQaParser()
        self._treatment_parser = HaodfTreatmentParser()

    # ── discover_seeds ─────────────────────────────────────────────────────

    def discover_seeds(self) -> list[str]:
        """Return initial seed URLs: disease/drug index + QA listing."""
        if self.site_config is not None and hasattr(self.site_config, "seed_urls"):
            return list(self.site_config.seed_urls)
        return [
            "https://www.haodf.com/citiao/list.html",
            "https://www.haodf.com/bingcheng/list.html",
        ]

    # ── preliminary_page_type ──────────────────────────────────────────────

    def preliminary_page_type(self, url: str) -> PageTypeEnum:
        """Fast URL-based page type guess.

        Order matters: check most specific patterns first.
        """
        parsed = urlparse(url)
        path = parsed.path

        if _DISEASE_DETAIL_RE.search(path):
            return PageTypeEnum.DISEASE_DETAIL
        if _DRUG_DETAIL_RE.search(path):
            return PageTypeEnum.DRUG_DETAIL
        if _VACCINE_DETAIL_RE.search(path):
            return PageTypeEnum.DRUG_DETAIL
        if _CHECK_DETAIL_RE.search(path):
            return PageTypeEnum.CHECK_DETAIL
        if _TREATMENT_DETAIL_RE.search(path):
            return PageTypeEnum.TREATMENT_DETAIL
        if _DOCTOR_DETAIL_RE.search(path):
            return PageTypeEnum.DOCTOR_DETAIL
        if _QA_DETAIL_RE.search(path):
            if "/list" in path:
                return PageTypeEnum.LIST
            return PageTypeEnum.PUBLIC_QA_DETAIL
        if _DISEASE_LIST_RE.search(path) or _DRUG_LIST_RE.search(path):
            return PageTypeEnum.LIST
        if _INDEX_RE.search(path):
            return PageTypeEnum.INDEX
        return PageTypeEnum.LIST

    # ── discover_links ─────────────────────────────────────────────────────

    def discover_links(self, page: FetchedPage) -> list[UrlItem]:
        """Parse a fetched page and return discovered UrlItems.

        Strategy:
          - From INDEX/LIST pages: extract all links matching known detail
            and sub-list patterns. Detect pagination.
          - From detail pages: extract related-entity links.
        """
        soup = BeautifulSoup(page.html, "lxml")
        base_url = self._get_base_url()
        discovered: list[UrlItem] = []

        all_links = soup.find_all("a", href=True)
        for a_tag in all_links:
            href = a_tag["href"].strip() if a_tag["href"] else ""
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue

            absolute = urljoin(base_url, href)
            if not absolute.startswith("https://www.haodf.com"):
                continue

            parsed = urlparse(absolute)
            path = parsed.path

            # Skip patterns explicitly denied
            if self._is_denied(path):
                continue

            # Determine page type
            ptype = self.preliminary_page_type(absolute)

            priority = PAGE_TYPE_PRIORITY.get(ptype, 9)
            depth = page.detected_page_type.value if page.detected_page_type else 0
            # Use simple numeric depth derived from page type
            item_depth = page.detected_page_type is not None and \
                page.detected_page_type != PageTypeEnum.UNKNOWN

            discovered.append(UrlItem(
                url=absolute,
                canonical_url=absolute,
                page_type=ptype,
                priority=priority,
                depth=1 if item_depth else 0,
                parent_url=page.url,
            ))

        return discovered

    # ── get_parsers ────────────────────────────────────────────────────────

    def get_parsers(self) -> dict[PageTypeEnum, BaseParser]:
        """Return the mapping of page type -> parser."""
        return {
            PageTypeEnum.DISEASE_DETAIL: self._disease_parser,
            PageTypeEnum.DRUG_DETAIL: self._drug_parser,
            PageTypeEnum.DOCTOR_DETAIL: self._doctor_parser,
            PageTypeEnum.PUBLIC_QA_DETAIL: self._qa_parser,
            PageTypeEnum.TREATMENT_DETAIL: self._treatment_parser,
        }

    # ── internal helpers ───────────────────────────────────────────────────

    def _get_base_url(self) -> str:
        if self.site_config is not None and hasattr(self.site_config, "base_url"):
            return self.site_config.base_url
        return "https://www.haodf.com"

    def _is_denied(self, path: str) -> bool:
        """Check if path matches any deny patterns."""
        deny = {"/login", "/register", "/user", "/account",
                "/share", "/comment", "/pay", "/order"}
        return any(d in path for d in deny)
