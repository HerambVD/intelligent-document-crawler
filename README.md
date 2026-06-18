# intelligent-document-crawler

AI-focused document collection pipeline with crawling, content extraction, metadata enrichment, and JSONL output.

It crawls a single public website, extracts and cleans the main content, enriches each page with metadata and quality signals, and emits AI-ready documents as newline-delimited JSON (JSONL) — a format suited to downstream AI workflows such as search, RAG, and fine-tuning. The crawler core is **domain-agnostic**; `books.toscrape.com` is used as the demo target.

## Requirements

- Python 3.9+ (developed against 3.12)
- [uv](https://docs.astral.sh/uv/) for environment and dependency management
- (optional) Docker, to run the scraper in a container

## Setup

```bash
# Create the virtual environment and install dependencies (incl. dev tools)
uv venv --python 3.12
source .venv/bin/activate
uv sync --extra dev

# Configure locally
cp .env.example .env        # then edit values as needed
```

## Usage

The scraper runs via the `scrape-site` command. Configuration is resolved with the precedence **defaults < `.env` / environment < CLI flags**, so you can drive it entirely from the environment, entirely from flags, or any mix.

```bash
# From CLI flags
scrape-site --start-url https://books.toscrape.com \
  --max-pages 50 --max-depth 3 \
  --output output/documents.jsonl \
  --delay 0.5 --include-pattern "/catalogue/"

# Or entirely from the environment (.env / exported vars)
scrape-site
```

| Flag | Env var | Default | Meaning |
|------|---------|---------|---------|
| `--start-url` | `SCRAPER_START_URL` | — | Seed URL to crawl from (required) |
| `--max-pages` | `SCRAPER_MAX_PAGES` | 100 | Max pages to fetch |
| `--max-depth` | `SCRAPER_MAX_DEPTH` | 3 | Max link depth from seed |
| `--delay` | `SCRAPER_DELAY` | 0.5 | Seconds between requests (throttle) |
| `--include-pattern` | `SCRAPER_INCLUDE_PATTERN` | — | Regex; only crawl matching paths |
| `--timeout` | `SCRAPER_TIMEOUT` | 10 | Per-request timeout (s) |
| `--output` | `SCRAPER_OUTPUT` | output/documents.jsonl | Output JSONL path |
| — | `SCRAPER_USER_AGENT` | (project UA) | User-Agent header |
| `--log-level` | `SCRAPER_LOG_LEVEL` | INFO | Log verbosity |
| `--log-file` | `SCRAPER_LOG_FILE` | — | Also write logs to this file |
| — | `ENVIRONMENT` | dev | Which environment this run represents |

## Configuration & environments

All operational settings live in [`scraper/config/settings.py`](scraper/config/settings.py) as a single `Settings` object. `.env.example` documents every variable; copy it to `.env` (gitignored) for local use.

> **Note:** because `.env` values are read at runtime, a leftover `SCRAPER_INCLUDE_PATTERN` in your local `.env` will scope every crawl. If a run reports very few documents, check that pattern first — the pipeline also logs a warning when a run writes zero documents.

For **DEV / UAT / PROD**, values are stored as **GitHub Environment variables** (non-secret) and **secrets** (e.g. future cloud credentials). The release workflow **generates a per-environment `.env` at runtime** from those — config is never baked into the image or committed per environment. See [`.github/workflows/release.yml`](.github/workflows/release.yml).

> The `AWS_*` / `DATABASE_URL` entries in `.env.example` are placeholders for *future* sinks (S3 / database / vector store) and are not used by the current JSONL writer.

## Logging

Logging is configured once at startup by [`scraper/logging_config.py`](scraper/logging_config.py): always to the console, and additionally to a rotating file when `SCRAPER_LOG_FILE` (or `--log-file`) is set. Problematic pages are logged and skipped rather than crashing the run.

## Docker

The image is environment-agnostic; configuration is injected at runtime.

```bash
# Build
docker build -t intelligent-document-crawler .

# Run (override config with -e and pass CLI args after the image name)
docker run --rm \
  -e SCRAPER_MAX_PAGES=20 \
  -v "$PWD/output:/app/output" \
  intelligent-document-crawler --start-url https://books.toscrape.com
```

Published images are available from GHCR: `ghcr.io/herambvd/intelligent-document-crawler`.

## CI/CD

- **CI** ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) — on every PR/push to `develop` and `main`: `ruff` lint, `pytest`, and a Docker image build.
- **Release** ([`.github/workflows/release.yml`](.github/workflows/release.yml)) — on a `v*` tag: builds and pushes the image to GHCR, and demonstrates per-environment `.env` generation for `dev`/`uat`/`prod`.

## Project structure

The package is organized by layer (config / core / stages / pipeline), with
stages depending on the `core` contracts rather than on each other's concretions.

```
intelligent-document-crawler/
├── scraper/
│   ├── config/            # cross-cutting setup
│   │   ├── settings.py    #   Settings: defaults < env/.env < CLI
│   │   └── logging.py     #   centralized logging
│   ├── core/              # domain model & contracts (no I/O)
│   │   ├── schema.py      #   AIDocument, QualitySignals
│   │   └── interfaces.py  #   Protocols: Fetcher, SiteStrategy, DocumentSink
│   ├── stages/            # pipeline stages
│   │   ├── fetcher.py     #   HTTP: timeouts, retries, error handling
│   │   ├── url_filter.py  #   URL normalization + crawl filtering
│   │   ├── crawler.py     #   BFS link discovery, throttling
│   │   ├── parser.py      #   main-content extraction & cleaning
│   │   ├── strategies.py  #   site-aware enrichment (Strategy pattern + registry)
│   │   ├── transformer.py #   metadata enrichment + quality signals
│   │   └── jsonl_sink.py  #   idempotent JSONL sink
│   ├── pipeline/          # orchestration
│   │   ├── pipeline.py    #   stage orchestration + RunStats
│   │   └── factory.py     #   builds a Pipeline from Settings (Factory pattern)
│   └── cli.py             # scrape-site entry point (thin adapter)
├── tests/                 # pytest unit tests (mirrors the package layout)
├── Dockerfile / .dockerignore
├── .github/workflows/     # CI + release
├── pyproject.toml / uv.lock
└── .env.example
```

