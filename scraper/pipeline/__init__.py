"""Orchestration: the Pipeline and the factory that builds it from settings."""

from scraper.pipeline.factory import build_pipeline
from scraper.pipeline.pipeline import Pipeline, RunStats

__all__ = ["Pipeline", "RunStats", "build_pipeline"]
