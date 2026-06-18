"""Pipeline orchestration — wiring the stages into one flow.

This is the seam that connects crawler -> parser -> transformer -> sink. Keeping
the wiring in one place (rather than in the CLI) means the pipeline can be
driven programmatically or from tests, and each stage stays independently
replaceable.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from scraper.core.interfaces import DocumentSink
from scraper.stages.crawler import Crawler
from scraper.stages.parser import Parser
from scraper.stages.transformer import Transformer

logger = logging.getLogger(__name__)


@dataclass
class RunStats:
    """Summary of a pipeline run, returned for reporting and tests."""

    pages_crawled: int = 0
    documents_written: int = 0
    documents_skipped: int = 0
    errors: int = 0


class Pipeline:
    """Orchestrates crawling, parsing, transforming, and writing.

    Args:
        crawler: Configured crawler that yields fetched pages.
        parser: Extracts and cleans content from each page.
        transformer: Enriches parsed content into AI documents.
        sink: Destination that persists documents idempotently.
    """

    def __init__(
        self,
        crawler: Crawler,
        parser: Parser,
        transformer: Transformer,
        sink: DocumentSink,
    ) -> None:
        self.crawler = crawler
        self.parser = parser
        self.transformer = transformer
        self.sink = sink

    def run(self, seed_url: str) -> RunStats:
        """Execute the full pipeline starting from ``seed_url``.

        Each page is processed independently and wrapped in a try/except so a
        single malformed page is logged and skipped without aborting the run.

        Args:
            seed_url: The starting URL for the crawl.

        Returns:
            A :class:`RunStats` summarizing the run.
        """
        stats = RunStats()

        for page in self.crawler.crawl(seed_url):
            stats.pages_crawled += 1
            try:
                parsed = self.parser.parse(page.html, page.url)

                # Drop empty/near-empty pages: they add noise to an AI corpus.
                if not parsed.body_text:
                    logger.info("no extractable content, skipping %s", page.url)
                    stats.documents_skipped += 1
                    continue

                document = self.transformer.transform(parsed, page.url)
                if self.sink.write(document):
                    stats.documents_written += 1
                else:
                    stats.documents_skipped += 1
            except Exception:  # noqa: BLE001 - resilience: never crash the run
                logger.exception("failed to process %s", page.url)
                stats.errors += 1

        self.sink.close()
        logger.info(
            "run finished: crawled=%d written=%d skipped=%d errors=%d",
            stats.pages_crawled, stats.documents_written,
            stats.documents_skipped, stats.errors,
        )

        # An empty collection usually signals a misconfiguration (e.g. an
        # include-pattern that matches nothing, or an unreachable seed) rather
        # than success — surface it instead of exiting quietly.
        if stats.documents_written == 0:
            logger.warning(
                "no documents written — check the start URL, include-pattern, "
                "and that the seed is reachable"
            )

        return stats
