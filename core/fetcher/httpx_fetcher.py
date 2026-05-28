"""Lightweight httpx-based page fetcher for simple static pages.

Used as a fallback when the site config has playwright=False.
"""

from __future__ import annotations

import time

import httpx
from loguru import logger

from schemas.common import FetchResult


class HttpxFetcher:
    """Minimal synchronous HTTP fetcher for static pages."""

    def __init__(self, timeout_ms: int = 30000):
        self._client = httpx.Client(
            timeout=timeout_ms / 1000.0,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            },
        )

    def fetch(self, url: str, headers: dict[str, str] | None = None) -> FetchResult:
        """Fetch a single URL synchronously."""
        start = time.monotonic()
        try:
            resp = self._client.get(url, headers=headers or {})
            elapsed = (time.monotonic() - start) * 1000
            html = resp.text
            # Extract title from HTML (basic)
            title = ""
            if "<title>" in html:
                end = html.find("</title>")
                start_pos = html.find("<title>") + 7
                if end > start_pos:
                    title = html[start_pos:end].strip()

            return FetchResult(
                url=url,
                final_url=str(resp.url),
                title=title,
                html=html,
                status_code=resp.status_code,
                headers=dict(resp.headers),
                content_length=len(html),
                fetch_time_ms=elapsed,
            )
        except Exception as exc:
            elapsed = (time.monotonic() - start) * 1000
            logger.error(f"[httpx] fetch error: {url} — {exc}")
            return FetchResult(
                url=url,
                status_code=0,
                error=str(exc),
                fetch_time_ms=elapsed,
            )

    def close(self) -> None:
        self._client.close()
