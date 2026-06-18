"""Content extraction and cleaning.

Turns raw HTML into a clean title and main-body text. The extraction is
deliberately *generic* — it works on any site by removing chrome
(nav/footer/scripts), preferring semantic containers (``<main>``/``<article>``),
and falling back to the largest text-dense block. This keeps the crawler
domain-agnostic, as a production tool should be.

Optional, site-aware structured extraction (e.g. a book's price/rating) is
layered on via the Strategy pattern (:class:`~scraper.core.interfaces.SiteStrategy`,
implemented in :mod:`scraper.stages.strategies`) so we can enrich known sites
without coupling the core engine to any one of them. Unknown sites degrade
gracefully to the generic path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from bs4 import BeautifulSoup, Tag

from scraper.core.interfaces import SiteStrategy

# Structural elements that are never main content. Removed before extraction.
_BOILERPLATE_TAGS = ("script", "style", "nav", "footer", "header", "aside",
                     "form", "noscript")

_WHITESPACE_RE = re.compile(r"\s+")


@dataclass
class ParsedContent:
    """Result of parsing a page.

    Attributes:
        title: Best-effort page title.
        body_text: Cleaned main-content text.
        tags: Topical tags discovered on the page, if any.
        extra: Site-specific structured fields contributed by a strategy.
    """

    title: str
    body_text: str
    tags: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


class Parser:
    """Extracts and cleans content from HTML.

    Args:
        strategies: Optional site-aware strategies tried in order. The first
            whose :meth:`SiteStrategy.handles` returns True is used for
            enrichment.
    """

    def __init__(self, strategies: Optional[list[SiteStrategy]] = None) -> None:
        self.strategies = strategies or []

    def parse(self, html: str, url: str) -> ParsedContent:
        """Parse HTML into a clean :class:`ParsedContent`.

        Args:
            html: Raw HTML of the page.
            url: The page URL (used by site strategies and for context).

        Returns:
            Parsed title, cleaned body text, tags, and any extra fields.
        """
        soup = BeautifulSoup(html, "lxml")

        title = self._extract_title(soup)

        # Strategy enrichment runs on the full soup *before* we strip chrome,
        # so site-specific markup (e.g. a price block in a sidebar) is still
        # available.
        tags, extra = self._apply_strategies(soup, url)

        body_text = self._extract_body_text(soup)

        return ParsedContent(title=title, body_text=body_text, tags=tags, extra=extra)

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Prefer the first ``<h1>``, fall back to ``<title>``."""
        h1 = soup.find("h1")
        if h1 and h1.get_text(strip=True):
            return h1.get_text(strip=True)
        if soup.title and soup.title.string:
            return soup.title.string.strip()
        return ""

    def _extract_body_text(self, soup: BeautifulSoup) -> str:
        """Extract and clean the main-content text.

        Strategy: remove boilerplate tags, pick the best content root
        (semantic container > largest text block > whole body), then clean.
        """
        for tag_name in _BOILERPLATE_TAGS:
            for element in soup.find_all(tag_name):
                element.decompose()

        root = self._select_content_root(soup)
        raw_text = root.get_text(separator=" ") if root else ""
        return self._clean_text(raw_text)

    def _select_content_root(self, soup: BeautifulSoup) -> Optional[Tag]:
        """Choose the element most likely to hold the main content.

        Strategy, in priority order:
          1. ``<main>`` — an unambiguous "main content" landmark.
          2. A *single* ``<article>`` — a genuine article page. Multiple
             ``<article>`` tags usually mean a listing of cards (one per item),
             which is not the main content, so we skip that case.
          3. The text-densest ``<div>``, but only if it captures most of the
             page's text. Listing pages nest content across many small divs, so
             a single "densest" div can be a tiny fragment; when it is, we fall
             back to the whole ``<body>`` rather than emit a near-empty document.
        """
        main = soup.find("main")
        if main:
            return main

        articles = soup.find_all("article")
        if len(articles) == 1:
            return articles[0]

        body = soup.body or soup
        body_len = len(body.get_text(strip=True))

        divs = soup.find_all("div")
        if divs:
            densest = max(divs, key=lambda d: len(d.get_text(strip=True)))
            densest_len = len(densest.get_text(strip=True))
            # Trust the div only if it holds a meaningful share of page text;
            # otherwise the page's content is spread out — use the whole body.
            if densest_len and densest_len >= 0.5 * body_len:
                return densest

        return body

    def _clean_text(self, text: str) -> str:
        """Normalize whitespace into clean, single-spaced prose."""
        # Collapse all runs of whitespace (incl. newlines/tabs) to single spaces.
        return _WHITESPACE_RE.sub(" ", text).strip()

    def _apply_strategies(
        self, soup: BeautifulSoup, url: str
    ) -> tuple[list[str], dict[str, Any]]:
        """Run the first matching site strategy, if any."""
        for strategy in self.strategies:
            if strategy.handles(url):
                return strategy.enrich(soup, url)
        return [], {}
