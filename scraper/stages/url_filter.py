"""URL utilities: normalization and crawl-worthiness filtering.

Kept separate from the crawler because these are pure, branch-heavy functions
that benefit from focused unit tests. Correct normalization is what prevents
``/page`` and ``/page/`` (or ``?utm=...`` variants) from being crawled twice.
"""

from __future__ import annotations

import re
from urllib.parse import urldefrag, urljoin, urlparse, urlunparse

# URL path fragments that signal a non-content page we should skip (login,
# search results, carts, etc.). Matched case-insensitively against the path.
_SKIP_PATTERNS = re.compile(
    r"/(login|logout|signin|signup|register|search|cart|checkout|account)\b",
    re.IGNORECASE,
)

# Non-HTML asset extensions we never want to enqueue.
_ASSET_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".css", ".js",
    ".zip", ".gz", ".mp4", ".mp3", ".ico", ".woff", ".woff2",
)


def normalize(url: str, base: str | None = None) -> str:
    """Return a canonical form of ``url``.

    Resolves relative URLs against ``base``, drops fragments, lowercases the
    scheme and host, and removes a trailing slash from non-root paths so that
    equivalent URLs collapse to one key.

    Args:
        url: The URL to normalize (may be relative if ``base`` is given).
        base: Optional base URL for resolving relative links.

    Returns:
        The canonical absolute URL.
    """
    if base:
        url = urljoin(base, url)

    url, _ = urldefrag(url)  # strip "#fragment"
    parts = urlparse(url)

    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    return urlunparse((scheme, netloc, path, parts.params, parts.query, ""))


def same_domain(url: str, seed: str) -> bool:
    """Return True if ``url`` is on the same host as ``seed``."""
    return urlparse(url).netloc.lower() == urlparse(seed).netloc.lower()


def is_crawlable(url: str, include_pattern: str | None = None) -> bool:
    """Decide whether a URL is worth fetching.

    Filters out non-http(s) schemes, asset files, and obvious non-content
    pages. When ``include_pattern`` is given, only URLs whose path matches it
    are kept (e.g. ``/catalogue/`` to restrict a crawl).

    Args:
        url: Canonical URL to test.
        include_pattern: Optional regex; if set, the path must match it.

    Returns:
        True if the URL should be crawled.
    """
    parts = urlparse(url)

    if parts.scheme not in ("http", "https"):
        return False

    path_lower = parts.path.lower()
    if path_lower.endswith(_ASSET_EXTENSIONS):
        return False

    if _SKIP_PATTERNS.search(parts.path):
        return False

    if include_pattern and not re.search(include_pattern, parts.path):
        return False

    return True
