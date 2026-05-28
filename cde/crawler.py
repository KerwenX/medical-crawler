"""CDE Patent Crawler using Playwright for browser automation.

Key design choices:
- Uses response interception to capture API data (MmEwMD tokens are JS-generated)
- Navigates via pagination UI (click), captures list API responses
- Clicks "查看" buttons in DOM to trigger detail API calls, captures responses
- Supports checkpoint-based resume via SQLite
"""

import asyncio
import json
import time
from pathlib import Path

from loguru import logger
from playwright.async_api import async_playwright, Page, Browser, BrowserContext, Response as PwResponse

from cde.config import CrawlConfig
from cde.constants import LIST_URL, LIST_API, DETAIL_API, PAGE_SIZE
from cde.database import PatentDatabase
from cde.models import PatentRecord


class CdePatentCrawler:
    """Crawler for the CDE patent registration platform."""

    def __init__(self, config: CrawlConfig, db: PatentDatabase):
        self.config = config
        self.db = db
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._stop_flag = False

        # Response interception data
        self._pending_list_data: dict | None = None
        self._list_data_event: asyncio.Event = asyncio.Event()
        self._pending_detail_data: dict | None = None
        self._detail_data_event: asyncio.Event = asyncio.Event()

    async def _on_response(self, response: PwResponse):
        """Intercept API responses."""
        url = response.url
        status = response.status

        if LIST_API in url and status == 200:
            try:
                data = await response.json()
                if data.get("code") == 200:
                    self._pending_list_data = data
                    self._list_data_event.set()
            except Exception:
                pass

        elif DETAIL_API in url and status == 200:
            try:
                data = await response.json()
                if data.get("code") == 200 and data.get("data"):
                    self._pending_detail_data = data
                    self._detail_data_event.set()
            except Exception:
                pass

    async def start(self) -> Page:
        """Launch browser and navigate to the CDE list page."""
        logger.info("Launching browser...")
        playwright = await async_playwright().start()

        self._browser = await playwright.chromium.launch(
            headless=self.config.headless,
            slow_mo=self.config.slow_mo,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )

        context_kwargs = {
            "viewport": {
                "width": self.config.viewport_width,
                "height": self.config.viewport_height,
            },
        }
        if self.config.user_data_dir:
            context_kwargs["user_data_dir"] = self.config.user_data_dir
        self._context = await self._browser.new_context(**context_kwargs)

        self._page = await self._context.new_page()
        await self._page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        """)

        # Set up response interception
        self._page.on("response", self._on_response)

        logger.info(f"Navigating to {LIST_URL} ...")
        await self._page.goto(LIST_URL, wait_until="domcontentloaded",
                               timeout=self.config.request_timeout)
        await self._wait_for_data_load()
        logger.info("Page loaded, WAF passed.")

        return self._page

    async def _wait_for_data_load(self, max_wait: int = 120):
        """Wait for WAF to pass and list data to load."""
        start = time.time()
        while time.time() - start < max_wait:
            try:
                has_rows = await self._page.evaluate("""
                    () => document.querySelectorAll('.el-table__body-wrapper tbody tr').length > 0
                """)
                if has_rows:
                    return
            except Exception:
                pass
            await asyncio.sleep(2)
        raise TimeoutError(f"Page failed to load data within {max_wait}s")

    async def _wait_for_list_response(self, timeout: int = 30) -> dict | None:
        """Wait for a list API response to arrive."""
        self._list_data_event.clear()
        try:
            await asyncio.wait_for(self._list_data_event.wait(), timeout=timeout)
            data = self._pending_list_data
            self._pending_list_data = None
            return data
        except asyncio.TimeoutError:
            logger.warning(f"Timed out waiting for list API response after {timeout}s")
            self._pending_list_data = None
            return None

    async def _wait_for_detail_response(self, timeout: int = 15) -> dict | None:
        """Wait for a detail API response to arrive."""
        self._detail_data_event.clear()
        try:
            await asyncio.wait_for(self._detail_data_event.wait(), timeout=timeout)
            data = self._pending_detail_data
            self._pending_detail_data = None
            return data
        except asyncio.TimeoutError:
            logger.warning(f"Timed out waiting for detail API response after {timeout}s")
            self._pending_detail_data = None
            return None

    async def _navigate_to_page(self, page_num: int) -> bool:
        """Navigate to a specific page using the Element UI pagination."""
        try:
            # Try typing in the page jump input
            input_sel = ".el-pagination__editor input.el-input__inner"
            await self._page.wait_for_selector(input_sel, timeout=5000)

            # Clear and type the page number
            await self._page.click(input_sel)
            await asyncio.sleep(0.3)
            await self._page.fill(input_sel, "")
            await self._page.type(input_sel, str(page_num), delay=50)
            await self._page.press(input_sel, "Enter")
            return True
        except Exception as e:
            logger.warning(f"Page navigation failed: {e}")
            return False

    async def crawl_page_via_intercept(self, page_num: int) -> int:
        """Crawl a page by intercepting API responses.

        Returns number of records with detail fetched.
        """
        logger.info(f"=== Page {page_num} ===")

        # Navigate to the page - triggers a list API call
        nav_ok = await self._navigate_to_page(page_num)
        if not nav_ok and page_num == 1:
            # Page 1 is already loaded, try reloading
            await self._page.reload(wait_until="domcontentloaded")
            await self._wait_for_data_load()

        # Wait for the list API response
        await asyncio.sleep(2)
        list_data = await self._wait_for_list_response()

        if not list_data:
            logger.error(f"No list data for page {page_num}")
            return 0

        records_data = list_data.get("data", {}).get("records", [])
        if not records_data:
            logger.warning(f"No records on page {page_num}")
            return 0

        # Update checkpoint with total info
        data_section = list_data.get("data", {})
        total = data_section.get("total", 0)
        if total > 0:
            self.db.update_checkpoint(
                total_pages=(total + PAGE_SIZE - 1) // PAGE_SIZE,
                total_records=total,
            )

        # Save all records (list data only first)
        for rec_data in records_data:
            smid_code = rec_data.get("smidCode", "")
            if not smid_code:
                continue
            record = PatentRecord.from_api_record(rec_data)
            self.db.upsert_record(record)

        logger.info(f"Page {page_num}: saved {len(records_data)} records")

        # Now fetch details by clicking "查看" buttons
        detail_count = 0
        view_buttons = await self._page.evaluate("""
            () => {
                const buttons = document.querySelectorAll('.el-table__body-wrapper button:has-text("查看")');
                return buttons.length;
            }
        """)

        for i in range(view_buttons):
            if self._stop_flag:
                break

            try:
                # Get the smidCode from the row to check if detail is needed
                row_smid = await self._page.evaluate(f"""
                    (idx) => {{
                        const rows = document.querySelectorAll('.el-table__body-wrapper tbody tr');
                        // smidCode is not directly in DOM, so we skip the check here
                        // and just click each button
                        return idx;
                    }}
                """, i)

                # Click the i-th "查看" button to open modal
                clicked = await self._page.evaluate(f"""
                    (idx) => {{
                        const buttons = document.querySelectorAll('.el-table__body-wrapper button:has-text("查看")');
                        if (idx < buttons.length) {{
                            buttons[idx].click();
                            return true;
                        }}
                        return false;
                    }}
                """, i)

                if not clicked:
                    continue

                # Wait for detail API response
                detail_data = await self._wait_for_detail_response()

                if detail_data and detail_data.get("data"):
                    detail_info = detail_data["data"]
                    smid_code = detail_info.get("smidCode", "")

                    if smid_code and not self.db.record_detail_fetched(smid_code):
                        record = PatentRecord(smidCode=smid_code)
                        declarations = record.merge_detail(detail_info)
                        self.db.upsert_record(record)
                        self.db.save_declarations(smid_code, declarations)
                        detail_count += 1

                # Close the modal
                await self._page.evaluate("""
                    () => {
                        const closeBtn = document.querySelector('.el-dialog__headerbtn');
                        if (closeBtn) closeBtn.click();
                    }
                """)
                await asyncio.sleep(self.config.detail_delay)

            except Exception as e:
                logger.warning(f"Error processing detail {i} on page {page_num}: {e}")
                # Try to close any open modal
                try:
                    await self._page.keyboard.press("Escape")
                except Exception:
                    pass
                await asyncio.sleep(1)

        # Update checkpoint
        self.db.update_checkpoint(
            current_page=page_num,
            records_with_detail=self.db.get_detail_count(),
        )

        logger.info(
            f"Page {page_num} complete: {len(records_data)} records, "
            f"{detail_count} new details fetched"
        )
        return detail_count

    async def run(self):
        """Run the full crawl with checkpoint resume."""
        try:
            await self.start()

            checkpoint = self.db.get_checkpoint()
            start_page = max(checkpoint.get("current_page", 1), self.config.start_page or 1)
            total_pages = checkpoint.get("total_pages", 0)

            logger.info(f"Starting crawl from page {start_page}")
            if total_pages:
                logger.info(f"Total pages known: {total_pages}")

            # Navigate to start page if needed
            if start_page > 1:
                await self._navigate_to_page(start_page)
                await asyncio.sleep(2)

            page = start_page
            consecutive_errors = 0
            max_consecutive = 5

            while not self._stop_flag:
                if self.config.max_pages > 0 and page - start_page >= self.config.max_pages:
                    logger.info(f"Reached max pages limit: {self.config.max_pages}")
                    break

                # Check if we've gone past total pages
                if total_pages > 0 and page > total_pages:
                    logger.info(f"Passed total pages ({total_pages}). Done.")
                    break

                try:
                    result = await self.crawl_page_via_intercept(page)

                    if result == 0 and page > 1 and total_pages > 0 and page > total_pages:
                        break

                    page += 1
                    consecutive_errors = 0
                    await asyncio.sleep(self.config.page_delay)

                except Exception as e:
                    consecutive_errors += 1
                    logger.error(f"Error on page {page}: {type(e).__name__}: {e}")
                    if consecutive_errors >= max_consecutive:
                        logger.error("Too many consecutive errors, stopping.")
                        break
                    await asyncio.sleep(15)
                    page += 1

            self.db.update_checkpoint(status="completed")
            logger.info("Crawl completed!")
            logger.info(f"Total: {self.db.get_record_count()} records, "
                         f"{self.db.get_detail_count()} with details")

        except Exception as e:
            logger.exception(f"Crawl failed: {e}")
            self.db.update_checkpoint(status="failed")
            raise
        finally:
            await self.cleanup()

    def stop(self):
        """Signal stop."""
        self._stop_flag = True

    async def resume_details(self, batch_size: int = 100):
        """Resume fetching details for pending records.

        Navigates to the page containing pending records and clicks "查看" buttons.
        """
        try:
            if not self._page:
                await self.start()

            pending = self.db.get_pending_detail_ids(limit=batch_size)
            logger.info(f"Resuming detail fetch: {len(pending)} records pending")

            processed = 0
            for smid_code in pending:
                if self._stop_flag:
                    break

                # Find which page this record is on and navigate there
                page_num = (self.db.get_record_count() // PAGE_SIZE) - \
                           (len(pending) // PAGE_SIZE)

                detail_info = None
                for attempt in range(self.config.max_retries):
                    try:
                        # Use page.evaluate to call the API directly
                        result = await self._page.evaluate(f"""
                            async () => {{
                                try {{
                                    const resp = await fetch('/api/zlsm/getInfo?MmEwMD=', {{
                                        method: 'POST',
                                        headers: {{ 'Content-Type': 'application/json' }},
                                        body: JSON.stringify({{ smidCode: '{smid_code}' }})
                                    }});
                                    if (!resp.ok) return null;
                                    return await resp.json();
                                }} catch(e) {{
                                    return null;
                                }}
                            }}
                        """)
                        if result and result.get("code") == 200 and result.get("data"):
                            detail_info = result["data"]
                            break
                    except Exception as e:
                        logger.warning(f"Detail API attempt {attempt + 1} for {smid_code}: {e}")
                        await asyncio.sleep(2 * (attempt + 1))

                if detail_info:
                    record = PatentRecord(smidCode=smid_code)
                    declarations = record.merge_detail(detail_info)
                    self.db.upsert_record(record)
                    self.db.save_declarations(smid_code, declarations)
                    processed += 1
                    logger.debug(f"Detail fetched: {smid_code}")

                await asyncio.sleep(self.config.detail_delay)

            self.db.update_checkpoint(records_with_detail=self.db.get_detail_count())
            logger.info(f"Resume complete: {processed} details fetched")

        except Exception as e:
            logger.exception(f"Resume failed: {e}")
            raise
        finally:
            await self.cleanup()

    async def cleanup(self):
        """Close browser resources."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        self._context = None
        self._browser = None
        self._page = None
        logger.info("Browser closed.")

    async def test_connection(self) -> bool:
        """Quick test to verify browser can access the site and data loads."""
        try:
            page = await self.start()
            has_data = await page.evaluate(
                "() => document.querySelectorAll('.el-table__body-wrapper tbody tr').length > 0"
            )
            return has_data
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
        finally:
            await self.cleanup()
