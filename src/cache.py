"""On-disk parquet cache for FRED series.

Keeps the dashboard responsive and well-behaved against FRED rate limits: a
series is only refetched once its cached file is older than
``config.CACHE_MAX_AGE_HOURS``.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import pandas as pd

from src import config


def _path(series_id: str) -> Path:
    return config.DATA_DIR / f"{series_id}.parquet"


def is_fresh(series_id: str) -> bool:
    path = _path(series_id)
    if not path.exists():
        return False
    mtime = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    return datetime.now(timezone.utc) - mtime < timedelta(hours=config.CACHE_MAX_AGE_HOURS)


def load(series_id: str) -> pd.Series:
    df = pd.read_parquet(_path(series_id))
    return df["value"]


def save(series_id: str, series: pd.Series) -> None:
    df = series.rename("value").to_frame()
    df.index.name = "date"
    df.to_parquet(_path(series_id))


def get_or_fetch(series_id: str, fetch: Callable[[str], pd.Series], force: bool = False) -> pd.Series:
    """Return a cached series if fresh, otherwise call ``fetch`` and cache it."""
    if not force and is_fresh(series_id):
        return load(series_id)
    series = fetch(series_id)
    save(series_id, series)
    return series
