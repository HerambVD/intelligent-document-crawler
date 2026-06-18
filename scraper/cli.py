"""Command-line entry point for the scraper.

Exposes the ``scrape-site`` command (see ``pyproject.toml``). The CLI is a thin
adapter: it parses arguments, resolves configuration (defaults < env/.env < CLI
flags), configures logging, builds the pipeline from its component stages, and
runs it. All real logic lives in the stage modules.

Example:
    scrape-site --start-url https://books.toscrape.com \\
        --max-pages 50 --max-depth 3 --output output/documents.jsonl
"""

from __future__ import annotations

import argparse
import logging
import sys

from scraper.config.logging import setup_logging
from scraper.config.settings import Settings
from scraper.pipeline.factory import build_pipeline

logger = logging.getLogger(__name__)


def build_arg_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser.

    Flag defaults are ``None`` so that *unset* flags don't override values from
    the environment; only explicitly-provided flags take precedence.
    """
    parser = argparse.ArgumentParser(
        prog="scrape-site",
        description="Crawl a website and emit AI-ready documents as JSONL.",
    )
    parser.add_argument("--start-url",
                        help="Seed URL to start crawling from.")
    parser.add_argument("--max-pages", type=int,
                        help="Maximum number of pages to fetch.")
    parser.add_argument("--max-depth", type=int,
                        help="Maximum link depth from the seed.")
    parser.add_argument("--output",
                        help="Output JSONL path.")
    parser.add_argument("--delay", type=float,
                        help="Delay in seconds between requests.")
    parser.add_argument("--include-pattern",
                        help="Optional regex; only crawl paths matching it.")
    parser.add_argument("--timeout", type=float,
                        help="Per-request timeout in seconds.")
    parser.add_argument("--log-level",
                        help="Logging level (DEBUG, INFO, ...).")
    parser.add_argument("--log-file",
                        help="Optional path to also write logs to a file.")
    return parser


def resolve_settings(argv: list[str] | None) -> Settings:
    """Resolve final settings from defaults, environment, and CLI flags."""
    args = build_arg_parser().parse_args(argv)
    return Settings.from_env().merged_with_cli(
        start_url=args.start_url,
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        output=args.output,
        delay=args.delay,
        include_pattern=args.include_pattern,
        timeout=args.timeout,
        log_level=args.log_level,
        log_file=args.log_file,
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    settings = resolve_settings(argv)
    setup_logging(level=settings.log_level, log_file=settings.log_file)

    if not settings.start_url:
        logger.error("no start URL provided (set --start-url or SCRAPER_START_URL)")
        return 2

    logger.info("environment=%s starting crawl of %s",
                settings.environment, settings.start_url)

    # The factory wires every stage from settings; the CLI stays a thin adapter.
    pipeline, fetcher = build_pipeline(settings)
    try:
        stats = pipeline.run(settings.start_url)
    finally:
        fetcher.close()  # CLI owns the fetcher's HTTP session lifetime.

    print(
        f"Done. crawled={stats.pages_crawled} written={stats.documents_written} "
        f"skipped={stats.documents_skipped} errors={stats.errors} "
        f"-> {settings.output}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
