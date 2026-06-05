"""Common indicator transforms applied to raw FRED series for display."""
from __future__ import annotations

import pandas as pd

# Approximate periods-per-year by native frequency, used for annualizing.
_PER_YEAR = {"D": 252, "W": 52, "M": 12, "Q": 4}


def yoy(s: pd.Series, periods: int = 12) -> pd.Series:
    """Year-over-year % change. ``periods`` should match the series frequency."""
    return s.pct_change(periods) * 100


def mom_diff(s: pd.Series) -> pd.Series:
    """Period-over-period level change (e.g. monthly payroll gains)."""
    return s.diff()


def annualized(s: pd.Series, window: int, freq: str = "M") -> pd.Series:
    """Annualized % change over ``window`` periods (e.g. 3m/6m inflation momentum)."""
    per_year = _PER_YEAR.get(freq, 12)
    return ((s / s.shift(window)) ** (per_year / window) - 1) * 100


def zscore(s: pd.Series, window: int | None = None) -> pd.Series:
    """Standardize a series; rolling if ``window`` given, else full-sample."""
    if window:
        return (s - s.rolling(window).mean()) / s.rolling(window).std()
    return (s - s.mean()) / s.std()


def apply_transform(s: pd.Series, transform: str, freq: str = "M") -> pd.Series:
    """Dispatch a named transform (see ``config.Series.transform``)."""
    if transform == "yoy":
        return yoy(s, periods=_PER_YEAR.get(freq, 12))
    if transform == "mom_diff":
        return mom_diff(s)
    if transform == "ann3m":
        return annualized(s, 3, freq)
    if transform == "ann6m":
        return annualized(s, 6, freq)
    return s  # "level"
