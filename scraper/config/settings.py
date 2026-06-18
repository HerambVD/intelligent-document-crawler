"""Centralized configuration for the scraper.

All *operational* settings (what to crawl, how politely, where to write, how to
log) live here in one :class:`Settings` object, resolved with a clear
precedence:

    defaults  <  .env / environment variables  <  CLI flags

This keeps tunables out of the individual stage modules and gives every
environment (local, DEV, UAT, PROD) one obvious place to configure behaviour.

Domain constants that are *not* configuration (HTML boilerplate tags, English
stop-words, URL skip-patterns) deliberately stay in their own modules — they're
algorithm internals, not knobs an operator should turn.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, fields
from typing import Optional

# Load a local .env file if present, so developers can keep settings out of
# their shell profile. In CI/containers the variables are injected directly and
# this is simply a no-op when no .env exists.
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv is optional; env vars still work without it.
    pass


# --- Default values -------------------------------------------------------
# Single source of truth for operational defaults. Stage modules import these
# rather than hardcoding their own.
DEFAULT_MAX_PAGES = 100
DEFAULT_MAX_DEPTH = 3
DEFAULT_DELAY = 0.5
DEFAULT_TIMEOUT = 10.0
DEFAULT_OUTPUT = "output/documents.jsonl"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_ENVIRONMENT = "dev"
DEFAULT_USER_AGENT = (
    "intelligent-document-crawler/1.0 "
    "(+https://github.com/HerambVD/intelligent-document-crawler)"
)


@dataclass
class Settings:
    """Resolved runtime configuration for a scraper run.

    Built by :meth:`from_env` (defaults + environment) and optionally refined
    by :meth:`merged_with_cli` so that explicit CLI flags win.
    """

    environment: str = DEFAULT_ENVIRONMENT
    start_url: Optional[str] = None
    max_pages: int = DEFAULT_MAX_PAGES
    max_depth: int = DEFAULT_MAX_DEPTH
    delay: float = DEFAULT_DELAY
    timeout: float = DEFAULT_TIMEOUT
    include_pattern: Optional[str] = None
    output: str = DEFAULT_OUTPUT
    user_agent: str = DEFAULT_USER_AGENT
    log_level: str = DEFAULT_LOG_LEVEL
    log_file: Optional[str] = None

    @classmethod
    def from_env(cls, env: Optional[dict] = None) -> "Settings":
        """Build settings from environment variables, falling back to defaults.

        Args:
            env: Optional mapping to read from (defaults to ``os.environ``).
                Injectable for tests.

        Returns:
            A :class:`Settings` populated from ``SCRAPER_*`` / ``ENVIRONMENT``.
        """
        env = os.environ if env is None else env

        return cls(
            environment=env.get("ENVIRONMENT", DEFAULT_ENVIRONMENT),
            start_url=env.get("SCRAPER_START_URL"),
            max_pages=_int(env.get("SCRAPER_MAX_PAGES"), DEFAULT_MAX_PAGES),
            max_depth=_int(env.get("SCRAPER_MAX_DEPTH"), DEFAULT_MAX_DEPTH),
            delay=_float(env.get("SCRAPER_DELAY"), DEFAULT_DELAY),
            timeout=_float(env.get("SCRAPER_TIMEOUT"), DEFAULT_TIMEOUT),
            include_pattern=env.get("SCRAPER_INCLUDE_PATTERN") or None,
            output=env.get("SCRAPER_OUTPUT", DEFAULT_OUTPUT),
            user_agent=env.get("SCRAPER_USER_AGENT", DEFAULT_USER_AGENT),
            log_level=env.get("SCRAPER_LOG_LEVEL", DEFAULT_LOG_LEVEL),
            log_file=env.get("SCRAPER_LOG_FILE") or None,
        )

    def merged_with_cli(self, **overrides) -> "Settings":
        """Return a copy with any non-None CLI overrides applied.

        CLI flags take precedence over environment/defaults. ``None`` values
        (flag not supplied) are ignored so they don't clobber env values.

        Args:
            **overrides: Keyword args matching field names; ``None`` is skipped.

        Returns:
            A new :class:`Settings` with overrides applied.
        """
        valid = {f.name for f in fields(self)}
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        for key, value in overrides.items():
            if key in valid and value is not None:
                data[key] = value
        return Settings(**data)


def _int(value: Optional[str], default: int) -> int:
    """Parse an int from an env string, falling back on missing/invalid input."""
    try:
        return int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def _float(value: Optional[str], default: float) -> float:
    """Parse a float from an env string, falling back on missing/invalid input."""
    try:
        return float(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default
