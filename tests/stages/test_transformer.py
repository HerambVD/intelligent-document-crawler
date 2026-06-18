"""Tests for metadata enrichment and quality signals."""

from scraper.stages.parser import ParsedContent
from scraper.stages.transformer import (
    Transformer,
    classify_content_type,
    content_hash,
    count_words,
    detect_language,
    estimate_reading_time,
    is_mostly_code,
)


class TestPureSignals:
    def test_count_words(self):
        assert count_words("the quick brown fox") == 4
        assert count_words("") == 0

    def test_reading_time_scales_with_length(self):
        assert estimate_reading_time(0) == 0.0
        assert estimate_reading_time(200) == 1.0
        assert estimate_reading_time(100) == 0.5

    def test_detect_language_english(self):
        assert detect_language("this is a sentence with common words") == "en"

    def test_detect_language_unknown(self):
        assert detect_language("xyzzy plugh frobnitz") == "unknown"

    def test_is_mostly_code_true(self):
        code = "def f(x): return x; for(i=0;i<n;i++){ y=i; }"
        assert is_mostly_code(code) is True

    def test_is_mostly_code_false_for_prose(self):
        prose = "The world as we have created it is a process of our thinking."
        assert is_mostly_code(prose) is False

    def test_content_hash_is_stable_and_content_sensitive(self):
        assert content_hash("abc") == content_hash("abc")
        assert content_hash("abc") != content_hash("abd")


class TestContentTypeClassification:
    def test_product_page(self):
        parsed = ParsedContent(title="Book", body_text="x", extra={"price": "£10"})
        assert classify_content_type(
            "https://books.toscrape.com/catalogue/a/index.html", parsed
        ) == "product_page"

    def test_index_page(self):
        parsed = ParsedContent(title="Home", body_text="x")
        assert classify_content_type("https://x.com/", parsed) == "index_page"

    def test_default_article(self):
        parsed = ParsedContent(title="Post", body_text="x")
        assert classify_content_type("https://x.com/blog/post", parsed) == "article"


class TestTransformer:
    def test_transform_populates_document(self):
        parsed = ParsedContent(
            title="Hello World",
            body_text="this is a clean body of text for testing",
            tags=["demo"],
            extra={"price": "£5"},
        )
        doc = Transformer().transform(parsed, "https://x.com/p/1")

        assert doc.title == "Hello World"
        assert doc.source_domain == "x.com"
        assert doc.language == "en"
        assert doc.tags == ["demo"]
        assert doc.extra == {"price": "£5"}
        assert doc.quality_signals.has_title is True
        assert doc.quality_signals.word_count == count_words(parsed.body_text)
        assert doc.content_hash == content_hash(parsed.body_text)
        # id is deterministic for a URL.
        assert doc.id == Transformer().transform(parsed, "https://x.com/p/1").id
