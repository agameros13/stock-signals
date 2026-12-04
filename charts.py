"""Plotly charts: daily price with moving averages, and the 1D intraday chart."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config import LINE, MUTE, PINK, RANGES, SKY
from state import ss


def base_layout(fig, lo, hi):
    pad = (hi - lo) * 0.06 or max(abs(hi) * 0.002, 0.01)
    fig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0), showlegend=True,
                      legend=dict(orientation="h", x=0, y=-0.12, font=dict(size=13)),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      hovermode="x unified", font=dict(color=MUTE, size=13),
                      hoverlabel=dict(bgcolor="#0e2c4c", bordercolor=LINE, font=dict(color="#ffffff", size=14)),
                      yaxis=dict(side="right", gridcolor=LINE, griddash="dot", range=[lo - pad, hi + pad]),
                      xaxis=dict(showgrid=False))
    return fig


def ink():
    try:
        return "#0a2540" if st.context.theme.type == "light" else "#ffffff"
    except Exception:
        return "#ffffff"


def hhmm(ts):
    """'2:05 PM' — works on Windows too (no %-I there)."""
    return pd.Timestamp(ts).strftime("%I:%M %p").lstrip("0")


def add_area(fig, x, y, floor, color):
    """Soft fill under the price line, like the HTML version."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    fig.add_scatter(x=x, y=[floor] * len(y), line=dict(width=0), hoverinfo="skip", showlegend=False)
    fig.add_scatter(x=x, y=y, fill="tonexty", fillcolor=f"rgba({r},{g},{b},0.15)",
                    line=dict(width=0), hoverinfo="skip", showlegend=False)


def daily_chart(d, a):
    n = min(RANGES[ss.rng] + 1, len(d["closes"]))
    x = pd.to_datetime(d["dates"][-n:])
    c = d["closes"][-n:]
    lines = [(a["ind"][k][-n:], col, nm) for k, col, on, nm in
             (("s200", PINK, ss.keep200, "200-day avg"), ("s50", SKY, ss.keep50, "50-day avg")) if on]
    vals = c + [v for ys, _, _ in lines for v in ys if v is not None]
    lo, hi = min(vals), max(vals)
    fig = go.Figure()
    add_area(fig, x, c, lo - (hi - lo) * 0.06, SKY if c[-1] >= c[0] else PINK)
    for ys, col, nm in lines:
        fig.add_scatter(x=x, y=ys, line=dict(color=col, width=1.8), name=nm, hovertemplate="%{y:.2f}")
    fig.add_scatter(x=x, y=c, line=dict(color=ink(), width=2.2), name="Close",
                    mode="lines+markers" if n <= 22 else "lines", marker=dict(size=5),
                    hovertemplate="%{y:.2f}")
    base_layout(fig, lo, hi)
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    return fig


def intraday_chart(intra, pc):
    x = pd.to_datetime(intra["times"])
    c = intra["closes"]
    color = SKY if c[-1] >= pc else PINK
    fig = go.Figure()
    fig.add_hline(y=pc, line=dict(color=MUTE, dash="dash", width=1),
                  annotation_text=f"Prev close {pc:.2f}", annotation_font_color=MUTE,
                  annotation_position="top left")
    lo, hi = min(c + [pc]), max(c + [pc])
    add_area(fig, x, c, lo - (hi - lo) * 0.06, color)
    fig.add_scatter(x=x, y=c, line=dict(color=color, width=2.2), name="Price", hovertemplate="%{y:.2f}")
    base_layout(fig, lo, hi)
    day = intra["date"]
    open_t, close_t = pd.Timestamp(f"{day} 09:30"), pd.Timestamp(f"{day} 16:00")
    if x.min() >= open_t and x.max() <= close_t:  # US session: show the whole day
        fig.update_xaxes(range=[open_t, close_t])
    fig.update_xaxes(tickformat="%-I:%M %p")
    return fig


