"""Chunyu Yisheng (chunyuyisheng.com) site spider.

URL patterns:
    - LIST:             /pc/disease/hot/
    - DISEASE_DETAIL:   /pc/disease/{id}/
    - PUBLIC_QA_DETAIL: /pc/qalist/clinicno_{id}/
"""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from core.scheduler.scheduler import BaseSpider
from core.parser.base_parser import BaseParser
from schemas.common import FetchedPage, PageTypeEnum, UrlItem, PAGE_TYPE_PRIORITY

from sites.chunyu.parsers.disease_parser import DiseaseParser
from sites.chunyu.parsers.qa_parser import QaParser

# ── URL pattern compiled regexes ───────────────────────────────────────────

_DISEASE_DETAIL_RE = re.compile(r"/pc/disease/\d+/")
_QA_DETAIL_RE = re.compile(r"/pc/qalist/clinicno_\w+")
_LIST_RE = re.compile(r"/pc/disease/hot/")
_PAGINATION_RE = re.compile(r"/pc/disease/hot/\??.*page=\d+")


class ChunyuSpider(BaseSpider):
    site_name: str = "chunyu"

    # ── Seeds ──────────────────────────────────────────────────────────────

    def discover_seeds(self) -> list[str]:
        """Return seed URLs from config or default."""
        if self.site_config and hasattr(self.site_config, "seed_urls"):
            return list(self.site_config.seed_urls)
        return ["https://chunyuyisheng.com/pc/disease/hot/"]

    # ── Link discovery ─────────────────────────────────────────────────────

    def discover_links(self, page: FetchedPage) -> list[UrlItem]:
        """Extract child URLs from a fetched page with priorities and types."""
        soup = BeautifulSoup(page.html, "lxml")
        base_tag = soup.find("base", href=True)
        base_url = base_tag["href"] if base_tag else page.url
        items: list[UrlItem] = []

        seen = set()
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            absolute = urljoin(base_url, href)

            # Only keep in-domain URLs
            if "chunyuyisheng.com" not in absolute:
                continue

            # Deduplicate within this discovery batch
            if absolute in seen:
                continue
            seen.add(absolute)

            ptype = self.preliminary_page_type(absolute)
            priority = PAGE_TYPE_PRIORITY.get(ptype, 9)

            items.append(UrlItem(
                url=absolute,
                page_type=ptype,
                priority=priority,
                parent_url=page.url,
            ))

        return items

    # ── Preliminary page type ──────────────────────────────────────────────

    def preliminary_page_type(self, url: str) -> PageTypeEnum:
        """Fast page type guess from URL pattern alone."""
        # Strip protocol prefix for pattern matching
        clean = url.split("://", 1)[-1] if "://" in url else url
        path = "/" + clean.split("/", 1)[1] if "/" in clean else ""

        if _DISEASE_DETAIL_RE.search(path):
            return PageTypeEnum.DISEASE_DETAIL
        if _QA_DETAIL_RE.search(path):
            return PageTypeEnum.PUBLIC_QA_DETAIL
        if _PAGINATION_RE.search(path):
            return PageTypeEnum.PAGINATION
        if _LIST_RE.search(path):
            return PageTypeEnum.LIST

        return PageTypeEnum.UNKNOWN

    # ── Parsers ────────────────────────────────────────────────────────────

    def get_parsers(self) -> dict[PageTypeEnum, BaseParser]:
        """Return mapping of page_type -> parser instances."""
        return {
            PageTypeEnum.DISEASE_DETAIL: DiseaseParser(),
            PageTypeEnum.PUBLIC_QA_DETAIL: QaParser(),
        }
