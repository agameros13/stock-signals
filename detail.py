"""The stock panel: price, chart, signal score breakdown and the About section."""
from __future__ import annotations

import streamlit as st

from charts import daily_chart, hhmm, intraday_chart
from config import C, RANGES
from data import company_info, get_daily, get_intraday
from glossary import PART_TERMS, TERMS, define
from indicators import analyse, label, prev_close
from state import name_of, ss, toggle_watch


def money(v):
    for unit, size in (("T", 1e12), ("B", 1e9), ("M", 1e6)):
        if abs(v) >= size:
            return f"${v / size:,.2f}{unit}"
    return f"${v:,.0f}"


def about(sym, where, price):
    exp = st.expander(f"About {name_of(sym) or sym}", key=f"about_{where}_{sym}", on_change="rerun")
    with exp:
        if not exp.open:
            return
        with st.spinner("Loading company details…"):
            info = company_info(sym)
        if not info:
            st.write("No company details available for this symbol.")
            return
        bits = [info.get("sector"), info.get("industry"), info.get("category"), info.get("fundFamily")]
        where_from = ", ".join(x for x in (info.get("city"), info.get("country")) if x)
        line = " · ".join(str(b) for b in bits if b)
        if line:
            st.caption(line + (f" · {where_from}" if where_from else ""))
        if info.get("longBusinessSummary"):
            st.write(info["longBusinessSummary"])
        stats = []
        if info.get("marketCap"):
            stats.append(("Market cap", money(info["marketCap"]), "Market cap"))
        elif info.get("totalAssets"):
            stats.append(("Fund assets", money(info["totalAssets"]), "ETF"))
        if info.get("trailingPE"):
            stats.append(("P/E ratio", f"{info['trailingPE']:.1f}", "P/E ratio"))
        if info.get("forwardPE"):
            stats.append(("Forward P/E", f"{info['forwardPE']:.1f}", "Forward P/E"))
        if info.get("trailingEps"):
            stats.append(("EPS", f"${info['trailingEps']:.2f}", "EPS"))
        px = info.get("currentPrice") or info.get("regularMarketPrice") or price
        if info.get("dividendRate") and px:
            stats.append(("Dividend yield", f"{info['dividendRate'] / px:.2%}", "Dividend yield"))
        b = info.get("beta") or info.get("beta3Year")
        if b:
            stats.append(("Beta", f"{b:.2f}", "Beta"))
        if info.get("fiftyTwoWeekLow") and info.get("fiftyTwoWeekHigh"):
            stats.append(("52-week range", f"{info['fiftyTwoWeekLow']:,.2f} – {info['fiftyTwoWeekHigh']:,.2f}",
                          "52-week range"))
        if info.get("averageVolume"):
            stats.append(("Average volume", f"{info['averageVolume'] / 1e6:,.1f}M", "Average volume"))
        for row in range(0, len(stats), 4):
            cols = st.columns(4)
            for col, (lab, val, term) in zip(cols, stats[row:row + 4]):
                col.metric(lab, val, help=TERMS[term])
        foot = []
        if info.get("fullTimeEmployees"):
            foot.append(f"{info['fullTimeEmployees']:,} employees")
        if info.get("website"):
            foot.append(f"[{info['website'].replace('https://', '').replace('http://', '')}]({info['website']})")
        if foot:
            st.caption(" · ".join(foot))
        st.caption("Tap the ? next to any figure for what it means. Company data: Yahoo Finance.")


