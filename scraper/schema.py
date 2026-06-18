"""The AI document object — the single source of truth for our output schema.

Every page that survives crawling and extraction is transformed into an
``AIDocument``. This object is intentionally rich in *quality signals*
(length, language, content type, reading time, etc.) because the downstream
consumer is an AI system (search, RAG, fine-tuning), not a human reader.
Those signals are the levers a retrieval or training pipeline uses to filter
and rank documents later.

Keeping the schema in one dataclass means the transformer (producer), the
writer (serializer), and ``schema.json`` (documentation) all agree on one
shape.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class QualitySignals:
    """Signals that help downstream systems filter and rank a document.

    These are deliberately cheap to compute but high-value for AI workflows:
    they let a pipeline drop thin/boilerplate pages, prefer content-rich ones,
    and route documents differently by type.
    """

    has_title: bool
    word_count: int
    char_count: int
    estimated_reading_time_min: float
    is_mostly_code: bool


@dataclass(frozen=True)
class AIDocument:
    """An AI-ready document produced from a single crawled page.

    Attributes:
        id: Stable identifier derived from the canonical URL (sha256). Lets
            consumers and re-runs reference a page deterministically.
        url: Canonical URL the document was fetched from.
        source_domain: Host of the URL — useful for cross-source dedup/filtering.
        title: Extracted page title (best-effort).
        body_text: Cleaned main-content text (no nav/footer/scripts/HTML).
        content_type: Coarse page classification (e.g. ``article``,
            ``doc_page``, ``product_page``) used to route documents downstream.
        language: Best-effort ISO-639-1 language code (heuristic).
        tags: Topical tags extracted from the page where available.
        content_hash: sha256 of ``body_text``. Drives idempotent re-runs and
            cross-source dedup — identical content hashes are duplicates.
        fetched_at: UTC ISO-8601 timestamp of when the page was fetched.
        quality_signals: See :class:`QualitySignals`.
        extra: Optional site-specific structured fields (e.g. price, rating)
            that don't belong in the generic schema but add value when present.
    """

    id: str
    url: str
    source_domain: str
    title: str
    body_text: str
    content_type: str
    language: str
    tags: list[str]
    content_hash: str
    fetched_at: str
    quality_signals: QualitySignals
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict suitable for ``json.dumps``."""
        return asdict(self)