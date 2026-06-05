# CLAUDE.md — US Fed Monitor

Project-specific guidance for working in this repo. (Global profile/preferences
live in the user's `~/.claude/CLAUDE.md`.)

## Goal

Monitor the US economy to answer two questions: **what *should* the Fed do with
rates** (dual mandate: maximum employment + ~2% core PCE), and **what is the
most likely future decision**. The analytical anchor is a policy-rule benchmark
(Taylor and variants) compared against the current funds rate.

## Stack & how to run

- **Python**, dashboard in **Streamlit**, charts in **Plotly**, data via
  **FRED** (`fredapi`). Data cached to parquet under `data/`.
- Run from the project root: `streamlit run src/dashboard/app.py`.
- Secrets: `FRED_API_KEY` in `fed-monitor/.env` (gitignored; template in
  `.env.example`). Never commit the key.

## Architecture (keep the layers separate)

```
ingest/   pull raw series  ──>  transform/  compute indicators & rules  ──>  dashboard/  render
```

- `config.py` is the **single source of truth** for tracked series. Add a new
  indicator by appending a `Series(...)` to the `SERIES` catalog with the
  correct `block`, `freq`, and `transform`. The generic grid (`render_block`,
  used by the **Activity** and **Financial** tabs) picks it up automatically.
- The **Inflation**, **Labor** and **Policy Rules** tabs are *custom-integrated*
  (multi-line/relationship charts), not auto-grids. Build their charts through
  `dashboard/charts.py` (shared styling: recession shading, reference lines,
  `multiline`) — don't hand-roll `go.Figure` styling in the app.
- Labor relationships (θ = v/u, FERU = √(u·v), gap) live in `transform/labor.py`;
  the `labor_calc` block holds their raw inputs (not rendered as a grid).
- Policy-rule paths: `policy_rules.historical_prescriptions` (backcast vs actual
  fed funds, no assumptions) and `forward_path` (2-year linear-glide scenario).
- All FRED access goes through `ingest/fred.get_series()` so caching stays
  centralized. Don't call `fredapi` directly from the dashboard.
- Imports are absolute (`from src... import ...`); `app.py` puts the project
  root on `sys.path` so `streamlit run` works.

## Data gotchas (verify before trusting a series)

This mirrors the user's `bcb-series` discipline — **always sanity-check a new
FRED series' scale, frequency and coverage before wiring it in**:

- **Index vs rate:** price indices (PCEPILFE, CPI, PPI) need a `yoy` transform;
  Dallas/Atlanta/Cleveland series like trimmed-mean PCE are *already* 12-month
  percentages — don't double-transform.
- **Frequency mismatch:** rule inputs mix monthly (Core PCE, unemployment) and
  quarterly (NROU, GDP/potential). `apply_transform` annualizes using the
  series' native `freq`; set it correctly in the catalog.
- **Fed-bank series IDs are easy to get wrong** (long alphanumeric codes).
  Confirm on fred.stlouisfed.org before adding.
- **ISM PMIs are not freely on FRED** (discontinued). Left out of v1.

## Inflation decomposition framework

Follow the Fed's own lens (Powell's Nov-2022 "three buckets", as tracked by
Timiraos): split **core** into **core goods · housing/shelter · supercore**
(core services ex-housing). Supercore is Powell's "most important category".

- PCE supercore = `IA001260M` (services ex energy & housing); show 3m/6m
  annualized + y/y (the standard presentation).
- The Core CPI contribution bars (`core_contribution_bars` in the app) weight
  goods/shelter by their share of core (`config.CPI_CORE_WEIGHTS`, ~2024 BLS
  relative importance) and take supercore as the **residual**, so the stacked
  bars sum exactly to core. **Refresh those weights from BLS yearly.**
- Stacked/contribution charts go through `charts.stacked_bar` (barmode
  "relative" so negative contributions, e.g. goods deflation, stack correctly).

## Policy rules (see `transform/policy_rules.py`)

Rules take the activity gap as an **output-gap %** (positive = above potential):

- Taylor (1993): `i = r* + π + 0.5(π − π*) + 0.5·gap`
- Balanced approach: gap coefficient `1.0`
- Inertial: `ρ·i_{t-1} + (1−ρ)·i_prescribed`

Convert an unemployment gap to output-gap equivalent via Okun (`OKUN_COEF=2.0`).
`r*`, `ρ` and the gap source are dashboard sliders; defaults in `config.py`.

## Roadmap

- **v2:** market-implied path (`ingest/market_path.py`) — Atlanta Fed Market
  Probability Tracker first; fed funds futures or Bloomberg later. SEP dot-plot
  scrape (`ingest/fomc.py`) for the rule-vs-dots-vs-market comparison.
- **Later:** scheduled refresh/email brief; optional reaction-function model
  (ordered probit on hike/hold/cut).

## Conventions

- Keep functions small and pure in `transform/`; side effects (I/O, caching)
  stay in `ingest/`/`cache.py`.
- Surface bad series loudly in the dashboard (warn per-chart) rather than
  failing the whole app.
