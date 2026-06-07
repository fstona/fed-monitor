"""US Fed Monitor -- Streamlit dashboard.

Run from the project root:
    streamlit run src/dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# Make the project importable when launched via `streamlit run`.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import config
from src.dashboard import charts
from src.ingest import fred
from src.transform import indicators, labor, policy_rules

st.set_page_config(page_title="US Fed Monitor", page_icon="🏦", layout="wide")


# --- Cached data access ----------------------------------------------------
@st.cache_data(ttl=60 * 60)
def load(series_id: str) -> pd.Series:
    return fred.get_series(series_id)


@st.cache_data(ttl=60 * 60)
def labor_frame() -> pd.DataFrame:
    return labor.labor_market_frame()


def yoy(series_id: str, periods: int = 12) -> pd.Series:
    return indicators.yoy(load(series_id), periods)


# --- Point-in-time helpers (CBO series run to ~2036; align to data date) ---
def core_pce_yoy() -> float:
    return float(yoy("PCEPILFE").dropna().iloc[-1])


def current_target_midpoint() -> float:
    return float((load("DFEDTARU").iloc[-1] + load("DFEDTARL").iloc[-1]) / 2)


def value_asof(series_id: str, date) -> float:
    return float(load(series_id).asof(pd.Timestamp(date)))


def unemployment_gap_inputs() -> tuple[float, float, float]:
    u_series = load("UNRATE")
    u = float(u_series.iloc[-1])
    u_star = value_asof("NROU", u_series.index[-1])
    return u, u_star, policy_rules.unemployment_to_output_gap(u, u_star)


def output_gap_inputs() -> tuple[float, float]:
    gdp_series = load("GDPC1")
    gdp = float(gdp_series.iloc[-1])
    return gdp, policy_rules.output_gap(gdp, value_asof("GDPPOT", gdp_series.index[-1]))


# --- Generic grid (used only for Activity / Financial) ---------------------
def plot_series(spec: config.Series, years: int = 12) -> None:
    s = indicators.apply_transform(load(spec.id), spec.transform, spec.freq).dropna()
    if len(s):
        s = s.loc[s.index >= s.index[-1] - pd.DateOffset(years=years)]
    suffix = {"yoy": " (y/y %)", "mom_diff": " (Δ)",
              "ann3m": " (3m ann. %)", "ann6m": " (6m ann. %)"}.get(
        spec.transform, f" ({spec.units})" if spec.units else "")
    fig = charts.base_fig(f"{spec.label}{suffix}")
    fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines", name=spec.label))
    charts.add_recession_shading(fig, str(s.index[0].date()) if len(s) else None)
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Latest: {s.iloc[-1]:,.2f} ({s.index[-1]:%b %Y}) · FRED: {spec.id}")


def render_block(block: str) -> None:
    cols = st.columns(2)
    for i, spec in enumerate(config.series_by_block(block)):
        with cols[i % 2]:
            try:
                plot_series(spec)
            except Exception as exc:  # noqa: BLE001
                st.warning(f"Could not load {spec.id} ({spec.label}): {exc}")


# --- Overview --------------------------------------------------------------
def tab_overview() -> None:
    st.subheader("Where the Fed stands today")
    try:
        mid = current_target_midpoint()
        pce = core_pce_yoy()
        u, u_star, gap = unemployment_gap_inputs()
        lf = labor_frame().iloc[-1]
        recession = load(charts.RECESSION).iloc[-1] == 1
        rx = policy_rules.compute(pce, gap, mid, r_star=config.DEFAULT_R_STAR)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Funds rate (target mid)", f"{mid:.2f}%")
        c2.metric("Core PCE (y/y)", f"{pce:.2f}%", f"{pce - config.INFLATION_TARGET:+.2f} vs 2%")
        c3.metric("Labor tightness θ (v/u)", f"{lf['tightness']:.2f}",
                  f"{lf['tightness'] - 1:+.2f} vs full-emp.")
        c4.metric("Unemployment gap (u−u*)", f"{lf['gap']:+.2f} pp",
                  "slack" if lf["gap"] > 0 else "tight", delta_color="off")

        st.markdown(
            f"Core PCE **{pce:.2f}%**, unemployment **{u:.1f}%** (CBO u\\* ≈ {u_star:.1f}%), "
            f"NBER recession: **{'yes' if recession else 'no'}**. Policy rules prescribe:"
        )
        d1, d2, d3 = st.columns(3)
        d1.metric("Taylor (1993)", f"{rx.taylor:.2f}%", f"{rx.taylor - mid:+.2f} vs now")
        d2.metric("Balanced approach", f"{rx.balanced:.2f}%", f"{rx.balanced - mid:+.2f} vs now")
        d3.metric("Inertial", f"{rx.inertial:.2f}%", f"{rx.inertial - mid:+.2f} vs now")
        st.caption("Positive 'vs now' = rule wants a higher rate than the Fed's current "
                   "target (policy looks loose vs the rule). Tune assumptions in Policy Rules.")
    except Exception as exc:  # noqa: BLE001
        st.error(f"Overview could not be built: {exc}")


# --- Inflation (integrated) ------------------------------------------------
def tab_inflation() -> None:
    st.subheader("Inflation — is it converging to 2%?")
    target = [(config.INFLATION_TARGET, "2% target")]
    try:
        realized = {
            "Core PCE": yoy("PCEPILFE"), "Headline PCE": yoy("PCEPI"),
            "Core CPI": yoy("CPILFESL"), "Headline CPI": yoy("CPIAUCSL"),
        }
        st.plotly_chart(charts.multiline("Realized inflation (y/y %)", realized,
                        "%", start="2015-01-01", hlines=target), use_container_width=True)

        # Underlying inflation — trimmed-mean / median gauges (Chair Warsh's lens).
        underlying = {
            "Core PCE (traditional)": yoy("PCEPILFE"),
            "Core CPI (traditional)": yoy("CPILFESL"),
            "Dallas Trimmed-mean PCE ★": load("PCETRIM12M159SFRBDAL"),
            "Cleveland Median CPI": load("MEDCPIM159SFRBCLE"),
            "Cleveland 16% Trimmed CPI": load("TRMMEANCPIM159SFRBCLE"),
            "Atlanta Sticky Core CPI": load("CORESTICKM159SFRBATL"),
        }
        st.plotly_chart(charts.multiline(
            "Underlying inflation — trimmed-mean & median gauges (★ = Chair Warsh's preferred)",
            underlying, "%", start="2015-01-01", hlines=target), use_container_width=True)
        st.caption("Trimmed-mean and median measures drop the most extreme price moves each "
                   "month to expose the central trend — Chair Warsh's preferred lens (Dallas "
                   "trimmed-mean PCE, ★). They read ~2.3–2.9% vs traditional core ~3.0–3.3%, but "
                   "note they *understated* the 2021–22 surge by trimming the early outliers.")

        # Short-term pressure (3m SAAR) vs the slower y/y / 6m gauges.
        core_pce, core_cpi = load("PCEPILFE"), load("CPILFESL")
        c1, c2 = st.columns(2)
        with c1:
            saar = {
                "Core PCE — 3m SAAR": indicators.annualized(core_pce, 3, "M"),
                "Core CPI — 3m SAAR": indicators.annualized(core_cpi, 3, "M"),
            }
            st.plotly_chart(charts.multiline("Short-term pressure — 3-month annualized (SAAR)",
                            saar, "%", start="2021-01-01", hlines=target), use_container_width=True)
        with c2:
            momentum = {
                "Core PCE y/y": indicators.yoy(core_pce, 12),
                "Core PCE 6m ann.": indicators.annualized(core_pce, 6, "M"),
                "Core PCE 3m ann.": indicators.annualized(core_pce, 3, "M"),
            }
            st.plotly_chart(charts.multiline("Core PCE momentum cascade", momentum, "%",
                            start="2021-01-01", hlines=target), use_container_width=True)
        st.caption("The 3-month SAAR is the most timely read on inflationary pressure — it "
                   "turns months before the 12-month rate. Core excludes food & energy by "
                   "construction, so oil shows up in the *headline-vs-core wedge* below, not here.")

        # Powell's three-bucket decomposition (contributions sum to core).
        st.markdown("**Where is core inflation coming from? — Powell's three buckets**")
        st.plotly_chart(core_contribution_bars(), use_container_width=True)
        st.caption("Each bar splits core CPI (y/y) into core goods, shelter, and supercore "
                   "(core services ex-shelter) — Powell's framework, which Timiraos tracks. "
                   "Contributions = component y/y × its share of core; supercore is the residual "
                   "so bars sum to the black core line. Goods went *negative* (deflation) post-2022; "
                   "the stubborn part is now shelter + supercore.")

        # Supercore (the Fed's most-watched category) + the energy/oil wedge.
        s1, s2 = st.columns(2)
        with s1:
            sc = load("IA001260M")
            supercore = {
                "Supercore y/y": indicators.yoy(sc, 12),
                "Supercore 6m ann.": indicators.annualized(sc, 6, "M"),
                "Supercore 3m ann.": indicators.annualized(sc, 3, "M"),
            }
            st.plotly_chart(charts.multiline(
                "Supercore — PCE services ex energy & housing (Powell's key bucket)",
                supercore, "%", start="2019-01-01", hlines=target), use_container_width=True)
        with s2:
            wedge = {
                "Headline CPI": yoy("CPIAUCSL"), "Core CPI": yoy("CPILFESL"),
                "Energy (oil pass-through)": yoy("CPIENGSL"),
            }
            st.plotly_chart(charts.multiline("Energy & the headline-vs-core wedge", wedge, "%",
                            start="2015-01-01", hlines=target), use_container_width=True)

        expectations = {
            "5y5y forward (market)": load("T5YIFR"),
            "UMich 1y (survey)": load("MICH"),
            "Trimmed-mean PCE": load("PCETRIM12M159SFRBDAL"),
        }
        st.plotly_chart(charts.multiline("Expectations & underlying", expectations, "%",
                        start="2015-01-01", hlines=target), use_container_width=True)
    except Exception as exc:  # noqa: BLE001
        st.error(f"Inflation tab could not be built: {exc}")


def core_contribution_bars(quarters: int = 12) -> go.Figure:
    """Core CPI (y/y) split into Powell's three buckets, as stacked contributions.

    Goods and shelter contributions use their approximate share of core; the
    supercore bucket is the residual, so the three bars sum exactly to core CPI.
    """
    w = config.CPI_CORE_WEIGHTS
    core = indicators.yoy(load("CPILFESL"), 12)
    contrib = pd.DataFrame({
        "Core goods": w["goods"] * indicators.yoy(load("CUSR0000SACL1E"), 12),
        "Shelter": w["shelter"] * indicators.yoy(load("CUSR0000SAH1"), 12),
    })
    contrib["Supercore (services ex-shelter)"] = core - contrib.sum(axis=1)
    contrib = contrib.dropna().resample("QE").last().tail(quarters)
    labels = [f"{d.year}Q{d.quarter}" for d in contrib.index]
    contrib.index = labels
    total = pd.Series(contrib.sum(axis=1).values, index=labels)
    return charts.stacked_bar("Core CPI contributions (y/y, by quarter)",
                              contrib, total, "ppt of core inflation")


# --- Labor (relationships) -------------------------------------------------
def tab_labor() -> None:
    st.subheader("Labor market — tightness, not just the unemployment rate")
    try:
        df = labor_frame()
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(charts.multiline(
                "Unemployment rate vs vacancy rate (the inputs to θ)",
                {"Unemployment u": df["u"], "Vacancy rate v": df["v"]},
                "% of labor force", start="2001-01-01"), use_container_width=True)
        with c2:
            st.plotly_chart(charts.multiline(
                "Labor market tightness θ = v/u", {"θ (vacancies per unemployed)": df["tightness"]},
                "ratio", start="2001-01-01", hlines=[(1.0, "θ = 1 (full employment)")]),
                use_container_width=True)

        q1, q2 = st.columns(2)
        with q1:
            st.plotly_chart(charts.multiline(
                "Quits & job-openings rates — voluntary churn = confidence",
                {"Quits rate": load("JTSQUR"), "Job-openings rate": load("JTSJOR")},
                "% ", start="2001-01-01"), use_container_width=True)
        with q2:
            st.plotly_chart(charts.multiline(
                "Unemployment vs FERU (u* = √(u·v))",
                {"Unemployment u": df["u"], "FERU u*": df["feru"]},
                "%", start="2001-01-01"), use_container_width=True)

        g1, g2 = st.columns(2)
        with g1:
            st.plotly_chart(charts.multiline(
                "Unemployment gap (u − u*)", {"gap": df["gap"]}, "pp",
                start="2001-01-01", hlines=[(0.0, "efficient (gap = 0)")]),
                use_container_width=True)
        with g2:
            st.plotly_chart(beveridge_curve(df), use_container_width=True)

        last = df.iloc[-1]
        quits = load("JTSQUR")
        st.caption(
            f"Latest ({df.index[-1]:%b %Y}): θ = {last['tightness']:.2f}, "
            f"u = {last['u']:.2f}%, v = {last['v']:.2f}%, FERU = {last['feru']:.2f}%, "
            f"gap = {last['gap']:+.2f}pp, quits = {quits.iloc[-1]:.1f}% "
            f"(vs ~2.3% at the 2022 peak). θ above 1, a negative gap, and a high quits "
            f"rate all signal a tight market; falling quits flag cooling."
        )

        # --- Wages & unit labor costs (Clarida's lens) --------------------
        st.markdown("**Wages & unit labor costs — the supercore driver (Clarida's lens)**")
        w1, w2 = st.columns(2)
        with w1:
            wages = {
                "ECI total comp (y/y)": yoy("ECIALLCIV", 4),
                "ECI wages & salaries (y/y)": yoy("ECIWAG", 4),
                "Atlanta Wage Tracker (median)": load("FRBATLWGT3MMAUMHWGO"),
                "Avg hourly earnings (y/y)": yoy("CES0500000003", 12),
            }
            st.plotly_chart(charts.multiline("Wage growth is decelerating", wages, "%",
                            start="2015-01-01"), use_container_width=True)
        with w2:
            ulc = {
                "Compensation/hour (y/y)": yoy("COMPNFB", 4),
                "Productivity (y/y)": yoy("OPHNFB", 4),
                "Unit labor costs (y/y)": yoy("ULCNFB", 4),
                "Supercore PCE (y/y)": indicators.yoy(load("IA001260M"), 12),
            }
            st.plotly_chart(charts.multiline(
                "Unit labor costs vs supercore (ULC = comp − productivity)", ulc, "%",
                start="2015-01-01", hlines=[(config.INFLATION_TARGET, "2% target")]),
                use_container_width=True)
        st.caption(
            "Clarida's point (New-Keynesian Phillips Curve): inflation tracks **unit labor "
            "costs** — wages net of productivity — not raw wages. Wage growth eased to ~3.6%, "
            "but with productivity ~2.8% ULC is only ~0.5–2%, consistent with 2% inflation. "
            "Supercore is the most labor-intensive bucket, so it should follow ULC down as the "
            "labor market rebalances."
        )
    except Exception as exc:  # noqa: BLE001
        st.error(f"Labor tab could not be built: {exc}")


def beveridge_curve(df: pd.DataFrame) -> go.Figure:
    fig = charts.base_fig("Beveridge curve", "Vacancy rate v (%)")
    fig.update_layout(hovermode="closest")
    color = df.index.year + (df.index.month - 1) / 12
    fig.add_trace(go.Scatter(
        x=df["u"], y=df["v"], mode="markers+lines",
        marker=dict(size=5, color=color, colorscale="Viridis",
                    showscale=True, colorbar=dict(title="Year")),
        line=dict(width=0.5, color="lightgray"), name="path", showlegend=False))
    last = df.iloc[-1]
    fig.add_trace(go.Scatter(x=[last["u"]], y=[last["v"]], mode="markers+text",
                  marker=dict(size=12, color="#c00000"),
                  text=[f"{df.index[-1]:%b %Y}"], textposition="top center", name="latest"))
    lim = [0, max(df["u"].max(), df["v"].max()) * 1.1]
    fig.add_trace(go.Scatter(x=lim, y=lim, mode="lines",
                  line=dict(dash="dot", color="gray"), name="v = u (θ = 1)"))
    fig.update_xaxes(title="Unemployment rate u (%)")
    return fig


# --- Policy rules (paths) --------------------------------------------------
def tab_policy_rules() -> None:
    st.subheader("Policy-rule benchmark — where rules say the rate should be")
    st.sidebar.header("Rule parameters")
    r_star = st.sidebar.slider("Neutral real rate r* (%)", 0.0, 2.5, config.DEFAULT_R_STAR, 0.25)
    rho = st.sidebar.slider("Inertia ρ", 0.0, 0.95, config.DEFAULT_RHO, 0.05)

    try:
        pce = core_pce_yoy()
        mid = current_target_midpoint()
        u, u_star, _ = unemployment_gap_inputs()

        # 1) Have the rules tracked the Fed? (no assumptions needed)
        hist = policy_rules.historical_prescriptions(
            yoy("PCEPILFE"), load("UNRATE"), load("NROU"), load("FEDFUNDS"),
            r_star=r_star, start="2015-01-01")
        fig_h = charts.multiline("Actual fed funds vs rule prescriptions (history)", {
            "Effective fed funds": hist["ff"],
            "Taylor (1993)": hist["taylor"],
            "Balanced approach": hist["balanced"],
        }, "%", start="2015-01-01")
        st.plotly_chart(fig_h, use_container_width=True)

        # 2) Forward scenario (next 2 years)
        st.markdown("**Forward path — your 2-year scenario**")
        s1, s2 = st.columns(2)
        infl_term = s1.slider("Core PCE in 2 years (%)", 1.0, 5.0, 2.0, 0.1)
        u_term = s2.slider("Unemployment in 2 years (%)", 3.0, 8.0, round(u_star, 1), 0.1)

        fwd = policy_rules.forward_path(
            inflation_now=pce, inflation_terminal=infl_term,
            u_now=u, u_terminal=u_term, u_star=u_star, ff_now=mid,
            quarters=8, r_star=r_star, rho=rho)

        ff = load("FEDFUNDS")
        ff = ff[ff.index >= ff.index[-1] - pd.DateOffset(years=3)]
        today = pd.Timestamp.today().normalize()
        fig_f = charts.base_fig("Fed funds: actual vs rule-implied path (next 2 years)", "%")
        fig_f.add_trace(go.Scatter(x=ff.index, y=ff.values, mode="lines",
                        name="Effective FF (actual)", line=dict(color="black", width=3)))
        for col, label in [("taylor", "Taylor"), ("balanced", "Balanced"), ("inertial", "Inertial")]:
            path = pd.concat([pd.Series({today: mid}), fwd[col]])
            fig_f.add_trace(go.Scatter(x=path.index, y=path.values, mode="lines",
                            name=f"{label} (implied)", line=dict(dash="dash")))
        st.plotly_chart(fig_f, use_container_width=True)
        st.caption("Forward lines apply each rule to a **linear glide** of inflation and "
                   "unemployment to your 2-year assumptions — a scenario, not a forecast. "
                   "The inertial path respects the Fed's gradualism (ρ smoothing).")
    except Exception as exc:  # noqa: BLE001
        st.error(f"Policy rules could not be computed: {exc}")


def main() -> None:
    st.title("🏦 US Fed Monitor")
    if not config.FRED_API_KEY:
        st.error("FRED_API_KEY not set. Copy `.env.example` to `.env` and add your key, then rerun.")
        st.stop()

    tabs = st.tabs(["Overview", "Inflation", "Labor", "Activity", "Financial", "Policy Rules"])
    with tabs[0]:
        tab_overview()
    with tabs[1]:
        tab_inflation()
    with tabs[2]:
        tab_labor()
    with tabs[3]:
        render_block("activity")
    with tabs[4]:
        render_block("financial")
    with tabs[5]:
        tab_policy_rules()


if __name__ == "__main__":
    main()
