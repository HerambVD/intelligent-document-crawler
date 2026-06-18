"""Pipeline factory — builds a configured :class:`Pipeline` from settings.

The Factory pattern keeps construction logic in one place: given a
:class:`~scraper.config.settings.Settings`, it instantiates and wires every
stage (fetcher, crawler, parser + strategies, transformer, sink) and returns a
ready-to-run pipeline. The CLI then stays a thin adapter, and tests can build a
pipeline from a ``Settings`` object without duplicating wiring.
"""

from __future__ import annotations

from scraper.config.settings import Settings
from scraper.pipeline.pipeline import Pipeline
from scraper.stages.crawler import Crawler
from scraper.stages.fetcher import Fetcher
from scraper.stages.jsonl_sink import JsonlSink
from scraper.stages.parser import Parser
from scraper.stages.strategies import default_strategies
from scraper.stages.transformer import Transformer


def build_pipeline(settings: Settings) -> tuple[Pipeline, Fetcher]:
    """Construct a :class:`Pipeline` and its fetcher from ``settings``.

    Args:
        settings: Resolved runtime configuration.

    Returns:
        A ``(pipeline, fetcher)`` tuple. The fetcher is returned so the caller
        can close its HTTP session after the run (it owns that resource).
    """
    fetcher = Fetcher(timeout=settings.timeout, user_agent=settings.user_agent)
    crawler = Crawler(
        fetcher=fetcher,
        max_pages=settings.max_pages,
        max_depth=settings.max_depth,
        delay=settings.delay,
        include_pattern=settings.include_pattern,
    )
    parser = Parser(strategies=default_strategies())
    transformer = Transformer()
    sink = JsonlSink(settings.output)

    pipeline = Pipeline(crawler, parser, transformer, sink)
    return pipeline, fetcher
