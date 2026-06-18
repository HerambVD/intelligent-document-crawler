"""Command-line entry point for the scraper.

Exposes the ``scrape-site`` command (see ``pyproject.toml``). The CLI is a thin
adapter: it parses arguments, configures logging, builds the pipeline from its
component stages, and runs it. All real logic lives in the stage modules.

Example:
    scrape-site --start-url https://books.toscrape.com \\
        --max-pages 50 --max-depth 3 --output output/documents.jsonl
"""

from __future__ import annotations

import argparse
import logging
import sys

from scraper.crawler import Crawler
from scraper.fetcher import Fetcher
from scraper.parser import BooksToScrapeStrategy, Parser
from scraper.pipeline import Pipeline
from scraper.transformer import Transformer
from scraper.writer import JsonlSink


def build_arg_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="scrape-site",
        description="Crawl a website and emit AI-ready documents as JSONL.",
    )
    parser.add_argument("--start-url", required=True,
                        help="Seed URL to start crawling from.")
    parser.add_argument("--max-pages", type=int, default=100,
                        help="Maximum number of pages to fetch (default: 100).")
    parser.add_argument("--max-depth", type=int, default=3,
                        help="Maximum link depth from the seed (default: 3).")
    parser.add_argument("--output", default="output/documents.jsonl",
                        help="Output JSONL path (default: output/documents.jsonl).")
    parser.add_argument("--delay", type=float, default=0.5,
                        help="Delay in seconds between requests (default: 0.5).")
    parser.add_argument("--include-pattern", default=None,
                        help="Optional regex; only crawl paths matching it.")
    parser.add_argument("--timeout", type=float, default=10.0,
                        help="Per-request timeout in seconds (default: 10).")
    parser.add_argument("--log-level", default="INFO",
                        help="Logging level (default: INFO).")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    args = build_arg_parser().parse_args(argv)

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # Assemble the pipeline from its stages. Site strategies are pluggable;
    # unknown sites simply fall back to generic extraction.
    fetcher = Fetcher(timeout=args.timeout)
    crawler = Crawler(
        fetcher=fetcher,
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        delay=args.delay,
        include_pattern=args.include_pattern,
    )
    parser = Parser(strategies=[BooksToScrapeStrategy()])
    transformer = Transformer()
    sink = JsonlSink(args.output)

    pipeline = Pipeline(crawler, parser, transformer, sink)
    try:
        stats = pipeline.run(args.start_url)
    finally:
        fetcher.close()

    print(
        f"Done. crawled={stats.pages_crawled} written={stats.documents_written} "
        f"skipped={stats.documents_skipped} errors={stats.errors} -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())