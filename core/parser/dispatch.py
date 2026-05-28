"""Parser dispatch — routes a fetched page to the correct parser."""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger

from core.parser.base_parser import BaseParser
from schemas.common import FetchedPage, PageTypeEnum, ParseResult


class ParserDispatch:
    """Route pages to parsers based on detected page type.

    UNKNOWN pages are logged to skipped_urls but not parsed.
    INVALID/BLOCKED pages are silently dropped.
    """

    def __init__(self, parsers: dict[PageTypeEnum, BaseParser]):
        self._parsers = parsers
        self._skipped: list[dict] = []

    def dispatch(self, page: FetchedPage) -> ParseResult | None:
        """Route page to correct parser and return ParseResult.

        Returns None for pages that should be skipped (UNKNOWN, INVALID, BLOCKED).
        """
        pt = page.detected_page_type

        if pt in (PageTypeEnum.INVALID, PageTypeEnum.BLOCKED):
            logger.debug(f"[dispatch] skipping {pt.value}: {page.url}")
            self._skipped.append({
                "url": page.url,
                "reason": pt.value,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            return None

        if pt == PageTypeEnum.UNKNOWN:
            logger.info(f"[dispatch] unknown page type: {page.url}")
            self._skipped.append({
                "url": page.url,
                "reason": "unknown_page_type",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            return None

        # No parser for LIST/INDEX/PAGINATION pages — these are for URL discovery only
        if pt in (PageTypeEnum.INDEX, PageTypeEnum.LIST, PageTypeEnum.PAGINATION,
                  PageTypeEnum.TAG, PageTypeEnum.SEARCH, PageTypeEnum.RELATED_ENTITY):
            return None

        parser = self._parsers.get(pt)
        if not parser:
            logger.warning(f"[dispatch] no parser for {pt.value}: {page.url}")
            self._skipped.append({
                "url": page.url,
                "reason": f"no_parser_for_{pt.value}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            return None

        try:
            result = parser.parse(page)
            logger.debug(f"[dispatch] {pt.value} parsed ok: {page.url}")
            return result
        except Exception as exc:
            logger.error(f"[dispatch] parse error for {pt.value} {page.url}: {exc}")
            return None

    def get_skipped(self) -> list[dict]:
        """Return list of skipped URL records."""
        return list(self._skipped)
