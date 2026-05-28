"""Run a single-site crawl.

Usage:
    python scripts/run_site.py --site haodf
    python scripts/run_site.py --site haodf --max-urls 100 --dry-run
    python scripts/run_site.py --site haodf --resume
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from core.engine import RunOrchestrator
from core.config.loader import ConfigLoader
from loguru import logger

SITE_SPIDERS: dict[str, str] = {
    "haodf": "sites.haodf.spider.HaodfSpider",
    "chunyu": "sites.chunyu.spider.ChunyuSpider",
    "weiyi": "sites.weiyi.spider.WeiyiSpider",
    "jiankang160": "sites.jiankang160.spider.Jiankang160Spider",
}

_SCRIPT_DIR = Path(__file__).resolve().parent


def _import_spider(site_name: str):
    """Import and return the spider class for a site."""
    class_path = SITE_SPIDERS.get(site_name)
    if not class_path:
        choices = list(SITE_SPIDERS.keys())
        raise ValueError(f"Unknown site '{site_name}'. Available: {choices}")
    module_path, class_name = class_path.rsplit(".", 1)
    mod = importlib.import_module(module_path)
    return getattr(mod, class_name)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a single-site medical data crawl",
    )
    parser.add_argument(
        "--site", "-s",
        required=True,
        choices=list(SITE_SPIDERS.keys()),
        help="Site name to crawl",
    )
    parser.add_argument(
        "--max-urls", "-n",
        type=int,
        default=None,
        help="Maximum number of URLs to fetch (default: unlimited)",
    )
    parser.add_argument(
        "--resume", "-r",
        action="store_true",
        help="Resume from last checkpoint",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse pages but do not write output files",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in headed mode (default: headless)",
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=None,
        help="Path to configs/ directory",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level (default: INFO)",
    )
    return parser.parse_args(argv)


async def _main(args: argparse.Namespace) -> int:
    if args.config_dir:
        ConfigLoader.set_config_dir(Path(args.config_dir))

    site_config = ConfigLoader.load_site(args.site)
    global_config = ConfigLoader.load_global()

    if args.log_level:
        global_config.log_level = args.log_level
    if args.headed:
        global_config.headless = False
    if args.max_urls:
        global_config.max_total_urls = args.max_urls

    spider_cls = _import_spider(args.site)
    spider = spider_cls()
    spider.site_config = site_config

    orchestrator = RunOrchestrator(
        spider=spider,
        site_config=site_config,
        global_config=global_config,
        max_urls=args.max_urls,
        resume=args.resume,
        dry_run=args.dry_run,
    )

    logger.info(
        f"Starting crawl: site={args.site} max_urls={args.max_urls} "
        f"resume={args.resume} dry_run={args.dry_run}"
    )

    try:
        await orchestrator.run()
    except KeyboardInterrupt:
        logger.info("Crawl interrupted by user. Checkpoint saved.")
        return 130

    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    return asyncio.run(_main(args))


if __name__ == "__main__":
    sys.exit(main())
