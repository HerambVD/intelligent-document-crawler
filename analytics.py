"""Print summary statistics for a JSONL document collection.

A small, dependency-free tool to sanity-check a crawl's output: how many
documents, how long they are, and how they break down by language and content
type. Useful both as a quick quality gate and to illustrate the kind of
filtering/ranking signals the schema enables for an AI workflow.

Usage:
    python analytics.py output/documents.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter


def load_documents(path: str) -> list[dict]:
    """Load and parse a JSONL file into a list of document dicts."""
    documents = []
    with open(path, encoding="utf-8") as fh:
        for line_number, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                documents.append(json.loads(line))
            except json.JSONDecodeError as exc:
                print(f"warning: skipping invalid JSON on line {line_number}: {exc}",
                      file=sys.stderr)
    return documents


def summarize(documents: list[dict]) -> dict:
    """Compute summary statistics over a list of documents."""
    word_counts = [
        d.get("quality_signals", {}).get("word_count", 0) for d in documents
    ]
    total = len(documents)

    return {
        "total_documents": total,
        "total_words": sum(word_counts),
        "avg_word_count": round(sum(word_counts) / total, 1) if total else 0,
        "min_word_count": min(word_counts) if word_counts else 0,
        "max_word_count": max(word_counts) if word_counts else 0,
        "by_language": Counter(d.get("language", "unknown") for d in documents),
        "by_content_type": Counter(d.get("content_type", "unknown") for d in documents),
        "by_domain": Counter(d.get("source_domain", "unknown") for d in documents),
        "with_tags": sum(1 for d in documents if d.get("tags")),
        "mostly_code": sum(
            1 for d in documents
            if d.get("quality_signals", {}).get("is_mostly_code")
        ),
    }


def _print_distribution(title: str, counter: Counter, total: int) -> None:
    """Print a labelled distribution with counts and percentages."""
    print(f"\n{title}:")
    for key, count in counter.most_common():
        pct = (count / total * 100) if total else 0
        print(f"  {key:<20} {count:>4}  ({pct:4.1f}%)")


def print_report(stats: dict) -> None:
    """Print a human-readable analytics report."""
    total = stats["total_documents"]
    print("=" * 48)
    print("Document collection analytics")
    print("=" * 48)
    print(f"Total documents : {total}")
    print(f"Total words     : {stats['total_words']:,}")
    print(f"Avg words/doc   : {stats['avg_word_count']}")
    print(f"Word range      : {stats['min_word_count']}–{stats['max_word_count']}")
    print(f"Docs with tags  : {stats['with_tags']}")
    print(f"Mostly-code docs: {stats['mostly_code']}")

    _print_distribution("By language", stats["by_language"], total)
    _print_distribution("By content type", stats["by_content_type"], total)
    _print_distribution("By source domain", stats["by_domain"], total)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    parser = argparse.ArgumentParser(
        description="Print summary statistics for a JSONL document collection.",
    )
    parser.add_argument("path", help="Path to the JSONL file to analyze.")
    args = parser.parse_args(argv)

    documents = load_documents(args.path)
    if not documents:
        print(f"No documents found in {args.path}", file=sys.stderr)
        return 1

    print_report(summarize(documents))
    return 0


if __name__ == "__main__":
    sys.exit(main())
