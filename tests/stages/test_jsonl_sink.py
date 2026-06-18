"""Tests for the JSONL sink and its idempotency guarantee."""

import json

from scraper.stages.jsonl_sink import JsonlSink
from scraper.stages.parser import ParsedContent
from scraper.stages.transformer import Transformer


def _make_doc(url: str, body: str):
    parsed = ParsedContent(title="T", body_text=body)
    return Transformer().transform(parsed, url)


class TestJsonlSink:
    def test_writes_valid_jsonl(self, tmp_path):
        out = tmp_path / "docs.jsonl"
        sink = JsonlSink(str(out))
        sink.write(_make_doc("https://x.com/a", "alpha body text here"))
        sink.write(_make_doc("https://x.com/b", "beta body text here"))
        sink.close()

        lines = out.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 2
        # Each line is independently valid JSON.
        for line in lines:
            json.loads(line)

    def test_idempotent_rerun_no_duplicates(self, tmp_path):
        out = tmp_path / "docs.jsonl"

        # First run writes one document.
        sink = JsonlSink(str(out))
        assert sink.write(_make_doc("https://x.com/a", "same body")) is True
        sink.close()

        # Second run with identical content: skipped, output stays single-line.
        sink2 = JsonlSink(str(out))
        assert sink2.write(_make_doc("https://x.com/a", "same body")) is False
        sink2.close()

        lines = out.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1

    def test_changed_content_is_rewritten(self, tmp_path):
        out = tmp_path / "docs.jsonl"

        sink = JsonlSink(str(out))
        sink.write(_make_doc("https://x.com/a", "original body"))
        sink.close()

        # Same URL, new content => treated as changed, written again.
        sink2 = JsonlSink(str(out))
        assert sink2.write(_make_doc("https://x.com/a", "updated body")) is True
        sink2.close()

        lines = out.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1
        assert json.loads(lines[0])["body_text"] == "updated body"

    def test_same_content_different_url_is_deduped(self, tmp_path):
        # Two distinct URLs serving identical content (e.g. / and /index.html)
        # should collapse to a single document, keeping the first-seen URL.
        out = tmp_path / "docs.jsonl"
        sink = JsonlSink(str(out))
        assert sink.write(_make_doc("https://x.com/", "identical body text")) is True
        assert sink.write(
            _make_doc("https://x.com/index.html", "identical body text")
        ) is False
        sink.close()

        lines = out.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1
        assert json.loads(lines[0])["url"] == "https://x.com/"
