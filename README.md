# US Fed Monitor

An interactive dashboard for monitoring the US economy through the lens of the
Federal Reserve's dual mandate (maximum employment + ~2% core PCE), and for
benchmarking the current funds rate against monetary policy rules.

## What it does (v1)

- Pulls the key macro series from **FRED** (one free API key).
- Tracks inflation, labor, activity and financial conditions.
- Computes **Taylor (1993)**, **balanced-approach** and **inertial** policy-rule
  prescriptions and compares them to the current funds-rate target — the gap is
  the signal for "what should the Fed do".

Deferred to v2: market-implied rate path (cut/hold/hike probabilities) and the
SEP dot-plot overlay.

## Setup

1. **Add your FRED key.** Copy the example env file and paste your key:

   ```bash
   cd fed-monitor
   cp .env.example .env
   # then edit .env and set FRED_API_KEY=<your key>
   ```

2. **Install dependencies** (a virtual environment is recommended):

   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Run the dashboard** from the project root:

   ```bash
   streamlit run src/dashboard/app.py
   ```

## Project layout

```
fed-monitor/
├── src/
│   ├── config.py          # FRED series catalog + policy parameters
│   ├── cache.py           # parquet caching layer
│   ├── ingest/            # data sources (fred.py; market_path/fomc = v2)
│   ├── transform/         # indicators.py, policy_rules.py
│   └── dashboard/app.py   # Streamlit app
├── data/                  # cached series (gitignored)
└── requirements.txt
```

See `CLAUDE.md` for working conventions, data gotchas, and the roadmap.
