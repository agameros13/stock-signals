"""
Stock Signal Tracker (Streamlit + yfinance)

Run it:
    pip install -r requirements.txt
    streamlit run app.py

Prices come from Yahoo Finance through yfinance, so no API key is needed.
Scores are technical signals, not predictions, and not financial advice.

Code layout:
    app.py                      this file: puts the page together
    stocktracker/config.py      colours, ranges, sectors, market symbols
    stocktracker/data.py        Yahoo Finance downloads (cached)
    stocktracker/indicators.py  moving averages, RSI, MACD, signal score, back-test
    stocktracker/glossary.py    definitions shown when a term is tapped
    stocktracker/state.py       watchlist saving, selections, button actions
    stocktracker/charts.py      Plotly charts
    stocktracker/theme.py       dark theme setup
    stocktracker/ui/market.py   market overview strip
    stocktracker/ui/detail.py   stock panel: chart, score, About section
    stocktracker/ui/tables.py   watchlist and sector tables
    stocktracker/ui/views.py    Watchlist and Browse pages, glossary
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Stock Signals", layout="wide")

from stocktracker.state import init_state, refresh, ss  # noqa: E402
from stocktracker.theme import ensure_theme_file, light_theme_notice  # noqa: E402
from stocktracker.ui.market import market_overview  # noqa: E402
from stocktracker.ui.views import browse_view, glossary_footer, watchlist_view  # noqa: E402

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
