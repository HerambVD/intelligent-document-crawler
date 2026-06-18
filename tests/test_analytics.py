"""Tests for the analytics summary computation."""

from analytics import summarize


def _doc(words, lang="en", ctype="article", domain="x.com", tags=None, code=False):
    return {
        "language": lang,
        "content_type": ctype,
        "source_domain": domain,
        "tags": tags or [],
        "quality_signals": {"word_count": words, "is_mostly_code": code},
    }


class TestSummarize:
    def test_basic_aggregates(self):
        docs = [_doc(100), _doc(200), _doc(300)]
        stats = summarize(docs)
        assert stats["total_documents"] == 3
        assert stats["total_words"] == 600
        assert stats["avg_word_count"] == 200.0
        assert stats["min_word_count"] == 100
        assert stats["max_word_count"] == 300

    def test_distributions(self):
        docs = [
            _doc(10, lang="en", ctype="article", domain="a.com"),
            _doc(20, lang="en", ctype="listing_page", domain="a.com"),
            _doc(30, lang="unknown", ctype="article", domain="b.com"),
        ]
        stats = summarize(docs)
        assert stats["by_language"]["en"] == 2
        assert stats["by_language"]["unknown"] == 1
        assert stats["by_content_type"]["article"] == 2
        assert stats["by_domain"]["a.com"] == 2

    def test_tag_and_code_counts(self):
        docs = [_doc(10, tags=["t"]), _doc(20, code=True), _doc(30)]
        stats = summarize(docs)
        assert stats["with_tags"] == 1
        assert stats["mostly_code"] == 1
