"""RunOrchestrator — the central pipeline coordinator.

Ties together the entire crawl pipeline:
    URL queue → fetch → page type detect → parse → write → discover links → repeat

Supports checkpoint/resume, rate limiting, circuit breaking, and site-level orchestration.
"""

from __future__ import annotations

import asyncio
import signal
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from loguru import logger

from core.config.loader import ConfigLoader
from core.config.site_config import GlobalConfig, SiteConfig
from core.dedup.entity_dedup import EntityDedup
from core.fetcher.circuit_breaker import CircuitBreaker
from core.fetcher.playwright_fetcher import PlaywrightFetcher
from core.fetcher.httpx_fetcher import HttpxFetcher
from core.fetcher.rate_limiter import TokenBucketRateLimiter
from core.fetcher.retry import RetryController, MaxRetriesExceeded
from core.logging_.logger import configure_loguru
from core.logging_.metrics import MetricsCollector
from core.output.csv_writer import CsvWriter
from core.output.jsonl_writer import JsonlWriter
from core.output.report_writer import ReportWriter
from core.parser.dispatch import ParserDispatch
from core.parser.page_type_detector import PageTypeDetector
from core.queue.checkpoint import CheckpointManager
from core.queue.dedup import UrlDedup
from core.queue.url_queue import UrlQueue
from core.scheduler.scheduler import BaseSpider
from schemas.common import (
    FetchedPage, PageTypeEnum, RunState, UrlItem, UrlProgress,
    FetchedPage, PAGE_TYPE_PRIORITY,
)