def detail(sym, where):
    d = get_daily(sym)
    name = name_of(sym)
    left, right = st.columns([1.7, 1], gap="medium")
    with left.container(border=True):
        head, ctrl = st.columns([1, 1])
        with ctrl:
            st.segmented_control("Range", list(RANGES), key="rng", label_visibility="collapsed")
            in_w = sym in ss.watch
            st.button("★ Favorite" if in_w else "☆ Add to favorites", key=f"wb_{where}",
                      on_click=toggle_watch, args=(sym,), type="secondary" if in_w else "primary")
        a = analyse(tuple(d["closes"])) if "closes" in d else None
        if not a:
            head.subheader(f"{name or sym}")
            st.warning(d.get("err", "Not enough price history to analyse this stock."))
            return
        c = d["closes"]
        if ss.rng == "1D":
            intra = get_intraday(sym)
            if "err" in intra or not intra.get("closes"):
                chg = c[-1] / c[-2] - 1
                head.metric(f"{name} · {sym}", f"{c[-1]:,.2f}", f"{c[-1] - c[-2]:+,.2f} ({chg * 100:+.1f}%) today")
                head.caption(intra.get("err", "No intraday data"))
            else:
                pc = prev_close(d, intra)
                last = intra["closes"][-1]
                head.metric(f"{name} · {sym}", f"{last:,.2f}",
                            f"{last - pc:+,.2f} ({(last / pc - 1) * 100:+.1f}%) vs prev close",
                            help=TERMS["Previous close"])
                head.caption(f"{intra['date']} · {hhmm(intra['times'][-1])}")
                st.plotly_chart(intraday_chart(intra, pc), theme=None, width="stretch",
                                config={"displayModeBar": False}, key=f"ch_{where}")
        else:
            start = c[max(0, len(c) - 1 - RANGES[ss.rng])]
            head.metric(f"{name} · {sym}", f"{c[-1]:,.2f}",
                        f"{c[-1] - start:+,.2f} ({(c[-1] / start - 1) * 100:+.1f}%) past {ss.rng}")
            head.caption(f"As of {d['dates'][-1]}")
            st.plotly_chart(daily_chart(d, a), theme=None, width="stretch",
                            config={"displayModeBar": False}, key=f"ch_{where}")
            m1, m2, _ = st.columns([1, 1, 2])
            m1.checkbox("50-day avg", value=ss.keep50, help=TERMS["50-day average"], key=f"cb50_{where}",
                        on_change=lambda: ss.update(keep50=ss[f"cb50_{where}"]))
            m2.checkbox("200-day avg", value=ss.keep200, help=TERMS["200-day average"], key=f"cb200_{where}",
                        on_change=lambda: ss.update(keep200=ss[f"cb200_{where}"]))

    with right.container(border=True):
        sc, bt = a["sc"], a["bt"]
        lab, color = label(sc["score"])
        with st.popover("Signal score  ⓘ", type="tertiary"):
            define("Signal score")
            define("Bullish / Bearish")
        st.markdown(f"<div style='display:flex;justify-content:space-between;align-items:center'>"
                    f"<span style='font-size:40px;font-weight:600;line-height:1'>{sc['score']:+d}</span>"
                    f"<span style='background:{color};color:{C.on_accent};padding:3px 12px;border-radius:99px;"
                    f"font-weight:700;font-size:13px'>{lab}</span></div>", unsafe_allow_html=True)
        st.progress((sc["score"] + 100) / 200)
        st.caption("Bearish −100 · · · +100 Bullish  ·  tap any line for what it means")
        for i, p in enumerate(sc["parts"]):
            term, how = PART_TERMS[p["l"]]
            c1, c2 = st.columns([5, 1], vertical_alignment="center", gap="small")
            with c1.popover(f"{p['l']} · {p['note']}", type="tertiary"):
                define(term, how)
            pc = C.up if p["pts"] > 0 else C.down if p["pts"] < 0 else C.mute
            c2.markdown(f"<div style='text-align:right;font-weight:700;color:{pc}'>{p['pts']:+d}</div>",
                        unsafe_allow_html=True)
        if bt["n"] < 5:
            st.info("Not enough past bullish days to test this signal.")
        else:
            hit, base = bt["hit"] / bt["n"], bt["up"] / bt["all"]
            st.info(f"**Track record:** after {bt['n']} past bullish days, {sym} was higher 20 trading days "
                    f"later {hit:.0%} of the time, vs {base:.0%} on any day. "
                    f"{'A small edge.' if hit > base + 0.03 else 'No clear edge.'}")
        with st.popover("What's the track record?", type="tertiary"):
            define("Track record (back-test)")

    about(sym, where, d["closes"][-1])
