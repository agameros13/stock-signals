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
    theme.py        dark theme setup
    market.py       market overview strip
    detail.py       stock panel: chart, score, About section
    tables.py       watchlist and sector tables
    views.py        Watchlist and Browse pages, glossary
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Stock Signals", layout="wide")

from state import init_state, refresh, ss  # noqa: E402
from theme import ensure_theme_file, light_theme_notice  # noqa: E402
from market import market_overview  # noqa: E402
from views import browse_view, glossary_footer, watchlist_view  # noqa: E402

APP_DIR = Path(__file__).parent

ensure_theme_file(APP_DIR)
init_state()
light_theme_notice(APP_DIR)
market_overview()

top_l, top_r = st.columns([3, 1], vertical_alignment="center")
with top_l:
    st.segmented_control("View", ["Watchlist", "Browse"], key="view", label_visibility="collapsed")
top_r.button("Refresh", on_click=refresh, width="stretch")

if ss.view == "Watchlist":
    watchlist_view()
else:
    browse_view()

glossary_footer()
