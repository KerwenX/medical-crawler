"""Abstract base parser class — all site-specific parsers extend this."""

from __future__ import annotations

from abc import ABC, abstractmethod

from schemas.common import FetchedPage, ParseResult


class BaseParser(ABC):
    """Base class for all entity parsers.

    Lifecycle hooks:
        1. can_parse(page) -> bool   — optional fast check before parse()
        2. parse(page) -> ParseResult — extract structured data
    """

    @abstractmethod
    def can_parse(self, page: FetchedPage) -> bool:
        """Return True if this parser can handle the given page."""
        ...

    @abstractmethod
    def parse(self, page: FetchedPage) -> ParseResult:
        """Extract structured entity data from the page."""
        ...

    @property
    def parser_name(self) -> str:
        return self.__class__.__name__
