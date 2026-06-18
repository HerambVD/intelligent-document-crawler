"""Content extraction and cleaning.

Turns raw HTML into a clean title and main-body text. The extraction is
deliberately *generic* — it works on any site by removing chrome
(nav/footer/scripts), preferring semantic containers (``<main>``/``<article>``),
and falling back to the largest text-dense block. This keeps the crawler
domain-agnostic, as a production tool should be.

Optional, site-aware structured extraction (e.g. a book's price/rating) is
layered on via the Strategy pattern (:class:`SiteStrategy`) so we can enrich
known sites without coupling the core engine to any one of them. Unknown sites
degrade gracefully to the generic path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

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


class SiteStrategy(Protocol):
    """Pluggable, site-aware enrichment.

    A strategy declares which hosts it handles and may contribute extra tags
    and structured fields. Strategies are optional: the generic parser works
    without any. This is the Strategy pattern — it lets us add support for new
    sites without touching the core extractor.
    """

    def handles(self, url: str) -> bool:
        """Return True if this strategy applies to the given URL."""
        ...

    def enrich(self, soup: BeautifulSoup, url: str) -> tuple[list[str], dict[str, Any]]:
        """Return ``(tags, extra)`` extracted from the page, or empties."""
        ...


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


class BooksToScrapeStrategy:
    """Site-aware enrichment for books.toscrape.com product pages.

    Demonstrates how a known site contributes structured fields (price, stock
    availability, rating, category) that make documents far more useful for
    filtering and ranking — without the generic engine knowing about books.
    """

    _HOST = "books.toscrape.com"
    _RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

    def handles(self, url: str) -> bool:
        return urlparse(url).netloc.endswith(self._HOST)

    def enrich(self, soup: BeautifulSoup, url: str) -> tuple[list[str], dict[str, Any]]:
        extra: dict[str, Any] = {}
        tags: list[str] = []

        price = soup.select_one("p.price_color")
        if price:
            extra["price"] = price.get_text(strip=True)

        availability = soup.select_one("p.availability, p.instock.availability")
        if availability:
            extra["availability"] = _WHITESPACE_RE.sub(
                " ", availability.get_text(strip=True)
            )

        rating = soup.select_one("p.star-rating")
        if rating:
            for word, value in self._RATING_WORDS.items():
                if word in rating.get("class", []):
                    extra["rating"] = value
                    break

        # Category comes from the breadcrumb (3rd item: Home > Books > Category).
        breadcrumb = soup.select("ul.breadcrumb li a")
        if len(breadcrumb) >= 3:
            category = breadcrumb[2].get_text(strip=True)
            extra["category"] = category
            tags.append(category)

        return tags, extra