"""Re-crawl failed URLs from a previous run.

Usage:
    python scripts/retry_failed.py --run-dir outputs/20250101_120000
    python scripts/retry_failed.py --run-dir outputs/20250101_120000 --max-urls 20
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from core.engine import RunOrchestrator
from core.config.loader import ConfigLoader
from loguru import logger
from scripts.run_site import SITE_SPIDERS, _import_spider


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Re-crawl failed URLs from a previous run",
    )
    parser.add_argument(
        "--run-dir",
        type=Path,
        required=True,
        help="Path to a run directory containing failed_urls.jsonl",
    )
    parser.add_argument(
        "--site",
        type=str,
        default=None,
        choices=list(SITE_SPIDERS.keys()),
        help="Site name (auto-detected from run state if omitted)",
    )
    parser.add_argument(
        "--max-urls", "-n",
        type=int,
        default=None,
        help="Maximum number of failed URLs to retry",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in headed mode",
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=None,
        help="Path to configs/ directory",
    )
    return parser.parse_args(argv)


def _read_failed_urls(run_dir: Path) -> list[str]:
    """Read failed URLs from failed_urls.jsonl in the run directory."""
    failed_path = run_dir / "failed_urls.jsonl"
    if not failed_path.exists():
        logger.error(f"failed_urls.jsonl not found in {run_dir}")
        return []

    urls = []
    with open(failed_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                url = record.get("url")
                if url:
                    urls.append(url)
            except json.JSONDecodeError:
                continue

    logger.info(f"Read {len(urls)} failed URLs from {failed_path}")
    return urls


def _detect_site_name(run_dir: Path) -> str | None:
    """Read run_state.json to detect the site name."""
    state_path = run_dir / "state" / "run_state.json"
    if not state_path.exists():
        return None
    with open(state_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("site_name")


async def _main(args: argparse.Namespace) -> int:
    if args.config_dir:
        ConfigLoader.set_config_dir(Path(args.config_dir))

    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        logger.error(f"Run directory not found: {run_dir}")
        return 1

    # Detect or use specified site
    site_name = args.site or _detect_site_name(run_dir)
    if not site_name:
        logger.error("Could not detect site name. Use --site to specify.")
        return 1
    if site_name not in SITE_SPIDERS:
        logger.error(f"Unknown site '{site_name}'. Available: {list(SITE_SPIDERS.keys())}")
        return 1

    # Read failed URLs
    urls = _read_failed_urls(run_dir)
    if not urls:
        logger.info("No failed URLs to retry.")
        return 0

    if args.max_urls:
        urls = urls[:args.max_urls]
        logger.info(f"Limited to {len(urls)} URLs")

    # Load config and spider
    site_config = ConfigLoader.load_site(site_name)
    global_config = ConfigLoader.load_global()
    if args.headed:
        global_config.headless = False

    spider_cls = _import_spider(site_name)
    spider = spider_cls()
    spider.site_config = site_config

    # Override seed URLs with the failed URLs so the spider crawls exactly these
    site_config.seed_urls = urls

    orchestrator = RunOrchestrator(
        spider=spider,
        site_config=site_config,
        global_config=global_config,
        max_urls=args.max_urls or len(urls),
        resume=False,
        dry_run=False,
    )

    logger.info(f"Retrying {len(urls)} failed URLs for site={site_name}")

    try:
        await orchestrator.run()
    except KeyboardInterrupt:
        logger.info("Retry interrupted by user.")
        return 130

    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    return asyncio.run(_main(args))


if __name__ == "__main__":
    sys.exit(main())
