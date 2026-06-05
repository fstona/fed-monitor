"""Shared Plotly styling so every chart looks like part of one dashboard.

Conventions (inspired by pascalmichaillat.org/dashboard): clean white template,
NBER recession shading, dotted reference lines, unified hover. Build charts via
``multiline`` / ``base_fig`` rather than hand-rolling ``go.Figure`` in the app.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.ingest import fred

# Consistent, colour-blind-friendly series palette.
PALETTE = ["#1f4e79", "#c00000", "#2e8b57", "#d98c00", "#6a3d9a", "#888888"]
RECESSION = "USREC"  # NBER recession indicator (monthly, 1 = recession)


def base_fig(title: str, yaxis_title: str = "") -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        # Title pinned top-left; extra top margin leaves room for the legend
        # to sit *below* the title rather than overlapping it.
        title=dict(text=title, x=0, xanchor="left", y=0.97, yanchor="top",
                   font=dict(size=14)),
        height=380,
        margin=dict(l=10, r=10, t=78, b=10),
        yaxis_title=yaxis_title,
        hovermode="x unified",
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, xanchor="left"),
        colorway=PALETTE,
    )
    return fig


def stacked_bar(title: str, contributions: pd.DataFrame, total: pd.Series | None = None,
                yaxis_title: str = "") -> go.Figure:
    """Stacked contribution bars (uses 'relative' mode so negatives stack correctly).

    ``contributions`` columns are component contributions that sum to the
    aggregate; pass ``total`` to overlay the aggregate as a check line.
    """
    fig = base_fig(title, yaxis_title)
    fig.update_layout(barmode="relative", bargap=0.15)
    for col in contributions.columns:
        fig.add_trace(go.Bar(x=contributions.index, y=contributions[col], name=col))
    if total is not None:
        fig.add_trace(go.Scatter(x=total.index, y=total.values, mode="markers+lines",
                      name="Core (total)", line=dict(color="black", width=2),
                      marker=dict(size=6)))
    return fig


def _recession_spans(start: str | None) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    rec = fred.get_series(RECESSION)
    if start:
        rec = rec[rec.index >= pd.Timestamp(start)]
    spans, run_start, prev = [], None, False
    for date, val in rec.items():
        on = val == 1
        if on and not prev:
            run_start = date
        elif not on and prev:
            spans.append((run_start, date))
        prev = on
    if prev and run_start is not None:
        spans.append((run_start, rec.index[-1]))
    return spans


def add_recession_shading(fig: go.Figure, start: str | None = None) -> None:
    for x0, x1 in _recession_spans(start):
        fig.add_vrect(x0=x0, x1=x1, fillcolor="gray", opacity=0.12, line_width=0)


def add_hline(fig: go.Figure, y: float, text: str, color: str = "gray") -> None:
    fig.add_hline(
        y=y, line_dash="dot", line_color=color,
        annotation_text=text, annotation_position="top left",
    )


def multiline(
    title: str,
    series_map: dict[str, pd.Series],
    yaxis_title: str = "",
    start: str | None = None,
    hlines: list[tuple[float, str]] | None = None,
    recession: bool = True,
) -> go.Figure:
    """Plot several series on one set of axes (the 'integrated' chart)."""
    fig = base_fig(title, yaxis_title)
    for label, s in series_map.items():
        s = s.dropna()
        if start:
            s = s[s.index >= pd.Timestamp(start)]
        fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines", name=label))
    if recession:
        add_recession_shading(fig, start)
    for y, txt in (hlines or []):
        add_hline(fig, y, txt)
    return fig
