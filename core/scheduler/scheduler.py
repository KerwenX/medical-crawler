"""Base spider class — every site plugin extends this.

Provides the interface that the RunOrchestrator uses to interact with
site-specific logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from schemas.common import FetchedPage, PageTypeEnum, UrlItem
from core.parser.base_parser import BaseParser


class BaseSpider(ABC):
    """Abstract base for all site-specific spiders.

    Each site plugin must implement:
        discover_seeds()  — return initial URL list
        discover_links() — from a fetched page, extract new URLs
        preliminary_page_type() — fast URL-based type guess
        get_parsers() — mapping of page_type -> parser instance
    """

    site_name: str = ""
    site_config: Optional[object] = None  # SiteConfig set by engine

    @abstractmethod
    def discover_seeds(self) -> list[str]:
        """Return initial seed URLs for the site (index pages, category pages)."""
        ...

    @abstractmethod
    def discover_links(self, page: FetchedPage) -> list[UrlItem]:
        """Extract child URLs from a fetched page with priorities and types."""
        ...

    @abstractmethod
    def preliminary_page_type(self, url: str) -> PageTypeEnum:
        """Fast page type guess from URL pattern alone."""
        ...

    @abstractmethod
    def get_parsers(self) -> dict[PageTypeEnum, BaseParser]:
        """Return mapping of page_type -> parser instances."""
        ...
