"""Breadth-first crawler: link discovery, filtering, and throttling.

The crawler owns *traversal* only — deciding which URLs to visit, in what
order, and how politely. It delegates fetching to :class:`~scraper.fetcher.Fetcher`
and link extraction to BeautifulSoup, and yields raw pages for the rest of the
pipeline to parse and transform.

A BFS frontier (a FIFO queue) plus a ``visited`` set gives us natural
deduplication and depth control for free.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass
from typing import Iterator, Optional

from bs4 import BeautifulSoup

from scraper.config.settings import (
    DEFAULT_DELAY,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_PAGES,
)
from scraper.core.interfaces import Fetcher
from scraper.stages.url_filter import is_crawlable, normalize, same_domain

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CrawledPage:
    """A successfully fetched page handed off to the parsing stage."""

    url: str
    html: str
    depth: int


class Crawler:
    """Breadth-first, single-domain crawler with throttling.

    Args:
        fetcher: The HTTP client used to retrieve pages.
        max_pages: Upper bound on pages fetched (hard stop).
        max_depth: Maximum link depth from the seed URL.
        delay: Seconds to sleep between requests (polite throttling).
        include_pattern: Optional regex; only matching paths are crawled.
    """

    def __init__(
        self,
        fetcher: Fetcher,
        max_pages: int = DEFAULT_MAX_PAGES,
        max_depth: int = DEFAULT_MAX_DEPTH,
        delay: float = DEFAULT_DELAY,
        include_pattern: Optional[str] = None,
    ) -> None:
        self.fetcher = fetcher
        self.max_pages = max_pages
        self.max_depth = max_depth
        self.delay = delay
        self.include_pattern = include_pattern

    def crawl(self, seed_url: str) -> Iterator[CrawledPage]:
        """Crawl outward from ``seed_url``, yielding fetched pages.

        Pages are yielded lazily as they're fetched so the caller can process
        and write them incrementally rather than buffering the whole crawl.

        Args:
            seed_url: The starting URL; defines the domain boundary.

        Yields:
            :class:`CrawledPage` for each successfully fetched page.
        """
        seed = normalize(seed_url)
        frontier: deque[tuple[str, int]] = deque([(seed, 0)])
        visited: set[str] = {seed}
        fetched = 0

        while frontier and fetched < self.max_pages:
            url, depth = frontier.popleft()

            result = self.fetcher.fetch(url)
            if not result.ok or result.html is None:
                # Resilience: a bad page is logged and skipped, never fatal.
                logger.info("skipping %s (%s)", url, result.error)
                continue

            fetched += 1
            logger.info("[%d/%d] depth=%d %s",
                        fetched, self.max_pages, depth, url)
            yield CrawledPage(url=url, html=result.html, depth=depth)

            # Discover children only if we have depth budget left.
            if depth < self.max_depth:
                for link in self._extract_links(result.html, url):
                    if link not in visited and same_domain(link, seed) \
                            and is_crawlable(link, self.include_pattern):
                        visited.add(link)
                        frontier.append((link, depth + 1))

            # Throttle between requests to be a polite crawler.
            if self.delay:
                time.sleep(self.delay)

        logger.info("crawl complete: %d pages fetched", fetched)

    def _extract_links(self, html: str, base_url: str) -> Iterator[str]:
        """Yield normalized absolute URLs from anchor tags in ``html``."""
        soup = BeautifulSoup(html, "lxml")
        for anchor in soup.find_all("a", href=True):
            yield normalize(anchor["href"], base=base_url)
