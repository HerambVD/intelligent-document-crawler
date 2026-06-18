# Container image for the intelligent-document-crawler.
#
# The image is environment-agnostic: configuration is injected at runtime via
# environment variables (12-factor style), so the same image runs for DEV/UAT/
# PROD. Built on the official uv image for fast, reproducible installs.

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

# Don't buffer stdout/stderr — logs appear immediately in container output.
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Install dependencies first (cached layer) using only the lockfile + manifest,
# so changing source code doesn't invalidate the dependency layer.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project --no-dev

# Now copy the application and install it.
COPY scraper/ ./scraper/
RUN uv sync --frozen --no-dev

# Output directory for the JSONL collection / logs (mount a volume to persist).
RUN mkdir -p /app/output

# Default config can be overridden with `-e VAR=value` at `docker run` time.
ENV SCRAPER_OUTPUT=/app/output/documents.jsonl

ENTRYPOINT ["uv", "run", "scrape-site"]
# Default arguments; override by passing args after the image name.
CMD ["--start-url", "https://books.toscrape.com", "--max-pages", "20"]