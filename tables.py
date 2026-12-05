"""Watchlist and sector tables."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from config import C, RANGES
from data import get_daily
from glossary import TERMS
from indicators import analyse, label
from state import name_of, ss
from theme import table_color


def table_rows(symbols):
    rows = []
    for s in symbols:
        d = get_daily(s)
        a = analyse(tuple(d["closes"])) if "closes" in d else None
        if not a:
            rows.append({"Ticker": s, "Name": name_of(s), "Price": None, "Chg $": None, "Chg %": None, "RSI": None,
                         "Signal": d.get("err", "Not enough history"), "Score": None})
            continue
        c = d["closes"]
        start = c[max(0, len(c) - 1 - RANGES[ss.rng])]
        rows.append({"Ticker": s, "Name": name_of(s), "Price": c[-1], "Chg $": c[-1] - start,
                     "Chg %": (c[-1] / start - 1) * 100,
                     "RSI": a["sc"]["rsi"], "Signal": label(a["sc"]["score"])[0], "Score": a["sc"]["score"]})
    df = pd.DataFrame(rows, columns=["Ticker", "Name", "Price", "Chg $", "Chg %", "Signal", "Score", "RSI"])
    return df.sort_values("Score", ascending=False, na_position="last").reset_index(drop=True)


def selected_from(df, key):
    """Return the ticker the user just tapped in a table, if it changed."""
    state = ss.get(key)
    rows = state.selection.rows if state else []
    if not rows or rows[0] >= len(df):
        return None
    sym = df.iloc[rows[0]]["Ticker"]
    if ss.get(f"{key}_last") == sym:
        return None
    ss[f"{key}_last"] = sym
    return sym


def show_table(df, key, cols):
    def col_change(v):
        return "" if pd.isna(v) else f"color:{table_color(C.up if v >= 0 else C.down)}"

    def col_signal(v):
        return {"Bullish": f"color:{table_color(C.up)};font-weight:600",
                "Bearish": f"color:{table_color(C.down)};font-weight:600"}.get(v, "")

    styled = (df[cols].style
              .format({"Price": "{:,.2f}", "Chg $": "{:+,.2f}", "Chg %": "{:+.2f}%", "RSI": "{:.0f}"},
                      na_rep="—")
              .map(col_change, subset=["Chg $", "Chg %"])
              .map(col_signal, subset=["Signal"]))
    span = "today" if ss.rng == "1D" else f"over {ss.rng}"
    config = {"Chg $": st.column_config.Column(f"{ss.rng} $", help=f"Dollar change {span}"),
              "Chg %": st.column_config.Column(f"{ss.rng} %", help=f"Percent change {span}"),
              "RSI": st.column_config.Column("RSI", help=TERMS["RSI"]),
              "Signal": st.column_config.Column("Signal", help=TERMS["Bullish / Bearish"])}
    if "Score" in cols:
        config["Score"] = st.column_config.ProgressColumn("Score", min_value=-100, max_value=100, format="%d",
                                                          help=TERMS["Signal score"])
    st.dataframe(styled, key=key, on_select="rerun", selection_mode="single-row",
                 hide_index=True, width="stretch", column_config=config)
    st.caption("Tap a row to open its chart.")
