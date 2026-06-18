"""Pipeline stages: fetching, crawling, extraction, enrichment, and output.

Each module owns one step of turning a seed URL into AI documents. Stages
implement the protocols in :mod:`scraper.core.interfaces` so the pipeline can
wire them together without depending on their concrete types.
"""
