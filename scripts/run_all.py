"""Run all configured sites in parallel by default.

Usage:
    python scripts/run_all.py
    python scripts/run_all.py --sites haodf,chunyu
    python scripts/run_all.py --max-urls 50 --dry-run
    python scripts/run_all.py --sequential   # run sites one by one
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from core.engine import RunOrchestrator
from core.config.loader import ConfigLoader
from loguru import logger
from scripts.run_site import SITE_SPIDERS, _import_spider


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run medical data crawls for all or selected sites",
    )
    parser.add_argument(
        "--sites",
        type=str,
        default=None,
        help="Comma-separated list of sites (default: all configured)",
    )
    parser.add_argument(
        "--max-urls", "-n",
        type=int,
        default=None,
        help="Maximum URLs per site (default: unlimited)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse pages but do not write output files",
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
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume each site from its last checkpoint",
    )
    parser.add_argument(
        "--sequential",
        action="store_true",
        help="Run sites sequentially instead of in parallel",
    )
    return parser.parse_args(argv)


async def _run_site(
    site_name: str,
    args: argparse.Namespace,
) -> dict:
    """Run a single site and return result dict."""
    start = time.monotonic()
    try:
        spider_cls = _import_spider(site_name)
        spider = spider_cls()

        site_config = ConfigLoader.load_site(site_name)
        spider.site_config = site_config

        global_config = ConfigLoader.load_global()
        if args.headed:
            global_config.headless = False

        orchestrator = RunOrchestrator(
            spider=spider,
            site_config=site_config,
            global_config=global_config,
            max_urls=args.max_urls,
            resume=args.resume,
            dry_run=args.dry_run,
        )
        state = await orchestrator.run()
        elapsed = time.monotonic() - start
        return {
            "site": site_name,
            "status": state.status,
            "elapsed_seconds": elapsed,
            "urls_discovered": state.urls_discovered,
            "urls_fetched": state.urls_fetched,
            "urls_parsed": state.urls_parsed,
            "urls_failed": state.urls_failed,
            "urls_skipped": state.urls_skipped,
        }
    except KeyboardInterrupt:
        logger.info(f"[{site_name}] Interrupted by user")
        return {"site": site_name, "status": "interrupted", "elapsed_seconds": time.monotonic() - start}
    except Exception as exc:
        logger.error(f"[{site_name}] Failed: {exc}")
        return {"site": site_name, "status": "error", "error": str(exc), "elapsed_seconds": time.monotonic() - start}


async def _main(args: argparse.Namespace) -> int:
    if args.config_dir:
        ConfigLoader.set_config_dir(Path(args.config_dir))

    if args.sites:
        sites = [s.strip() for s in args.sites.split(",")]
        invalid = set(sites) - set(SITE_SPIDERS.keys())
        if invalid:
            logger.error(f"Unknown sites: {invalid}. Available: {list(SITE_SPIDERS.keys())}")
            return 1
    else:
        sites = ConfigLoader.list_sites()

    logger.info(f"Running {len(sites)} site(s): {', '.join(sites)}")

    results = []
    total_start = time.monotonic()

    if args.sequential:
        for site_name in sites:
            logger.info(f"--- [{site_name}] starting ---")
            result = await _run_site(site_name, args)
            results.append(result)
            logger.info(f"--- [{site_name}] {result['status']} in {result['elapsed_seconds']:.0f}s ---")
    else:
        logger.info("Running sites in parallel")
        tasks_map = {
            asyncio.create_task(_run_site(name, args)): name
            for name in sites
        }
        for task in asyncio.as_completed(tasks_map):
            name = tasks_map[task]
            result = await task
            results.append(result)
            logger.info(f"--- [{name}] {result['status']} in {result['elapsed_seconds']:.0f}s ---")

    # Print summary
    total_elapsed = time.monotonic() - total_start
    print("\n" + "=" * 60)
    print(f"{'Site':<14} {'Status':<12} {'Fetched':>8} {'Parsed':>8} {'Failed':>8} {'Time':>8}")
    print("-" * 60)
    for r in results:
        if r["status"] == "error":
            print(f"{r['site']:<14} {'ERROR':<12} {'-':>8} {'-':>8} {'-':>8} {r['elapsed_seconds']:>7.0f}s")
            print(f"  Error: {r.get('error', 'unknown')}")
        elif r["status"] == "interrupted":
            print(f"{r['site']:<14} {'INTERRUPTED':<12}")
        else:
            print(
                f"{r['site']:<14} {r['status']:<12} "
                f"{r.get('urls_fetched', 0):>8} {r.get('urls_parsed', 0):>8} "
                f"{r.get('urls_failed', 0):>8} {r['elapsed_seconds']:>7.0f}s"
            )
    print("-" * 60)
    total_fetched = sum(r.get("urls_fetched", 0) for r in results)
    total_parsed = sum(r.get("urls_parsed", 0) for r in results)
    total_failed = sum(r.get("urls_failed", 0) for r in results)
    print(f"{'TOTAL':<14} {'':12} {total_fetched:>8} {total_parsed:>8} {total_failed:>8} {total_elapsed:>7.0f}s")
    print("=" * 60)

    errors = sum(1 for r in results if r["status"] == "error")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    return asyncio.run(_main(args))


if __name__ == "__main__":
    sys.exit(main())
