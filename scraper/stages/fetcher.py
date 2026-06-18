"""HTTP fetching with timeouts, retries, and graceful error handling.

The fetcher's single responsibility is turning a URL into raw HTML (or a
clear failure). It knows nothing about crawling strategy or parsing — it just
performs polite, resilient HTTP GETs. Keeping network concerns isolated here
means a flaky page produces a handled :class:`FetchResult`, never an
exception that crashes the whole run.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

import requests
from requests import Response

logger = logging.getLogger(__name__)

# A descriptive User-Agent is good crawling etiquette: it tells site owners
# who is making requests and how to reach the project.
DEFAULT_USER_AGENT = (
    "intelligent-document-crawler/0.2 "
    "(+https://github.com/HerambVD/intelligent-document-crawler)"
)


@dataclass(frozen=True)
class FetchResult:
    """Outcome of a single fetch attempt.

    Exactly one of ``html`` / ``error`` is meaningful depending on ``ok``.

    Attributes:
        url: The URL that was requested.
        ok: True if the page was fetched successfully with HTML content.
        status_code: HTTP status code, when a response was received.
        html: Response body text, present only when ``ok`` is True.
        content_type: Value of the response ``Content-Type`` header.
        error: Human-readable reason for failure, when ``ok`` is False.
    """

    url: str
    ok: bool
    status_code: Optional[int] = None
    html: Optional[str] = None
    content_type: Optional[str] = None
    error: Optional[str] = None


class Fetcher:
    """Resilient HTTP client for fetching pages.

    Uses a single :class:`requests.Session` to reuse connections. Retries
    transient failures (timeouts, connection errors, 5xx) with a simple linear
    backoff, and treats 4xx as non-retryable client errors.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        max_retries: int = 2,
        backoff: float = 1.0,
        user_agent: str = DEFAULT_USER_AGENT,
    ) -> None:
        """Initialize the fetcher.

        Args:
            timeout: Per-request timeout in seconds.
            max_retries: Number of additional attempts after the first failure.
            backoff: Base seconds to wait between retries (multiplied by attempt).
            user_agent: User-Agent header sent with every request.
        """
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})

    def fetch(self, url: str) -> FetchResult:
        """Fetch a single URL, returning a result rather than raising.

        Retries transient errors; returns a failed :class:`FetchResult` once
        retries are exhausted or on a non-retryable client error. Non-HTML
        responses are reported as failures so the pipeline only keeps pages.

        Args:
            url: Absolute URL to fetch.

        Returns:
            A :class:`FetchResult` describing success or the failure reason.
        """
        last_error: Optional[str] = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.get(url, timeout=self.timeout)
            except requests.Timeout:
                last_error = "timeout"
            except requests.RequestException as exc:
                last_error = f"request error: {exc}"
            else:
                result = self._evaluate(url, response)
                # Retry only on server errors; client errors are terminal.
                if result.ok or (result.status_code and result.status_code < 500):
                    return result
                last_error = f"server error: {result.status_code}"

            if attempt < self.max_retries:
                wait = self.backoff * (attempt + 1)
                logger.warning(
                    "fetch failed (%s) for %s; retrying in %.1fs (attempt %d/%d)",
                    last_error, url, wait, attempt + 1, self.max_retries,
                )
                time.sleep(wait)

        logger.error("giving up on %s after %d attempts: %s",
                     url, self.max_retries + 1, last_error)
        return FetchResult(url=url, ok=False, error=last_error)

    def _evaluate(self, url: str, response: Response) -> FetchResult:
        """Turn a raw HTTP response into a :class:`FetchResult`."""
        content_type = response.headers.get("Content-Type", "")

        if response.status_code >= 400:
            return FetchResult(
                url=url,
                ok=False,
                status_code=response.status_code,
                content_type=content_type,
                error=f"http {response.status_code}",
            )

        # We only keep HTML pages; skip PDFs, images, JSON endpoints, etc.
        if "html" not in content_type.lower():
            return FetchResult(
                url=url,
                ok=False,
                status_code=response.status_code,
                content_type=content_type,
                error=f"non-html content type: {content_type or 'unknown'}",
            )

        # When the server omits a charset, requests defaults to latin-1, which
        # mangles UTF-8 pages (e.g. "£" -> "Â£"). Fall back to the encoding
        # sniffed from the content so text comes through correctly.
        if "charset" not in content_type.lower():
            response.encoding = response.apparent_encoding or response.encoding

        return FetchResult(
            url=url,
            ok=True,
            status_code=response.status_code,
            html=response.text,
            content_type=content_type,
        )

    def close(self) -> None:
        """Release the underlying HTTP session."""
        self.session.close()