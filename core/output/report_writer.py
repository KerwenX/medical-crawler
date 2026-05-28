"""Report writer — crawling_report, parse_report, coverage_report.

Generated at run completion from MetricsCollector and per-entity stats.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.logging_.metrics import MetricsCollector


class ReportWriter:
    """Generate JSON reports at the end of a crawl run."""

    def __init__(self, reports_dir: Path):
        self._reports_dir = reports_dir
        reports_dir.mkdir(parents=True, exist_ok=True)

    def write_crawling_report(self, metrics: MetricsCollector) -> None:
        """Write crawling_report.json."""
        data = metrics.to_dict()
        data["report_type"] = "crawling_report"
        self._write("crawling_report.json", data)

    def write_parse_report(
        self,
        metrics: MetricsCollector,
        entity_counts: dict[str, int],
    ) -> None:
        """Write parse_report.json with entity type breakdown."""
        data = {
            "report_type": "parse_report",
            "total_entities_extracted": sum(entity_counts.values()),
            "entity_counts": entity_counts,
            "parse_failures": metrics.parse_failures,
            "success_rate": metrics.success_rate,
        }
        self._write("parse_report.json", data)

    def write_coverage_report(
        self,
        entity_counts: dict[str, int],
        field_coverage: dict[str, dict[str, float]],
    ) -> None:
        """Write coverage_report.json — field-level coverage per entity type."""
        data = {
            "report_type": "coverage_report",
            "entity_counts": entity_counts,
            "field_coverage": field_coverage,
        }
        self._write("coverage_report.json", data)

    def write_failed_urls(self, failed: list[dict[str, Any]], path: Path) -> None:
        """Write failed_urls.jsonl."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            for record in failed:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def write_skipped_urls(self, skipped: list[dict[str, Any]], path: Path) -> None:
        """Write skipped_urls.jsonl."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for record in skipped:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _write(self, filename: str, data: dict[str, Any]) -> None:
        path = self._reports_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
