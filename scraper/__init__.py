"""Intelligent document crawler.

A small, production-minded scraping pipeline that crawls a single public
website, extracts and cleans the main content, enriches each page with
metadata and quality signals, and writes AI-ready documents as JSONL.

Modules are separated by responsibility:
    fetcher      - HTTP fetching with timeouts, retries, error handling
    crawler      - BFS link discovery, URL filtering, throttling
    parser       - title + main-body extraction and text cleaning
    transformer  - metadata enrichment and quality signals
    schema       - the AI document object definition
    cli          - command-line entry point
"""

__version__ = "0.1.0"