def _plan_layout(fig, height=380):
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), showlegend=True,
                      legend=dict(orientation="h", x=0, y=-0.15, font=dict(size=13)),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      hovermode="x unified", font=dict(color=MUTE, size=13),
                      hoverlabel=dict(bgcolor="#0e2c4c", bordercolor=LINE, font=dict(color="#ffffff", size=14)),
                      yaxis=dict(side="right", gridcolor=LINE, griddash="dot"), xaxis=dict(showgrid=False))
    return fig


def plan_chart(proj):
    """Fan chart: the middle outcome, with shaded bands for likely and wider ranges."""
    x, p = proj["years"], proj["pct"]
    fig = go.Figure()
    fig.add_scatter(mode="lines", x=x, y=p[90], line=dict(width=0), hoverinfo="skip", showlegend=False)
    fig.add_scatter(mode="lines", x=x, y=p[10], fill="tonexty", fillcolor="rgba(143,211,255,0.12)", line=dict(width=0),
                    name="8 in 10 outcomes", hoverinfo="skip")
    fig.add_scatter(mode="lines", x=x, y=p[75], line=dict(width=0), hoverinfo="skip", showlegend=False)
    fig.add_scatter(mode="lines", x=x, y=p[25], fill="tonexty", fillcolor="rgba(143,211,255,0.25)", line=dict(width=0),
                    name="Middle half", hoverinfo="skip")
    fig.add_scatter(mode="lines", x=x, y=p[90], line=dict(color=SKY, width=1, dash="dot"), name="Good case (top 10%)",
                    hovertemplate="$%{y:,.0f}")
    fig.add_scatter(mode="lines", x=x, y=p[50], line=dict(color=ink(), width=3), name="Middle outcome",
                    hovertemplate="$%{y:,.0f}")
    fig.add_scatter(mode="lines", x=x, y=p[10], line=dict(color=PINK, width=1, dash="dot"), name="Bad case (bottom 10%)",
                    hovertemplate="$%{y:,.0f}")
    fig.add_scatter(mode="lines", x=x, y=proj["contributed"], line=dict(color=MUTE, width=2, dash="dash"),
                    name="Money you put in", hovertemplate="$%{y:,.0f}")
    _plan_layout(fig, 400)
    fig.update_yaxes(tickprefix="$", tickformat="~s")
    fig.update_xaxes(ticksuffix="y", dtick=1 if len(x) <= 16 else 5)
    return fig


def model_test_chart(fc):
    """What the model predicted vs what actually happened, on years it never trained on."""
    x = pd.to_datetime(fc["test_dates"])
    fig = go.Figure()
    fig.add_scatter(mode="lines", x=x, y=[v * 100 for v in fc["test_actual"]], line=dict(color=MUTE, width=1),
                    name="What actually happened", hovertemplate="%{y:.1f}%")
    fig.add_scatter(mode="lines", x=x, y=[v * 100 for v in fc["test_pred"]], line=dict(color=SKY, width=2.2),
                    name="What the model predicted", hovertemplate="%{y:.1f}%")
    fig.add_hline(y=0, line=dict(color=LINE, width=1))
    _plan_layout(fig, 300)
    fig.update_yaxes(ticksuffix="%", title_text="Next-month return")
    return fig


def importance_chart(importance):
    items = sorted(importance.items(), key=lambda kv: kv[1])
    fig = go.Figure(go.Bar(x=[v * 100 for _, v in items], y=[k for k, _ in items], orientation="h",
                           marker_color=SKY, hovertemplate="%{x:.0f}%<extra></extra>"))
    _plan_layout(fig, 340)
    fig.update_layout(showlegend=False, hovermode="closest")
    fig.update_yaxes(side="left", showgrid=False)
    fig.update_xaxes(ticksuffix="%", gridcolor=LINE, griddash="dot", title_text="How much the model relied on it")
    return fig
