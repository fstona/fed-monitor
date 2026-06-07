"""Central configuration: project paths, secrets, policy parameters and the
FRED series catalog.

The catalog is the single source of truth for what the monitor tracks. Each
series carries enough metadata (native units, frequency, suggested display
transform) that the dashboard can render it without hard-coding per-series
logic. ALWAYS verify a new series' scale/frequency on FRED before trusting it
(see CLAUDE.md -> "Data gotchas").
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# --- Paths -----------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# --- Secrets ---------------------------------------------------------------
load_dotenv(PROJECT_ROOT / ".env")
FRED_API_KEY = os.getenv("FRED_API_KEY")

# --- Policy parameters (defaults; some exposed as dashboard sliders) -------
INFLATION_TARGET = 2.0      # Fed's PCE target, %
DEFAULT_R_STAR = 0.75       # neutral real rate assumption, %
DEFAULT_RHO = 0.85          # interest-rate smoothing for the inertial rule
OKUN_COEF = 2.0             # output-gap points per pt of unemployment gap

# Approximate BLS relative-importance weights as a SHARE OF CORE CPI (~2024).
# Used to split core CPI into Powell's three buckets; supercore is the residual
# so the contributions sum exactly to core. Verify/refresh from BLS annually.
CPI_CORE_WEIGHTS = {"goods": 0.23, "shelter": 0.44}  # supercore ≈ 0.33 (residual)

# --- Cache -----------------------------------------------------------------
CACHE_MAX_AGE_HOURS = 12    # refetch a cached series once older than this


@dataclass(frozen=True)
class Series:
    id: str             # FRED series ID
    label: str          # human-readable name
    block: str          # dashboard tab: inflation|labor|activity|financial
    units: str = ""     # note on native units
    freq: str = ""      # native frequency: D, W, M, Q
    transform: str = "level"  # default display: level|yoy|mom_diff|ann3m|ann6m


# --- Series catalog --------------------------------------------------------
# NOTE: some Fed-bank series IDs are easy to get wrong. Verify on fred.org.
SERIES: list[Series] = [
    # ---- Inflation --------------------------------------------------------
    Series("PCEPILFE", "Core PCE price index", "inflation", "index 2017=100", "M", "yoy"),
    Series("PCEPI", "Headline PCE price index", "inflation", "index 2017=100", "M", "yoy"),
    Series("CPILFESL", "Core CPI", "inflation", "index 1982-84=100", "M", "yoy"),
    Series("CPIAUCSL", "Headline CPI", "inflation", "index 1982-84=100", "M", "yoy"),
    Series("PPIFIS", "PPI final demand", "inflation", "index", "M", "yoy"),
    Series("PCETRIM12M159SFRBDAL", "Trimmed-mean PCE (12m)", "inflation", "% 12-mo", "M", "level"),
    Series("CORESTICKM159SFRBATL", "Sticky-price CPI ex food/energy", "inflation", "% 12-mo", "M", "level"),
    Series("T5YIFR", "5y5y forward inflation expectation", "inflation", "%", "D", "level"),
    Series("MICH", "UMich 1y inflation expectation", "inflation", "%", "M", "level"),

    # ---- Labor ------------------------------------------------------------
    Series("PAYEMS", "Nonfarm payrolls", "labor", "thousands", "M", "mom_diff"),
    Series("UNRATE", "Unemployment rate (U-3)", "labor", "%", "M", "level"),
    Series("U6RATE", "Underemployment (U-6)", "labor", "%", "M", "level"),
    Series("CIVPART", "Labor force participation", "labor", "%", "M", "level"),
    Series("JTSJOL", "Job openings (JOLTS)", "labor", "thousands", "M", "level"),
    Series("JTSQUR", "Quits rate (JOLTS)", "labor", "%", "M", "level"),
    Series("CES0500000003", "Avg hourly earnings", "labor", "$/hour", "M", "yoy"),
    Series("ECIALLCIV", "Employment Cost Index", "labor", "index", "Q", "yoy"),
    Series("ICSA", "Initial jobless claims", "labor", "number", "W", "level"),
    Series("CCSA", "Continuing claims", "labor", "number", "W", "level"),

    # ---- Activity ---------------------------------------------------------
    Series("A191RL1Q225SBEA", "Real GDP growth (q/q ann.)", "activity", "%", "Q", "level"),
    Series("INDPRO", "Industrial production", "activity", "index 2017=100", "M", "yoy"),
    Series("RSAFS", "Retail sales", "activity", "$ millions", "M", "yoy"),
    Series("HOUST", "Housing starts", "activity", "thousands SAAR", "M", "level"),
    Series("PERMIT", "Building permits", "activity", "thousands SAAR", "M", "level"),

    # ---- Financial conditions --------------------------------------------
    Series("T10Y2Y", "Yield curve 10y-2y", "financial", "%", "D", "level"),
    Series("T10Y3M", "Yield curve 10y-3m", "financial", "%", "D", "level"),
    Series("NFCI", "Chicago Fed NFCI", "financial", "index (0=avg)", "W", "level"),
    Series("BAMLH0A0HYM2", "High-yield OAS", "financial", "%", "D", "level"),
    Series("DTWEXBGS", "Broad USD index", "financial", "index", "D", "level"),
    Series("DGS10", "10y Treasury yield", "financial", "%", "D", "level"),

    # ---- Inflation decomposition inputs (block not rendered as a grid) ----
    Series("CUSR0000SACL1E", "CPI core goods", "inflation_calc", "index", "M", "yoy"),
    Series("CUSR0000SASLE", "CPI core services", "inflation_calc", "index", "M", "yoy"),
    Series("CUSR0000SAH1", "CPI shelter", "inflation_calc", "index", "M", "yoy"),
    Series("CPIENGSL", "CPI energy", "inflation_calc", "index", "M", "yoy"),
    Series("DGDSRG3M086SBEA", "PCE goods price index", "inflation_calc", "index", "M", "yoy"),
    Series("DSERRG3M086SBEA", "PCE services price index", "inflation_calc", "index", "M", "yoy"),
    Series("IA001260M", "PCE supercore (services ex energy & housing)", "inflation_calc", "index", "M", "yoy"),
    Series("MEDCPIM159SFRBCLE", "Cleveland median CPI (12m)", "inflation_calc", "% 12-mo", "M", "level"),
    Series("TRMMEANCPIM159SFRBCLE", "Cleveland 16% trimmed-mean CPI (12m)", "inflation_calc", "% 12-mo", "M", "level"),

    # ---- Labor relationship inputs (block not rendered as a grid) --------
    Series("UNEMPLOY", "Unemployed persons", "labor_calc", "thousands", "M", "level"),
    Series("CLF16OV", "Civilian labor force", "labor_calc", "thousands", "M", "level"),
    Series("JTSJOR", "Job openings rate (JOLTS)", "labor_calc", "%", "M", "level"),

    # ---- Wages & unit labor costs (Clarida's lens; block not a grid) ------
    Series("ULCNFB", "Unit labor costs (nonfarm business)", "wages", "index", "Q", "yoy"),
    Series("OPHNFB", "Productivity (output per hour)", "wages", "index", "Q", "yoy"),
    Series("COMPNFB", "Compensation per hour", "wages", "index", "Q", "yoy"),
    Series("ECIWAG", "ECI wages & salaries", "wages", "index", "Q", "yoy"),
    Series("FRBATLWGT3MMAUMHWGO", "Atlanta Wage Growth Tracker (3m MA)", "wages", "% median", "M", "level"),

    # ---- Policy-rule inputs (not shown as standalone charts) --------------
    Series("DFEDTARU", "Fed funds target (upper)", "policy", "%", "D", "level"),
    Series("DFEDTARL", "Fed funds target (lower)", "policy", "%", "D", "level"),
    Series("FEDFUNDS", "Effective fed funds rate", "policy", "%", "M", "level"),
    Series("NROU", "Natural rate of unemployment (CBO)", "policy", "%", "Q", "level"),
    Series("GDPC1", "Real GDP", "policy", "$ bn chained", "Q", "level"),
    Series("GDPPOT", "Real potential GDP (CBO)", "policy", "$ bn chained", "Q", "level"),
]

SERIES_BY_ID: dict[str, Series] = {s.id: s for s in SERIES}

# Tabs shown in the dashboard, in order.
BLOCKS = ["inflation", "labor", "activity", "financial"]


def series_by_block(block: str) -> list[Series]:
    """Return the catalog entries belonging to a dashboard block."""
    return [s for s in SERIES if s.block == block]
