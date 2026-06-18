"""Tests for URL normalization and crawl-worthiness filtering."""

import pytest

from scraper.stages.url_filter import is_crawlable, normalize, same_domain


class TestNormalize:
    def test_resolves_relative_against_base(self):
        assert normalize("/page/2", base="https://x.com/page/1") == "https://x.com/page/2"

    def test_strips_fragment(self):
        assert normalize("https://x.com/a#section") == "https://x.com/a"

    def test_lowercases_scheme_and_host(self):
        assert normalize("HTTPS://X.COM/A") == "https://x.com/A"

    def test_removes_trailing_slash_on_non_root(self):
        assert normalize("https://x.com/a/") == "https://x.com/a"

    def test_keeps_root_slash(self):
        assert normalize("https://x.com/") == "https://x.com/"

    def test_equivalent_urls_collapse(self):
        # Trailing slash + fragment should not create two distinct keys.
        a = normalize("https://x.com/a/")
        b = normalize("https://x.com/a#top")
        assert a == b


class TestSameDomain:
    def test_same_host(self):
        assert same_domain("https://x.com/a", "https://x.com/b")

    def test_different_host(self):
        assert not same_domain("https://y.com/a", "https://x.com/b")


class TestIsCrawlable:
    @pytest.mark.parametrize("url", [
        "https://x.com/login",
        "https://x.com/search?q=1",
        "https://x.com/cart",
        "https://x.com/image.png",
        "https://x.com/styles.css",
        "ftp://x.com/file",
    ])
    def test_rejects_non_content(self, url):
        assert not is_crawlable(url)

    def test_accepts_content_page(self):
        assert is_crawlable("https://x.com/catalogue/book_1/index.html")

    def test_include_pattern_filters(self):
        assert is_crawlable("https://x.com/catalogue/a", include_pattern="/catalogue/")
        assert not is_crawlable("https://x.com/about", include_pattern="/catalogue/")
