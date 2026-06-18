"""Tests for the pipeline orchestrator: processing, resilience, empty-run warning."""

import logging

from scraper.pipeline.pipeline import Pipeline
from scraper.stages.crawler import CrawledPage
from scraper.stages.parser import Parser
from scraper.stages.transformer import Transformer


class _FakeCrawler:
    """Yields a fixed set of pre-built pages (no network)."""

    def __init__(self, pages):
        self._pages = pages

    def crawl(self, seed_url):
        yield from self._pages


class _ListSink:
    """Collects written documents in memory."""

    def __init__(self):
        self.docs = []

    def write(self, document):
        self.docs.append(document)
        return True

    def close(self):
        pass


_PAGE_HTML = """
<html><body><main><h1>Title</h1><p>Some real body text here for testing.</p></main></body></html>
"""


def _pipeline(pages, sink=None):
    sink = sink or _ListSink()
    return Pipeline(_FakeCrawler(pages), Parser(), Transformer(), sink), sink


class TestPipeline:
    def test_processes_pages_into_documents(self):
        pages = [CrawledPage(url="https://x.com/a", html=_PAGE_HTML, depth=0)]
        pipeline, sink = _pipeline(pages)
        stats = pipeline.run("https://x.com/a")
        assert stats.pages_crawled == 1
        assert stats.documents_written == 1
        assert len(sink.docs) == 1

    def test_skips_empty_content(self):
        pages = [CrawledPage(url="https://x.com/empty", html="<html></html>", depth=0)]
        pipeline, sink = _pipeline(pages)
        stats = pipeline.run("https://x.com/empty")
        assert stats.documents_written == 0
        assert stats.documents_skipped == 1

    def test_warns_when_no_documents_written(self, caplog):
        pipeline, _ = _pipeline(pages=[])
        with caplog.at_level(logging.WARNING):
            stats = pipeline.run("https://x.com/")
        assert stats.documents_written == 0
        assert any("no documents written" in r.message for r in caplog.records)
