"""The Home and Browse pages and the glossary footer. (My Plan lives in plan_view.py.)"""
from __future__ import annotations

import streamlit as st

from config import SECTORS
from data import search
from glossary import TERMS, define
from state import add_ticker, pick, ss
from detail import detail
from market import market_overview
from tables import selected_from, show_table, table_rows


def home_view():
    market_overview()
    with st.spinner("Loading prices…"):
        wdf = table_rows(ss.watch)
    tapped = selected_from(wdf, "wt")
    if tapped:
        ss.wsel = tapped
    if ss.wsel:
        detail(ss.wsel, "w")
    with st.container(border=True):
        st.subheader("Your favorite stocks")
        with st.form("add_form", clear_on_submit=False, border=False):
            f1, f2 = st.columns([3, 1], vertical_alignment="bottom")
            f1.text_input("Add ticker", key="add_in", placeholder="e.g. NVDA", label_visibility="collapsed")
            f2.form_submit_button("Add", on_click=add_ticker, width="stretch")
        if wdf.empty:
            st.write("No favorites yet. Add a ticker above, or find one in Browse and tap ☆ Add to favorites.")
        else:
            show_table(wdf, "wt", ["Ticker", "Name", "Price", "Chg $", "Chg %", "Signal", "Score", "RSI"])


def browse_view():
    with st.spinner("Loading sector…"):
        cdf = table_rows([s for s, _ in SECTORS[ss.sector]])
    tapped = selected_from(cdf, f"ct_{ss.sector}")
    if tapped:
        ss.bsel = tapped
    if ss.bsel:
        detail(ss.bsel, "b")
    else:
        st.info("Search for a stock or tap one in a sector list to see its chart and signal.")

    with st.container(border=True):
        st.subheader("Search any stock")
        q = st.text_input("Search", placeholder="Company or ticker, e.g. Netflix", label_visibility="collapsed")
        if q.strip():
            results = search(q.strip())
            if results is None:
                st.warning("Search isn't reachable right now. Try again in a moment.")
            elif not results:
                st.write(f"No stocks match “{q}”.")
            for i, r in enumerate(results or []):
                st.button(f"**{r['symbol']}** · {r['name']} · {r['exch']}", key=f"sr_{i}_{r['symbol']}",
                          on_click=pick, args=(r["symbol"], r["name"]), width="stretch")

    with st.container(border=True):
        st.subheader("Browse by sector")
        st.segmented_control("Sector", list(SECTORS), key="sector", label_visibility="collapsed")
        show_table(cdf, f"ct_{ss.sector}", ["Ticker", "Name", "Price", "Chg $", "Chg %", "Signal", "Score"])


def glossary_footer():
    with st.expander("Glossary: what the terms mean"):
        for t in TERMS:
            define(t)
    st.caption("Prices: Yahoo Finance via yfinance, daily closes and 5-minute bars. "
               "Scores are technical signals, not predictions, and not financial advice.")
    st.markdown("<a class='to-top' href='#app-top'>↑ Back to top</a>", unsafe_allow_html=True)
