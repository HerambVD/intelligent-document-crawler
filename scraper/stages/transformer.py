"""Metadata enrichment — turning cleaned content into an AI document object.

This stage computes the *quality signals* that make a document useful to an AI
workflow: length, language, content type, reading time, and a content hash for
deduplication. Each function here is pure (inputs in, value out) so the logic
is trivially unit-testable, which is exactly what the bonus tests target.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from scraper.core.schema import AIDocument, QualitySignals
from scraper.stages.parser import ParsedContent

# Words an average adult reads per minute — used for reading-time estimates.
_WORDS_PER_MINUTE = 200

# A small stop-word set for an English-vs-other language heuristic. We avoid a
# heavy language-detection dependency; presence of common English function
# words is a cheap, good-enough signal for this assignment.
_ENGLISH_STOPWORDS = {
    "the", "and", "is", "in", "to", "of", "a", "that", "it", "for",
    "on", "with", "as", "are", "was", "this", "be", "by", "an",
}

# Heuristic markers that text is mostly source code.
_CODE_MARKERS = re.compile(r"[{}();=<>]|def |class |import |function ")

_WORD_RE = re.compile(r"\b\w+\b")


def content_hash(text: str) -> str:
    """Return a stable sha256 hex digest of ``text``.

    Used both as the document's content fingerprint (for cross-source dedup)
    and to detect whether a page changed between crawls.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def url_id(url: str) -> str:
    """Return a deterministic id for a URL (sha256 of the canonical URL)."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def count_words(text: str) -> int:
    """Count word tokens in ``text``."""
    return len(_WORD_RE.findall(text))


def estimate_reading_time(word_count: int) -> float:
    """Estimate reading time in minutes, rounded to one decimal place."""
    if word_count <= 0:
        return 0.0
    return round(word_count / _WORDS_PER_MINUTE, 1)


def detect_language(text: str) -> str:
    """Best-effort language detection.

    Returns ``"en"`` when common English stop-words are present, else
    ``"unknown"``. A deliberately simple heuristic — the assignment states a
    simple approach is fine, and this avoids a heavy dependency.
    """
    words = {w.lower() for w in _WORD_RE.findall(text)}
    if words & _ENGLISH_STOPWORDS:
        return "en"
    return "unknown"


def is_mostly_code(text: str) -> bool:
    """Heuristic: True if the text looks predominantly like source code.

    Lets downstream training/RAG pipelines treat code pages differently from
    prose. Based on the density of code-like punctuation and keywords.
    """
    if not text:
        return False
    markers = len(_CODE_MARKERS.findall(text))
    words = max(count_words(text), 1)
    return markers / words > 0.1


def classify_content_type(url: str, parsed: ParsedContent) -> str:
    """Classify the page into a coarse content type.

    The type lets downstream systems route documents (e.g. index product pages
    and articles into different stores). This uses URL shape and the presence
    of strategy-contributed structured fields as signals.
    """
    path = urlparse(url).path.lower()

    # The site root / index is a landing page, even if it happens to surface
    # product fields (e.g. a featured price). Check it before product/listing.
    if path in ("", "/", "/index.html"):
        return "index_page"

    if "/docs/" in path or "/documentation/" in path:
        return "doc_page"

    if "/category/" in path:
        # Catalogue category URLs are listings of many items.
        return "listing_page"

    # An individual product page carries product fields and lives under the
    # catalogue (but isn't a category listing, handled above).
    if "price" in parsed.extra or "/catalogue/" in path:
        return "product_page"

    return "article"


class Transformer:
    """Builds :class:`AIDocument` objects from parsed content."""

    def transform(self, parsed: ParsedContent, url: str) -> AIDocument:
        """Enrich parsed content into a complete AI document.

        Args:
            parsed: Cleaned title/body/tags/extra from the parser.
            url: Canonical URL of the page.

        Returns:
            A fully populated :class:`AIDocument`.
        """
        body = parsed.body_text
        words = count_words(body)

        signals = QualitySignals(
            has_title=bool(parsed.title),
            word_count=words,
            char_count=len(body),
            estimated_reading_time_min=estimate_reading_time(words),
            is_mostly_code=is_mostly_code(body),
        )

        return AIDocument(
            id=url_id(url),
            url=url,
            source_domain=urlparse(url).netloc,
            title=parsed.title,
            body_text=body,
            content_type=classify_content_type(url, parsed),
            language=detect_language(body),
            tags=parsed.tags,
            content_hash=content_hash(body),
            fetched_at=datetime.now(timezone.utc).isoformat(),
            quality_signals=signals,
            extra=parsed.extra,
        )
