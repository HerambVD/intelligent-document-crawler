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

All operational settings live in [`scraper/config.py`](scraper/config.py) as a single `Settings` object. `.env.example` documents every variable; copy it to `.env` (gitignored) for local use.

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

## Development

```bash
uv run pytest        # run tests
uv run ruff check .  # lint
```

## Output schema (summary)

Each line of the JSONL output is one AI document with: `id`, `url`, `source_domain`, `title`, `body_text`, `content_type`, `language`, `tags`, `content_hash`, `fetched_at`, `quality_signals` (`has_title`, `word_count`, `char_count`, `estimated_reading_time_min`, `is_mostly_code`), and an `extra` object for site-specific fields (e.g. price/rating). A full JSON Schema and design write-up land in v1.0.0.