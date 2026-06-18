# intelligent-document-crawler

AI-focused document collection pipeline with crawling, content extraction, metadata enrichment, and JSONL output.

It crawls a single public website, extracts and cleans the main content, enriches each page with metadata and quality signals, and emits AI-ready documents as newline-delimited JSON (JSONL) — a format suited to downstream AI workflows such as search, RAG, and fine-tuning.

> **Status:** project setup. The crawler, parser, transformer, and CLI are added in follow-up branches.

## Requirements

- Python 3.9+ (developed against 3.12)
- [uv](https://docs.astral.sh/uv/) for environment and dependency management

## Setup

```bash
# Create the virtual environment
uv venv --python 3.12

# Activate it
source .venv/bin/activate

# Install dependencies (including dev tools like pytest)
uv sync --extra dev
```

## Project structure

```
intelligent-document-crawler/
├── scraper/              # source package
│   ├── __init__.py       # package overview
│   ├── fetcher.py        # HTTP fetching: timeouts, retries, error handling   (planned)
│   ├── crawler.py        # BFS link discovery, URL filtering, throttling      (planned)
│   ├── parser.py         # title + main-body extraction and text cleaning     (planned)
│   ├── transformer.py    # metadata enrichment and quality signals            (planned)
│   ├── schema.py         # the AI document object definition                  (planned)
│   └── cli.py            # command-line entry point                           (planned)
├── tests/                # unit tests for parsing/transform                   (planned)
├── pyproject.toml        # project metadata and dependencies
└── uv.lock               # locked dependency set
```

## Usage (planned)

Once the pipeline lands, the scraper will run via a CLI:

```bash
scrape-site --start-url <URL> --max-pages 100 --output output/documents.jsonl
```

## Dependencies

- [requests](https://requests.readthedocs.io/) — HTTP fetching
- [beautifulsoup4](https://www.crummy.com/software/BeautifulSoup/) + [lxml](https://lxml.de/) — HTML parsing and extraction
- [pytest](https://docs.pytest.org/) (dev) — tests