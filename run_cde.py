#!/usr/bin/env python
"""Entry point for the CDE patent crawler."""

import argparse
import asyncio
import sys
from pathlib import Path

from loguru import logger

from cde.config import CrawlConfig
from cde.crawler import CdePatentCrawler
from cde.database import PatentDatabase
from cde.exporter import export_all


def setup_logger(log_file: Path | None = None):
    """Configure loguru logger."""
    logger.remove()
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
        level="INFO",
    )
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
            level="DEBUG",
            rotation="50 MB",
            retention="7 days",
        )


async def run_crawl(args):
    """Run the crawl operation."""
    config = CrawlConfig(
        headless=args.headless,
        page_delay=args.delay,
        output_dir=Path(args.output),
        start_page=args.start_page,
        max_pages=args.max_pages,
    )
    db = PatentDatabase(config.db_path)
    crawler = CdePatentCrawler(config, db)

    try:
        await crawler.run()
    except KeyboardInterrupt:
        logger.info("Crawl interrupted by user. Progress saved.")
    except Exception:
        logger.exception("Crawl failed")
        raise


async def run_resume(args):
    """Resume detail fetching for pending records."""
    config = CrawlConfig(
        headless=args.headless,
        output_dir=Path(args.output),
    )
    db = PatentDatabase(config.db_path)
    crawler = CdePatentCrawler(config, db)

    try:
        await crawler.resume_details(batch_size=args.batch_size)
    except KeyboardInterrupt:
        logger.info("Resume interrupted by user. Progress saved.")
    except Exception:
        logger.exception("Resume failed")
        raise


def run_export(args):
    """Export data from database to various formats."""
    db_path = Path(args.db_path) if args.db_path else CrawlConfig().db_path
    db = PatentDatabase(db_path)
    output_dir = Path(args.output)
    export_all(db, output_dir)


def run_status(args):
    """Show crawl status."""
    db_path = Path(args.db_path) if args.db_path else CrawlConfig().db_path
    db = PatentDatabase(db_path)
    checkpoint = db.get_checkpoint()
    total = db.get_record_count()
    with_detail = db.get_detail_count()

    print("=" * 50)
    print("CDE Patent Crawler Status")
    print("=" * 50)
    print(f"  Current page:    {checkpoint.get('current_page', 'N/A')}")
    print(f"  Total pages:     {checkpoint.get('total_pages', 'N/A')}")
    print(f"  Total records:   {total}")
    print(f"  With details:    {with_detail}")
    print(f"  Without details: {total - with_detail}")
    print(f"  Status:          {checkpoint.get('status', 'N/A')}")
    print(f"  Last updated:    {checkpoint.get('updated_at', 'N/A')}")
    print("=" * 50)


def main():
    parser = argparse.ArgumentParser(
        description="CDE Patent Data Crawler - 中国上市药品专利信息登记平台爬虫",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_cde.py crawl                    # Start crawling
  python run_cde.py crawl --headless          # Run in headless mode
  python run_cde.py crawl --start-page 100    # Resume from page 100
  python run_cde.py crawl --max-pages 10      # Crawl only 10 pages
  python run_cde.py resume                    # Resume detail fetching
  python run_cde.py resume --batch-size 100   # Resume with larger batch
  python run_cde.py export                    # Export all data
  python run_cde.py status                    # Show crawl status
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Crawl command
    crawl_parser = subparsers.add_parser("crawl", help="Start crawling")
    crawl_parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    crawl_parser.add_argument("--delay", type=float, default=3.0, help="Delay between pages (seconds)")
    crawl_parser.add_argument("--output", default="outputs", help="Output directory")
    crawl_parser.add_argument("--start-page", type=int, default=0, help="Override start page")
    crawl_parser.add_argument("--max-pages", type=int, default=0, help="Maximum pages to crawl (0=all)")

    # Resume command
    resume_parser = subparsers.add_parser("resume", help="Resume detail fetching")
    resume_parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    resume_parser.add_argument("--output", default="outputs", help="Output directory")
    resume_parser.add_argument("--batch-size", type=int, default=50, help="Batch size for resume")

    # Export command
    export_parser = subparsers.add_parser("export", help="Export data from database")
    export_parser.add_argument("--db-path", default="", help="Database path")
    export_parser.add_argument("--output", default="outputs", help="Output directory")

    # Status command
    status_parser = subparsers.add_parser("status", help="Show crawl status")
    status_parser.add_argument("--db-path", default="", help="Database path")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    setup_logger(Path(args.output) / "crawl.log")

    if args.command == "crawl":
        asyncio.run(run_crawl(args))
    elif args.command == "resume":
        asyncio.run(run_resume(args))
    elif args.command == "export":
        run_export(args)
    elif args.command == "status":
        run_status(args)


if __name__ == "__main__":
    main()