### Design patterns

- **Dependency inversion** — stages implement `core/interfaces.py` Protocols; the pipeline and factory depend on those roles, not concrete classes (so the JSONL sink can be swapped for S3/DB without caller changes).
- **Strategy + registry** — `stages/strategies.py` adds site-aware extraction; new sites are registered in `default_strategies()` with no core changes.
- **Factory** — `pipeline/factory.py` builds a wired pipeline from `Settings`, keeping the CLI a thin adapter.

## Analytics

A small, dependency-free script prints summary statistics over a collection — a quick quality gate showing document count, length distribution, and language/content-type/domain breakdowns:

```bash
python analytics.py output/documents.jsonl
```

## Development

```bash
uv run pytest        # run tests (50)
uv run ruff check .  # lint
```

## Data schema

Each line of the JSONL output is one **AI document**. The formal contract is in [`schema.json`](schema.json) (JSON Schema, draft 2020-12); the fields:

| Field | Type | Meaning |
|-------|------|---------|
| `id` | string | Deterministic sha256 of the canonical URL — stable across re-runs |
| `url` | string | Canonical URL the document was fetched from |
| `source_domain` | string | Host — useful for cross-source filtering/dedup |
| `title` | string | Extracted title (first `<h1>`, else `<title>`) |
| `body_text` | string | Cleaned main content (HTML stripped, boilerplate removed, whitespace normalized) |
| `content_type` | string | `index_page` \| `listing_page` \| `product_page` \| `doc_page` \| `article` |
| `language` | string | `en` or `unknown` (lightweight heuristic) |
| `tags` | string[] | Topical tags (e.g. a product category) |
| `content_hash` | string | sha256 of `body_text` — drives idempotency and cross-source dedup |
| `fetched_at` | string | UTC ISO-8601 fetch timestamp |
| `quality_signals` | object | `has_title`, `word_count`, `char_count`, `estimated_reading_time_min`, `is_mostly_code` |
| `extra` | object | Optional site-specific fields (e.g. `price`, `rating`, `availability`, `category`) |

## Design decisions

**Site chosen — `books.toscrape.com`.** It's a sandbox built explicitly for scraping (no ToS/robots concerns), and is stable and predictable. Crucially, its product pages carry rich structured data (price, rating, availability, category), which lets the enrichment layer demonstrate real value. The crawler core is **domain-agnostic**, though: it's been verified against `quotes.toscrape.com` (a different structure) using only the generic extractor, so the site choice is a *demo target*, not a dependency.

**Which pages we keep.** The crawler stays on the seed domain, normalizes URLs (stripping fragments and trailing slashes so `/a` and `/a/` don't double-crawl), and skips obvious non-content pages (login, search, cart) and asset files. An optional `--include-pattern` scopes the crawl (e.g. `/catalogue/`). After extraction, pages with no recoverable body text are dropped so they don't add noise to the corpus.

**How we extract "main content".** A generic heuristic, in priority order: remove boilerplate tags (`script`, `style`, `nav`, `footer`, `header`, `aside`, `form`); prefer a `<main>` landmark; treat a *single* `<article>` as a real article (multiple `<article>` tags signal a listing of cards, so we skip that); otherwise pick the text-densest `<div>` provided it captures most of the page's text, falling back to `<body>`. Text is then HTML-stripped and whitespace-normalized. It's deliberately heuristic — robust to minor markup changes without being site-specific.

**Why these metadata fields (AI-workflow fit).** The output is feed for an AI system, not a human reader, so every field is something a retrieval/training pipeline can *use*:
- `word_count` / `char_count` / `estimated_reading_time_min` — filter out thin pages; weight ranking by substance.
- `language` — restrict a corpus to one language before embedding.
- `content_type` — route product pages, listings, and articles into different stores or chunking strategies.
- `is_mostly_code` — handle code differently from prose in RAG/fine-tuning.
- `content_hash` — deduplicate within and **across** crawls/sources; detect changed pages on re-crawl.
- `fetched_at` / `source_domain` — recency weighting and provenance/filtering.

**Idempotency.** The JSONL sink keeps a manifest of `id → content_hash`. On a re-run it loads the existing collection, skips unchanged pages, overwrites changed ones in place, and appends new ones — so running twice never produces duplicates *and* never wipes prior results.

## Future work

In a real production collections workflow, next steps would include:

- **Scheduling & incremental re-crawls** — run on a schedule, using `content_hash` + `fetched_at` to only re-fetch/refresh changed pages.
- **Pluggable sinks** — implement the `DocumentSink` protocol for S3, a database, or a vector store (the `extra`/secret placeholders already anticipate this); stream documents instead of buffering, to scale past in-memory limits.
- **`robots.txt` + rate-limit awareness** — honor crawl-delay and disallow rules automatically.
- **Cross-source dedup** — a global content-hash index to deduplicate across many sites, not just within one crawl.
- **Monitoring** — emit metrics (pages/sec, error rate, doc yield) and alerts for anomalous runs (e.g. the zero-document warning promoted to an alert).
- **Richer language/quality detection** — swap the heuristic for a proper language detector and add boilerplate/near-duplicate scoring.
- **Parallelism** — concurrent fetching with per-host politeness for throughput.