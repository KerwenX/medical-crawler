"""Playwright-based page fetcher — primary acquisition mechanism.

Uses playwright's async API to launch a browser, navigate to pages,
wait for render, and extract HTML content. Supports per-site browser
contexts with custom headers and viewport configuration.
"""

from __future__ import annotations

import asyncio
import time
from typing import Optional

from loguru import logger
from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Response

from schemas.common import FetchResult


class PlaywrightFetcher:
    """Async browser-based page fetcher using Playwright.

    Lifecycle:
        1. start()  — launch browser
        2. create_context(site_config) — per-site context
        3. fetch(url) — navigate and extract
        4. stop()   — close browser

    Per-request: create Page, navigate, extract, close Page.
    """

    def __init__(self, headless: bool = True, browser_type: str = "chromium"):
        self.headless = headless
        self.browser_type = browser_type
        self._playwright = None
        self._browser: Browser | None = None
        self._contexts: dict[str, BrowserContext] = {}
        self._context_lock = asyncio.Lock()

    async def start(self) -> None:
        """Launch the browser."""
        self._playwright = await async_playwright().start()
        browser_launcher = getattr(self._playwright, self.browser_type)
        self._browser = await browser_launcher.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-setuid-sandbox",
            ],
        )
        logger.info(f"[playwright] browser launched — type={self.browser_type} headless={self.headless}")

    async def stop(self) -> None:
        """Close browser and clean up."""
        for ctx in self._contexts.values():
            await ctx.close()
        self._contexts.clear()
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        logger.info("[playwright] browser stopped")

    async def create_context(
        self,
        site_name: str,
        headers: dict[str, str] | None = None,
        viewport: dict[str, int] | None = None,
        block_images: bool = True,
    ) -> BrowserContext:
        """Create a Browser context for a specific site."""
        if not self._browser:
            await self.start()

        async with self._context_lock:
            if site_name in self._contexts:
                return self._contexts[site_name]

            context = await self._browser.new_context(
                viewport=viewport or {"width": 1920, "height": 1080},
                extra_http_headers=headers or {},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            )

            # Block images and fonts to save bandwidth
            if block_images:
                await context.route(
                    "**/*",
                    self._block_unnecessary_resources,
                )

            self._contexts[site_name] = context
            logger.info(f"[playwright] context created for {site_name}")
            return context

    async def fetch(
        self,
        site_name: str,
        url: str,
        wait_selector: str | None = None,
        wait_time_ms: int = 2000,
        timeout_ms: int = 30000,
    ) -> FetchResult:
        """Fetch a page and return its content.

        Args:
            site_name: Site identifier (must match a created context).
            url: Target URL.
            wait_selector: Optional CSS selector to wait for.
            wait_time_ms: Default wait time if no selector given.
            timeout_ms: Navigation timeout.

        Returns:
            FetchResult with title, html, status_code, etc.
        """
        context = self._contexts.get(site_name)
        if not context:
            raise RuntimeError(f"No browser context for site '{site_name}'")

        page: Page | None = None
        start_time = time.monotonic()

        try:
            page = await context.new_page()
            response: Response | None = await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=timeout_ms,
            )

            # Wait for content to render
            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=10000)
                except Exception:
                    pass  # non-critical, continue anyway
            else:
                await page.wait_for_timeout(wait_time_ms)

            # Check for blocks
            if await self._is_blocked(page):
                logger.warning(f"[playwright] blocked page detected: {url}")
                return FetchResult(
                    url=url,
                    final_url=page.url,
                    status_code=403,
                    error="blocked",
                    fetch_time_ms=(time.monotonic() - start_time) * 1000,
                )

            title = await page.title()
            html = await page.content()
            status = response.status if response else 0
            headers = {}
            if response:
                headers = dict(response.headers)

            # Check for empty content
            if len(html) < 100:
                logger.warning(f"[playwright] near-empty page: {url} ({len(html)} bytes)")

            return FetchResult(
                url=url,
                final_url=page.url,
                title=title,
                html=html,
                status_code=status,
                headers=headers,
                content_length=len(html),
                fetch_time_ms=(time.monotonic() - start_time) * 1000,
            )

        except Exception as exc:
            elapsed = (time.monotonic() - start_time) * 1000
            error_msg = f"{type(exc).__name__}: {exc}"
            logger.error(f"[playwright] fetch error: {url} — {error_msg}")
            return FetchResult(
                url=url,
                final_url="",
                status_code=0,
                error=error_msg,
                fetch_time_ms=elapsed,
            )
        finally:
            if page:
                await page.close()

    async def _is_blocked(self, page: Page) -> bool:
        """Heuristic check for bot-detection / blocking pages."""
        title = (await page.title()).lower()
        html = await page.content()
        text = html[:2000].lower()

        block_signals = [
            "访问被拒绝",
            "access denied",
            "请验证",
            "captcha",
            "人机验证",
            "security check",
            "cf-challenge",
            "cf-browser-verify",
            "<title>attention required",
        ]
        for signal in block_signals:
            if signal in title or signal in text:
                return True
        return False

    @staticmethod
    async def _block_unnecessary_resources(route):
        """Route handler to block images, fonts, stylesheets for performance."""
        if route.request.resource_type in ("image", "font", "stylesheet", "media"):
            await route.abort()
        else:
            await route.continue_()
