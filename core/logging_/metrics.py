"""Run-time metrics collector for crawl statistics and reports."""

from __future__ import annotations

import time
import threading
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class MetricsCollector:
    """Thread-safe metrics accumulator for a single crawl run."""

    urls_discovered: int = 0
    urls_fetched: int = 0
    urls_parsed: int = 0
    urls_failed: int = 0
    urls_skipped: int = 0
    urls_timed_out: int = 0
    urls_blocked: int = 0
    bytes_downloaded: int = 0
    entities_extracted: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    status_code_counts: dict[int, int] = field(default_factory=lambda: defaultdict(int))
    parse_failures: int = 0
    retry_total: int = 0
    start_time: float = field(default_factory=time.monotonic)
    last_log_time: float = field(default_factory=time.monotonic)

    _lock: threading.Lock = field(default_factory=threading.Lock)

    # ── Record methods ──────────────────────────────────────────────────

    def record_discovered(self, count: int = 1) -> None:
        with self._lock:
            self.urls_discovered += count

    def record_fetch(self, status_code: int, content_length: int = 0) -> None:
        with self._lock:
            self.urls_fetched += 1
            self.status_code_counts[status_code] += 1
            self.bytes_downloaded += content_length

    def record_parse(self, entity_type: str | None = None) -> None:
        with self._lock:
            self.urls_parsed += 1
            if entity_type:
                self.entities_extracted[entity_type] += 1

    def record_failure(self, status_code: int = 0) -> None:
        with self._lock:
            self.urls_failed += 1
            if status_code:
                self.status_code_counts[status_code] += 1

    def record_skip(self) -> None:
        with self._lock:
            self.urls_skipped += 1

    def record_timeout(self) -> None:
        with self._lock:
            self.urls_timed_out += 1

    def record_blocked(self) -> None:
        with self._lock:
            self.urls_blocked += 1

    def record_retry(self) -> None:
        with self._lock:
            self.retry_total += 1

    def record_parse_failure(self) -> None:
        with self._lock:
            self.parse_failures += 1

    # ── Query methods ───────────────────────────────────────────────────

    @property
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.start_time

    @property
    def fetch_rate(self) -> float:
        elapsed = self.elapsed_seconds
        return self.urls_fetched / elapsed if elapsed > 0 else 0.0

    @property
    def success_rate(self) -> float:
        total = self.urls_fetched + self.urls_failed
        return self.urls_parsed / total if total > 0 else 0.0

    # ── Logging ─────────────────────────────────────────────────────────

    def should_log(self, interval: float = 10.0) -> bool:
        now = time.monotonic()
        if now - self.last_log_time >= interval:
            self.last_log_time = now
            return True
        return False

    def status_line(self, site_name: str) -> str:
        elapsed = self.elapsed_seconds
        elapsed_str = f"{elapsed:.0f}s" if elapsed < 120 else f"{elapsed / 60:.1f}m"
        return (
            f"[{site_name}] "
            f"discovered={self.urls_discovered} "
            f"fetched={self.urls_fetched} "
            f"parsed={self.urls_parsed} "
            f"failed={self.urls_failed} "
            f"skipped={self.urls_skipped} "
            f"rate={self.fetch_rate:.1f}/s "
            f"elapsed={elapsed_str}"
        )

    def to_dict(self) -> dict:
        """Export all metrics as a dict for report generation."""
        with self._lock:
            return {
                "urls_discovered": self.urls_discovered,
                "urls_fetched": self.urls_fetched,
                "urls_parsed": self.urls_parsed,
                "urls_failed": self.urls_failed,
                "urls_skipped": self.urls_skipped,
                "urls_timed_out": self.urls_timed_out,
                "urls_blocked": self.urls_blocked,
                "bytes_downloaded": self.bytes_downloaded,
                "entities_extracted": dict(self.entities_extracted),
                "status_code_counts": dict(self.status_code_counts),
                "parse_failures": self.parse_failures,
                "retry_total": self.retry_total,
                "elapsed_seconds": self.elapsed_seconds,
                "fetch_rate": self.fetch_rate,
                "success_rate": self.success_rate,
            }