class RunOrchestrator:
    """Coordinates a crawl run for a single site.

    Wires together: queue → fetch → detect → parse → write → discover → repeat.
    """

    def __init__(
        self,
        spider: BaseSpider,
        site_config: SiteConfig,
        global_config: GlobalConfig | None = None,
        max_urls: int | None = None,
        resume: bool = False,
        dry_run: bool = False,
    ):
        self.spider = spider
        self.site_config = site_config
        self.global_config = global_config or GlobalConfig()
        self.max_urls = max_urls or self.global_config.max_total_urls
        self.dry_run = dry_run
        self._resume = resume

        # State
        self.run_id: str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self._shutdown_requested = False
        self._paused = False

        # Components (initialized in setup())
        self._url_dedup: UrlDedup | None = None
        self._url_queue: UrlQueue | None = None
        self._checkpoint: CheckpointManager | None = None
        self._rate_limiter: TokenBucketRateLimiter | None = None
        self._retry: RetryController | None = None
        self._circuit_breaker: CircuitBreaker | None = None
        self._playwright: PlaywrightFetcher | None = None
        self._httpx_fetcher: HttpxFetcher | None = None
        self._page_detector: PageTypeDetector | None = None
        self._parser_dispatch: ParserDispatch | None = None
        self._entity_dedup: dict[str, EntityDedup] = {}
        self._jsonl_writers: dict[str, JsonlWriter] = {}
        self._csv_writers: dict[str, CsvWriter] = {}
        self._metrics: MetricsCollector | None = None
        self._report_writer: ReportWriter | None = None

        # Output paths
        self._output_root: Path | None = None
        self._run_dir: Path | None = None

        # Run state
        self._run_state: RunState | None = None

        # Collectors
        self._failed_urls: list[dict] = []
        self._skipped_urls: list[dict] = []

    # ── Setup ───────────────────────────────────────────────────────────────

    async def setup(self) -> None:
        """Initialize all components and set up output directories."""
        site = self.site_config.name

        # Output structure
        self._output_root = Path(self.global_config.output_root)
        self._run_dir = self._output_root / self.run_id
        log_dir = self._run_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)

        configure_loguru(self.run_id, log_dir, self.global_config.log_level)

        jsonl_dir = self._run_dir / "jsonl"
        csv_dir = self._run_dir / "csv"
        reports_dir = self._run_dir / "reports"
        state_dir = self._run_dir / "state"

        for d in (jsonl_dir, csv_dir, reports_dir, state_dir):
            d.mkdir(parents=True, exist_ok=True)

        # Core components
        self._url_dedup = UrlDedup()
        self._url_queue = UrlQueue()
        self._checkpoint = CheckpointManager(state_dir)
        self._rate_limiter = TokenBucketRateLimiter(
            site, self.site_config.rate_limit
        )
        self._retry = RetryController(max_retries=3, base_delay=1.0)
        self._circuit_breaker = CircuitBreaker(
            site_name=site,
            failure_threshold=5,
            timeout_seconds=60.0,
        )
        self._metrics = MetricsCollector()

        # Fetcher
        if self.site_config.playwright:
            self._playwright = PlaywrightFetcher(
                headless=self.global_config.headless,
                browser_type=self.global_config.browser_type,
            )
            await self._playwright.start()
            await self._playwright.create_context(
                site, headers=self.site_config.headers
            )
        else:
            self._httpx_fetcher = HttpxFetcher(
                timeout_ms=self.site_config.request_timeout_ms
            )

        # Parser pipeline
        self._page_detector = PageTypeDetector(
            getattr(self.spider, "page_type_patterns", None)
        )
        parsers = self.spider.get_parsers()
        self._parser_dispatch = ParserDispatch(parsers)

        # Entity dedup per type
        for entity_type in self.site_config.entity_types:
            self._entity_dedup[entity_type] = EntityDedup()

        # Writers
        for entity_type in self.site_config.entity_types:
            self._jsonl_writers[entity_type] = JsonlWriter(
                jsonl_dir / f"{entity_type}.jsonl", entity_type
            )

        # Relation writer (always present — independent output per CONTEXT.md)
        self._jsonl_writers["relation"] = JsonlWriter(
            jsonl_dir / "relation.jsonl", "relation"
        )

        # Report writer
        self._report_writer = ReportWriter(reports_dir)

        # Resume or start fresh
        if self._resume:
            await self._resume_from_checkpoint()
        else:
            await self._seed_from_spider()

        self._run_state = RunState(
            run_id=self.run_id,
            site_name=site,
        )

        logger.info(
            f"[orchestrator] setup complete — site={site} "
            f"run_id={self.run_id} queue_size={self._url_queue.size()}"
        )

    # ── Main Loop ───────────────────────────────────────────────────────────

    async def run(self) -> RunState:
        """Run the crawl pipeline until queue is empty or max URLs reached."""
        await self.setup()

        # Register signal handlers for graceful shutdown
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                asyncio.get_event_loop().add_signal_handler(
                    sig, lambda: setattr(self, "_shutdown_requested", True)
                )
            except NotImplementedError:
                pass  # Windows doesn't support add_signal_handler

        logger.info(f"[orchestrator] starting crawl — site={self.site_config.name}")

        semaphore = asyncio.Semaphore(self.site_config.max_concurrency)
        tasks = set()

        last_checkpoint = time.time()
        urls_since_checkpoint = 0

        while not self._shutdown_requested:
            if self.max_urls and self._metrics.urls_fetched >= self.max_urls:
                logger.info(f"[orchestrator] max_urls reached: {self.max_urls}")
                break

            item = self._url_queue.pop()
            if item is None:
                if tasks:
                    # Tasks are still running — they may push new URLs
                    await asyncio.sleep(0.5)
                    continue
                else:
                    break  # Queue empty and no pending work

            task = asyncio.create_task(
                self._process_url(item, semaphore)
            )
            tasks.add(task)
            task.add_done_callback(tasks.discard)

            urls_since_checkpoint += 1
            # Periodic checkpoint
            now = time.time()
            if (
                now - last_checkpoint >= self.global_config.checkpoint_interval_seconds
                or urls_since_checkpoint >= self.global_config.checkpoint_interval_urls
            ):
                self._save_checkpoint()
                last_checkpoint = now
                urls_since_checkpoint = 0

            # Log status
            if self._metrics.should_log(interval=15.0):
                logger.info(self._metrics.status_line(self.site_config.name))

        # Wait for remaining tasks
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        # Final save
        self._save_checkpoint()
        await self._cleanup()
        return self._finish()

    # ── URL Processing ──────────────────────────────────────────────────────

    async def _process_url(self, item: UrlItem, semaphore: asyncio.Semaphore) -> None:
        async with semaphore:
            if self._shutdown_requested or self._paused:
                return

            # Check circuit breaker
            if not self._circuit_breaker.allow_request():
                logger.warning(
                    f"[orchestrator] circuit open, skipping: {item.url}"
                )
                self._url_queue.push(item)  # re-queue for later
                await asyncio.sleep(5)
                return

            # Rate limit
            await self._rate_limiter.acquire()

            url = item.url
            logger.debug(f"[orchestrator] fetching: {url} type={item.page_type.value}")

            try:
                # Fetch
                fetch_result = await self._retry.execute(
                    self._fetch_page, url, url=url
                )
            except MaxRetriesExceeded as exc:
                logger.error(f"[orchestrator] max retries exceeded: {url}")
                self._circuit_breaker.record_failure()
                self._metrics.record_failure()
                self._failed_urls.append({
                    "url": url, "error": str(exc),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                return

            if fetch_result.error or fetch_result.status_code == 0:
                self._circuit_breaker.record_failure()
                self._metrics.record_failure(fetch_result.status_code)
                self._failed_urls.append({
                    "url": url, "error": fetch_result.error,
                    "status_code": fetch_result.status_code,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                return

            if fetch_result.status_code == 403 or "blocked" in fetch_result.error.lower():
                self._metrics.record_blocked()
                self._skipped_urls.append({
                    "url": url, "reason": "blocked",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                return

            self._circuit_breaker.record_success()
            self._metrics.record_fetch(
                fetch_result.status_code, fetch_result.content_length
            )

            # Build FetchedPage
            page = FetchedPage(
                url=item.url,
                final_url=fetch_result.final_url,
                title=fetch_result.title,
                html=fetch_result.html,
                status_code=fetch_result.status_code,
                fetch_time_ms=fetch_result.fetch_time_ms,
            )

            # Page type detection
            spider_hint = item.page_type
            detected_type = self._page_detector.detect(page, spider_hint)
            page.detected_page_type = detected_type

            # Parse or discover
            if detected_type in (
                PageTypeEnum.INDEX, PageTypeEnum.LIST, PageTypeEnum.PAGINATION,
                PageTypeEnum.TAG, PageTypeEnum.SEARCH, PageTypeEnum.RELATED_ENTITY,
            ):
                # URL discovery only
                await self._discover_and_enqueue(page)
            elif detected_type in getattr(PAGE_TYPE_PRIORITY, "_value2member_map_", {}):
                # Detail page — parse
                parse_result = self._parser_dispatch.dispatch(page)
                if parse_result:
                    await self._handle_parse_result(page, parse_result)
                else:
                    # Check if skipped
                    pass
            else:
                # UNKNOWN, INVALID, BLOCKED
                skipped = self._parser_dispatch.get_skipped()
                if skipped:
                    self._skipped_urls.extend(skipped)
                    self._metrics.record_skip()
                # Also try to discover links
                await self._discover_and_enqueue(page)

    async def _fetch_page(self, url: str) -> "FetchResult":
        if self._playwright:
            return await self._playwright.fetch(
                site_name=self.site_config.name,
                url=url,
                wait_selector=self.site_config.wait_selector,
                wait_time_ms=2000,
                timeout_ms=self.site_config.request_timeout_ms,
            )
        elif self._httpx_fetcher:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(
                None, self._httpx_fetcher.fetch, url
            )
        else:
            raise RuntimeError("No fetcher available")

    async def _discover_and_enqueue(self, page: FetchedPage) -> None:
        try:
            links = self.spider.discover_links(page)
        except Exception as exc:
            logger.warning(f"[orchestrator] link discovery error: {exc}")
            return

        new_count = 0
        for item in links:
            canonical = self._url_dedup.canonicalize(item.url)
            item.canonical_url = canonical
            if canonical and self._url_dedup.is_new(item.url):
                # Assign priority based on page type
                if item.page_type in PAGE_TYPE_PRIORITY:
                    item.priority = PAGE_TYPE_PRIORITY[item.page_type]
                self._url_queue.push(item)
                new_count += 1

        if new_count:
            self._metrics.record_discovered(new_count)

    async def _handle_parse_result(self, page: FetchedPage, result) -> None:
        entity_type = result.entity_type
        entity_data = result.entity_data

        # Entity dedup — doctor uses name+hospital; others use standard_name+aliases
        ed = self._entity_dedup.get(entity_type)
        if ed:
            if entity_type == "doctor":
                name = entity_data.get("name", "")
                hospital = entity_data.get("hospital") or ""
                dedup_key = f"{name}|{hospital}" if hospital else name
                if not ed.is_new(dedup_key, []):
                    logger.debug(
                        f"[orchestrator] duplicate doctor skipped: {dedup_key}"
                    )
                    return
            else:
                name = entity_data.get("standard_name") or entity_data.get("name") or ""
                aliases = entity_data.get("aliases", [])
                if not ed.is_new(name, aliases):
                    logger.debug(
                        f"[orchestrator] duplicate entity skipped: {name}"
                    )
                    return

        # Add source info
        entity_data.setdefault("source_site", self.site_config.name)
        if "source_url" not in entity_data and "source_urls" not in entity_data:
            entity_data["source_url"] = page.url

        # Dry run: log but don't save
        if self.dry_run:
            logger.info(
                f"[dry-run] parsed {entity_type}: {entity_data.get('standard_name', entity_data.get('name', ''))} "
                f"from {page.url}"
            )
            self._metrics.record_parse(entity_type)
            self._run_state.urls_parsed += 1
            return

        # Write to output
        writer = self._jsonl_writers.get(entity_type)
        if writer:
            writer.write(entity_data)

        # Write relations (independent output entity per CONTEXT.md)
        relation_writer = self._jsonl_writers.get("relation")
        if relation_writer and result.relations:
            for rel in result.relations:
                rel.setdefault("source_site", self.site_config.name)
                rel.setdefault("source_url", page.url)
                relation_writer.write(rel)

        # Process additional entities (e.g., Check/Treatment from disease pages)
        if result.additional_entities:
            jsonl_dir = self._run_dir / "jsonl"
            for add_entity in result.additional_entities:
                add_type = add_entity.get("entity_type", "")
                if not add_type:
                    continue

                # Lazy-create writer + dedup for types not in original config
                writer = self._jsonl_writers.get(add_type)
                if not writer:
                    writer = JsonlWriter(
                        jsonl_dir / f"{add_type}.jsonl", add_type
                    )
                    self._jsonl_writers[add_type] = writer
                ed = self._entity_dedup.get(add_type)
                if not ed:
                    ed = EntityDedup()
                    self._entity_dedup[add_type] = ed

                # Dedup (same rules as main entity path)
                name_key = (
                    add_entity.get("standard_name")
                    or add_entity.get("name") or ""
                )
                aliases = add_entity.get("aliases", [])
                if not ed.is_new(name_key, aliases):
                    continue

                add_entity.setdefault("source_site", self.site_config.name)
                add_entity.setdefault("source_url", page.url)
                writer.write(add_entity)
                self._metrics.record_parse(add_type)

        self._metrics.record_parse(entity_type)
        self._run_state.urls_parsed += 1

        # Also discover links from detail pages (related entities)
        await self._discover_and_enqueue(page)

    # ── Seed & Resume ───────────────────────────────────────────────────────

    async def _seed_from_spider(self) -> None:
        """Discover initial seed URLs from the spider."""
        seeds = self.spider.discover_seeds()
        for url in seeds:
            if self._url_dedup.is_new(url):
                pt = self.spider.preliminary_page_type(url)
                priority = PAGE_TYPE_PRIORITY.get(pt, 9)
                item = UrlItem(
                    url=url,
                    canonical_url=self._url_dedup.canonicalize(url),
                    page_type=pt,
                    priority=priority,
                    depth=0,
                )
                self._url_queue.push(item)
        logger.info(f"[orchestrator] seeded {len(seeds)} URLs from spider")
        self._metrics.record_discovered(len(seeds))

    async def _resume_from_checkpoint(self) -> None:
        """Restore state from a previous checkpoint."""
        state = self._checkpoint.load_run_state()
        if state:
            self.run_id = state.run_id
            self._run_state = state
            # Restore queue
            items = self._checkpoint.load_queue_snapshot()
            self._url_queue.restore_batch(items)
            # Restore URL progress
            progress = self._checkpoint.load_url_progress()
            for _, rec in progress.items():
                self._url_dedup.mark_seen(rec.canonical_url)
            # Restore metrics
            self._metrics.urls_discovered = state.urls_discovered
            self._metrics.urls_fetched = state.urls_fetched
            self._metrics.urls_parsed = state.urls_parsed
            self._metrics.urls_failed = state.urls_failed
            self._metrics.urls_skipped = state.urls_skipped
            logger.info(f"[orchestrator] resumed run {self.run_id}")
        else:
            logger.warning("[orchestrator] no checkpoint found, starting fresh")
            await self._seed_from_spider()

    # ── Checkpoint ──────────────────────────────────────────────────────────

    def _save_checkpoint(self) -> None:
        if self._run_state is None:
            return
        self._run_state.urls_discovered = self._metrics.urls_discovered
        self._run_state.urls_fetched = self._metrics.urls_fetched
        self._run_state.urls_parsed = self._metrics.urls_parsed
        self._run_state.urls_failed = self._metrics.urls_failed
        self._run_state.urls_skipped = self._metrics.urls_skipped
        self._checkpoint.save_run_state(self._run_state)
        items = self._url_queue.drain_all()
        self._checkpoint.save_queue_snapshot(items)
        self._url_queue.restore_batch(items)  # put items back
        logger.debug(f"[orchestrator] checkpoint saved — qsize={len(items)}")

    # ── Cleanup ─────────────────────────────────────────────────────────────

    async def _cleanup(self) -> None:
        if self._playwright:
            await self._playwright.stop()
        if self._httpx_fetcher:
            self._httpx_fetcher.close()

    # ── Finish ──────────────────────────────────────────────────────────────

    def _finish(self) -> RunState:
        """Finalize run, write reports."""
        self._run_state.status = "completed" if not self._shutdown_requested else "paused"
        self._save_checkpoint()

        # Write reports
        self._report_writer.write_crawling_report(self._metrics)
        entity_counts = {}
        for et, writer in self._jsonl_writers.items():
            entity_counts[et] = writer.count()
        self._report_writer.write_parse_report(self._metrics, entity_counts)
        self._report_writer.write_coverage_report(entity_counts, {})

        # Write failed/skipped
        if self._failed_urls:
            self._report_writer.write_failed_urls(
                self._failed_urls,
                self._run_dir / "failed_urls.jsonl",
            )
        skipped = self._skipped_urls + self._parser_dispatch.get_skipped()
        if skipped:
            self._report_writer.write_skipped_urls(
                skipped,
                self._run_dir / "skipped_urls.jsonl",
            )

        logger.info(
            f"[orchestrator] run complete — {self._metrics.status_line(self.site_config.name)}"
        )
        return self._run_state
