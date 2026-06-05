"""FRED data ingestion. The single entry point for pulling series.

Everything funnels through :func:`get_series`, which transparently caches to
parquet (see ``src.cache``).
"""
from __future__ import annotations

import pandas as pd
from fredapi import Fred

from src import cache, config

_client: Fred | None = None


def _fred() -> Fred:
    global _client
    if _client is None:
        if not config.FRED_API_KEY:
            raise RuntimeError(
                "FRED_API_KEY is not set. Copy fed-monitor/.env.example to "
                "fed-monitor/.env and paste your key."
            )
        _client = Fred(api_key=config.FRED_API_KEY)
    return _client


def _fetch(series_id: str) -> pd.Series:
    series = _fred().get_series(series_id)
    series.index = pd.to_datetime(series.index)
    return series.dropna()


def get_series(series_id: str, force: bool = False) -> pd.Series:
    """Return a single FRED series (cached). ``force=True`` bypasses the cache."""
    return cache.get_or_fetch(series_id, _fetch, force=force)


def get_block(block: str, force: bool = False) -> dict[str, pd.Series]:
    """Return ``{series_id: series}`` for every catalog entry in a block."""
    return {s.id: get_series(s.id, force=force) for s in config.series_by_block(block)}


def latest(series_id: str) -> tuple[pd.Timestamp, float]:
    """Return the (date, value) of the most recent observation."""
    s = get_series(series_id)
    return s.index[-1], float(s.iloc[-1])
