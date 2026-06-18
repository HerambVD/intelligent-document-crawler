"""Tests for settings resolution (defaults < environment < CLI)."""

from scraper.config.settings import (
    DEFAULT_MAX_PAGES,
    DEFAULT_USER_AGENT,
    Settings,
)


class TestFromEnv:
    def test_uses_defaults_when_env_empty(self):
        s = Settings.from_env(env={})
        assert s.max_pages == DEFAULT_MAX_PAGES
        assert s.environment == "dev"
        assert s.user_agent == DEFAULT_USER_AGENT
        assert s.start_url is None

    def test_reads_env_values(self):
        s = Settings.from_env(env={
            "ENVIRONMENT": "prod",
            "SCRAPER_START_URL": "https://example.com",
            "SCRAPER_MAX_PAGES": "250",
            "SCRAPER_DELAY": "1.5",
            "SCRAPER_LOG_LEVEL": "DEBUG",
        })
        assert s.environment == "prod"
        assert s.start_url == "https://example.com"
        assert s.max_pages == 250
        assert s.delay == 1.5
        assert s.log_level == "DEBUG"

    def test_invalid_numeric_falls_back_to_default(self):
        s = Settings.from_env(env={"SCRAPER_MAX_PAGES": "not-a-number"})
        assert s.max_pages == DEFAULT_MAX_PAGES

    def test_blank_include_pattern_becomes_none(self):
        s = Settings.from_env(env={"SCRAPER_INCLUDE_PATTERN": ""})
        assert s.include_pattern is None


class TestMergedWithCli:
    def test_cli_overrides_env(self):
        base = Settings.from_env(env={"SCRAPER_MAX_PAGES": "100"})
        merged = base.merged_with_cli(max_pages=5)
        assert merged.max_pages == 5

    def test_none_cli_values_do_not_override(self):
        base = Settings.from_env(env={"SCRAPER_MAX_PAGES": "100"})
        merged = base.merged_with_cli(max_pages=None, start_url="https://x.com")
        assert merged.max_pages == 100          # untouched
        assert merged.start_url == "https://x.com"

    def test_returns_new_instance(self):
        base = Settings.from_env(env={})
        merged = base.merged_with_cli(max_pages=7)
        assert base.max_pages == DEFAULT_MAX_PAGES  # original unchanged
        assert merged.max_pages == 7
