"""Intelligent document crawler.

A small, production-minded scraping pipeline that crawls a single public
website, extracts and cleans the main content, enriches each page with
metadata and quality signals, and writes AI-ready documents as JSONL.

The package is organized by layer:
    config/   - runtime settings (env/.env/CLI) and logging setup
    core/     - domain model (schema) and contracts (interfaces/protocols)
    stages/   - pipeline stages: fetcher, url_filter, crawler, parser,
                strategies, transformer, jsonl_sink
    pipeline/ - orchestration: the Pipeline and the factory that builds it
    cli       - command-line entry point (thin adapter over the factory)
"""

__version__ = "0.3.0"
