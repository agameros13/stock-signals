"""
Stock Signal Tracker (Streamlit + yfinance)

Run it:
    pip install -r requirements.txt
    streamlit run app.py

Prices come from Yahoo Finance through yfinance, so no API key is needed.
Scores are technical signals, not predictions, and not financial advice.

Code layout (all files sit next to each other):
    app.py          this file: puts the page together
    config.py       colours, ranges, sectors, market symbols
    data.py         Yahoo Finance downloads (cached)
    indicators.py   moving averages, RSI, MACD, signal score, back-test
    glossary.py     definitions shown when a term is tapped
    state.py        watchlist saving (WatchlistStore), selections, button actions
    charts.py       Plotly charts
    theme.py        themes (Midnight, Graphite, Daylight, Sand), smooth scrolling
    market.py       market overview strip (Home tab)
    forecast.py     XGBoost next-month forecast and its out-of-sample test
    planner.py      wealth projection (Monte Carlo simulation)
    plan_view.py    My Plan tab
    plan_math.py    the formulas behind My Plan, step by step
    detail.py       stock panel: chart, score, About section
    tables.py       watchlist and sector tables
    views.py        Home and Browse pages, glossary
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Stock Signals", layout="wide")

from plan_view import plan_view  # noqa: E402
from state import VIEWS, init_state, refresh, ss  # noqa: E402
from theme import apply_theme, ensure_theme_file, inject_css, theme_picker  # noqa: E402
from views import browse_view, glossary_footer, home_view  # noqa: E402

APP_DIR = Path(__file__).parent

ensure_theme_file(APP_DIR)
inject_css()
init_state()
apply_theme()

top_l, top_m, top_r = st.columns([4, 1, 1], vertical_alignment="center")
with top_l:
    st.segmented_control("Page", VIEWS, key="view", label_visibility="collapsed")
top_m.button("Refresh", on_click=refresh, width="stretch")
with top_r:
    theme_picker()

if ss.view == "Home":
    home_view()
elif ss.view == "Browse":
    browse_view()
else:
    plan_view()

glossary_footer()
