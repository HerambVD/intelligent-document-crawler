"""Tests for content extraction and cleaning."""

from scraper.stages.parser import Parser
from scraper.stages.strategies import BooksToScrapeStrategy

_HTML = """
<html>
  <head><title>Fallback Title</title></head>
  <body>
    <nav>Home About Contact</nav>
    <header>Site Header</header>
    <main>
      <h1>Real Title</h1>
      <p>First    paragraph   with   messy   whitespace.</p>
      <p>Second paragraph.</p>
      <script>var x = 1;</script>
    </main>
    <footer>Copyright 2026</footer>
  </body>
</html>
"""


class TestParser:
    def test_extracts_h1_title_over_title_tag(self):
        result = Parser().parse(_HTML, "https://x.com/a")
        assert result.title == "Real Title"

    def test_falls_back_to_title_tag(self):
        html = "<html><head><title>Only Title</title></head><body><p>hi</p></body></html>"
        assert Parser().parse(html, "https://x.com/a").title == "Only Title"

    def test_strips_boilerplate_and_scripts(self):
        body = Parser().parse(_HTML, "https://x.com/a").body_text
        assert "Home About Contact" not in body  # nav removed
        assert "Site Header" not in body          # header removed
        assert "Copyright 2026" not in body       # footer removed
        assert "var x" not in body                # script removed

    def test_normalizes_whitespace(self):
        body = Parser().parse(_HTML, "https://x.com/a").body_text
        assert "messy   whitespace" not in body
        assert "messy whitespace" in body

    def test_keeps_main_content(self):
        body = Parser().parse(_HTML, "https://x.com/a").body_text
        assert "First paragraph" in body
        assert "Second paragraph." in body


class TestBooksStrategy:
    _PRODUCT_HTML = """
    <html><body>
      <ul class="breadcrumb">
        <li><a href="/">Home</a></li>
        <li><a href="/books">Books</a></li>
        <li><a href="/cat/poetry">Poetry</a></li>
      </ul>
      <p class="price_color">£51.77</p>
      <p class="instock availability">In stock (22 available)</p>
      <p class="star-rating Three"></p>
    </body></html>
    """

    def test_strategy_handles_only_its_host(self):
        strat = BooksToScrapeStrategy()
        assert strat.handles("https://books.toscrape.com/catalogue/x")
        assert not strat.handles("https://example.com/x")

    def test_strategy_extracts_structured_fields(self):
        parser = Parser(strategies=[BooksToScrapeStrategy()])
        result = parser.parse(self._PRODUCT_HTML,
                              "https://books.toscrape.com/catalogue/x")
        assert result.extra["price"] == "£51.77"
        assert result.extra["rating"] == 3
        assert result.extra["category"] == "Poetry"
        assert "Poetry" in result.tags
        assert "In stock" in result.extra["availability"]
