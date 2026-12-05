"""Market overview strip at the top of the page."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from config import C, FUTURES, INDEXES, MORE_MARKETS
from data import market_quotes
from glossary import define


def market_open(spx_date):
    now = pd.Timestamp.now(tz="America/New_York")
    in_hours = now.weekday() < 5 and (9 * 60 + 30) <= now.hour * 60 + now.minute < 16 * 60
    # if today's S&P bar is missing during market hours, it's a holiday
    return in_hours and spx_date == now.strftime("%Y-%m-%d"), now


def spark_svg(vals, color):
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i / (len(vals) - 1) * 100:.1f},{26 - (v - lo) / rng * 24:.1f}" for i, v in enumerate(vals))
    return (f"<svg viewBox='0 0 100 28' preserveAspectRatio='none' style='width:100%;height:26px;display:block'>"
            f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='2' "
            f"vector-effect='non-scaling-stroke'/></svg>")


def tiles(items, quotes):
    cells = []
    for sym, nm in items:
        q = quotes.get(sym)
        if not q:
            cells.append(f"<div class='mk'><div class='mk-n'>{nm}</div><div class='mk-c'>No data</div></div>")
            continue
        ch = q["last"] - q["prev"]
        pc = ch / q["prev"] * 100
        col = C.up if ch >= 0 else C.down
        val = f"{q['last']:.2f}%" if sym == "^TNX" else f"{q['last']:,.2f}"
        cells.append(f"<div class='mk'><div class='mk-n'>{nm}</div><div class='mk-v'>{val}</div>"
                     f"<div class='mk-c' style='color:{col}'>{'▲' if ch >= 0 else '▼'} {ch:+,.2f} ({pc:+.2f}%)</div>"
                     f"{spark_svg(q['spark'], col)}</div>")
    return "<div class='mk-grid'>" + "".join(cells) + "</div>"


def market_css():
    return f"""<style>
.mk-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:4px 0 10px}}
.mk{{background:{C.card};border:1px solid {C.line};border-radius:12px;padding:10px 12px}}
.mk-n{{font-size:13px;color:{C.mute}}}
.mk-v{{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.3}}
.mk-c{{font-size:13px;font-weight:600;font-variant-numeric:tabular-nums;margin-bottom:4px;white-space:nowrap}}
@media(max-width:640px){{.mk-grid{{grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}}
.mk{{padding:8px}}.mk-v{{font-size:16px}}.mk-c{{font-size:11px;white-space:normal}}}}
</style>"""


def market_overview():
    quotes = market_quotes([s for s, _ in INDEXES + FUTURES])
    with st.container(border=True):
        if not quotes:
            st.caption("Market overview isn't available right now. Try Refresh in a minute.")
            return
        spx = quotes.get("^GSPC", {})
        is_open, now = market_open(spx.get("date", ""))

        def avg(items):
            v = [(quotes[s]["last"] / quotes[s]["prev"] - 1) * 100 for s, _ in items if s in quotes]
            return sum(v) / len(v) if v else None

        idx, fut = avg(INDEXES), avg(FUTURES)
        mood = ("Up", C.up) if idx is not None and idx > 0.25 else \
               ("Down", C.down) if idx is not None and idx < -0.25 else ("Mixed", C.mute)
        if fut is None:
            fut_line = ""
        elif is_open:
            fut_line = f"Futures {'+' if fut >= 0 else ''}{fut:.2f}% today."
        else:
            way = "higher" if fut > 0.1 else "lower" if fut < -0.1 else "a flat"
            fut_line = f"Futures {'+' if fut >= 0 else ''}{fut:.2f}%, pointing to {way} open."
        status = "Market open" if is_open else "Market closed"
        st.markdown(
            market_css() +
            f"<div style='display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin-bottom:6px'>"
            f"<span style='font-size:20px;font-weight:600'>Market overview</span>"
            f"<span style='background:{mood[1]};color:{C.on_accent};padding:2px 12px;border-radius:99px;"
            f"font-weight:700;font-size:13px'>Stocks: {mood[0]}"
            f"{f' {idx:+.2f}%' if idx is not None else ''}</span>"
            f"<span style='color:{C.mute};font-size:13px'>{status} · {now:%a %b %d}, "
            f"{now.strftime('%I:%M %p').lstrip('0')} ET</span></div>"
            f"<div style='color:{C.mute};font-size:14px;margin-bottom:8px'>{fut_line}</div>",
            unsafe_allow_html=True)
        st.markdown(tiles(INDEXES, quotes), unsafe_allow_html=True)
        st.markdown(tiles(FUTURES, quotes), unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1])
        with c1.popover("What are indexes and futures?", type="tertiary"):
            define("Indexes")
            define("Futures")
        more = c2.expander("More markets", key="more_mk", on_change="rerun")
        with more:
            if more.open:
                mq = market_quotes([s for s, _ in MORE_MARKETS])
                st.markdown(market_css() + tiles(MORE_MARKETS, mq), unsafe_allow_html=True)
                with st.popover("What are VIX and the 10-yr yield?", type="tertiary"):
                    define("VIX")
                    define("10-yr yield")
        st.caption("Changes are from the previous close. Data from Yahoo Finance, can be delayed by up to 15 minutes.")
