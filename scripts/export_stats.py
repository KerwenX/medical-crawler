"""Export aggregate statistics from crawl runs.

Usage:
    python scripts/export_stats.py --output-dir outputs
    python scripts/export_stats.py --run-dir outputs/20250101_120000
    python scripts/export_stats.py --output-dir outputs --format csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import timezone, datetime
from pathlib import Path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export aggregate statistics from crawl runs",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--output-dir",
        type=Path,
        help="Path to the outputs/ directory (aggregates all runs)",
    )
    group.add_argument(
        "--run-dir",
        type=Path,
        help="Path to a specific run directory",
    )
    parser.add_argument(
        "--format", "-f",
        choices=["json", "csv"],
        default="json",
        help="Output format (default: json)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output file path (default: stdout)",
    )
    return parser.parse_args(argv)


def _read_run_state(run_dir: Path) -> dict | None:
    """Read run_state.json from a run directory."""
    state_path = run_dir / "state" / "run_state.json"
    if not state_path.exists():
        return None
    with open(state_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _read_entity_counts(run_dir: Path) -> dict[str, int]:
    """Read entity counts from parse_report.json or by counting jsonl files."""
    report_path = run_dir / "reports" / "parse_report.json"
    if report_path.exists():
        with open(report_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("entity_counts", {})

    # Fallback: count lines in jsonl files
    counts = {}
    jsonl_dir = run_dir / "jsonl"
    if jsonl_dir.is_dir():
        for jf in jsonl_dir.glob("*.jsonl"):
            entity_type = jf.stem
            with open(jf, "r", encoding="utf-8") as f:
                counts[entity_type] = sum(1 for _ in f)
    return counts


def _collect_run_stats(run_dir: Path) -> dict | None:
    """Collect stats from a single run directory."""
    state = _read_run_state(run_dir)
    if not state:
        return None

    entities = _read_entity_counts(run_dir)
    total_entities = sum(entities.values())

    return {
        "run_id": run_dir.name,
        "site_name": state.get("site_name", ""),
        "status": state.get("status", "unknown"),
        "urls_discovered": state.get("urls_discovered", 0),
        "urls_fetched": state.get("urls_fetched", 0),
        "urls_parsed": state.get("urls_parsed", 0),
        "urls_failed": state.get("urls_failed", 0),
        "urls_skipped": state.get("urls_skipped", 0),
        "total_entities": total_entities,
        "entity_counts": entities,
        "last_checkpoint_at": state.get("last_checkpoint_at", ""),
    }


def _collect_all_runs(output_dir: Path) -> list[dict]:
    """Collect stats from all run directories."""
    runs = []
    if not output_dir.is_dir():
        return runs
    for run_dir in sorted(output_dir.iterdir(), reverse=True):
        if not run_dir.is_dir():
            continue
        stats = _collect_run_stats(run_dir)
        if stats:
            runs.append(stats)
    return runs


def _format_csv(stats: list[dict]) -> str:
    """Format stats as CSV string."""
    if not stats:
        return ""

    fieldnames = [
        "run_id", "site_name", "status",
        "urls_discovered", "urls_fetched", "urls_parsed",
        "urls_failed", "urls_skipped", "total_entities",
    ]
    output = csv.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(stats)
    return output.getvalue()


def _format_json(stats: list[dict]) -> str:
    """Format stats as JSON string."""
    summary = {
        "total_runs": len(stats),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runs": stats,
    }
    return json.dumps(summary, ensure_ascii=False, indent=2)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    if args.run_dir:
        stats = _collect_run_stats(Path(args.run_dir))
        stats_list = [stats] if stats else []
    else:
        stats_list = _collect_all_runs(Path(args.output_dir))

    if not stats_list:
        print("No run data found.")
        return 1

    if args.format == "csv":
        output = _format_csv(stats_list)
    else:
        output = _format_json(stats_list)

    if args.out:
        args.out.write_text(output, encoding="utf-8")
        print(f"Stats written to {args.out}")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
