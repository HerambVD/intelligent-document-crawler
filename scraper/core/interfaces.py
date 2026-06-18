"""Abstractions (Protocols) that decouple the pipeline from concrete stages.

Defining these as :class:`typing.Protocol` types lets the orchestrator and the
factory depend on *roles* — "something that fetches", "something that persists"
— rather than specific classes. Swapping the JSONL sink for an S3/database sink,
or adding a new site strategy, means implementing a protocol; no caller changes.

This is the Dependency Inversion principle made concrete, and it's what makes
the README's "swap the sink in production" claim real rather than aspirational.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from scraper.core.schema import AIDocument


@runtime_checkable
class FetchResultLike(Protocol):
    """Minimal shape the crawler needs from a fetch result."""

    url: str
    ok: bool
    html: Any  # Optional[str]
    error: Any  # Optional[str]


@runtime_checkable
class Fetcher(Protocol):
    """Retrieves a URL and returns a fetch result (never raises for HTTP errors)."""

    def fetch(self, url: str) -> FetchResultLike: ...

    def close(self) -> None: ...


@runtime_checkable
class SiteStrategy(Protocol):
    """Pluggable, site-aware enrichment (Strategy pattern).

    A strategy declares which URLs it handles and may contribute topical tags
    and structured ``extra`` fields. Strategies are optional; unknown sites fall
    back to generic extraction.
    """

    def handles(self, url: str) -> bool: ...

    def enrich(self, soup: Any, url: str) -> tuple[list[str], dict[str, Any]]: ...


@runtime_checkable
class DocumentSink(Protocol):
    """A destination that persists AI documents."""

    def write(self, document: AIDocument) -> bool:
        """Persist a document; return True if written, False if skipped."""
        ...

    def close(self) -> None:
        """Flush and release resources."""
        ...
