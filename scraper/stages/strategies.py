"""Site-aware enrichment strategies (Strategy pattern + a small registry).

Each strategy knows how to pull structured fields (price, rating, category, …)
from a specific site's markup. The :func:`default_strategies` registry is the
one place new sites are wired in — adding support for another site means writing
a strategy class and appending it here; no parser or pipeline code changes.

Strategies implement :class:`scraper.core.interfaces.SiteStrategy`.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from scraper.core.interfaces import SiteStrategy

_WHITESPACE_RE = re.compile(r"\s+")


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


def default_strategies() -> list[SiteStrategy]:
    """Return the built-in site strategies, in priority order.

    The single place to register new site-aware extractors.
    """
    return [BooksToScrapeStrategy()]
