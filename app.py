"""
Stock Signal Tracker (Streamlit + yfinance)

Run it:
    pip install -r requirements.txt
    streamlit run app.py

Prices come from Yahoo Finance through yfinance, so no API key is needed.
Scores are technical signals, not predictions, and not financial advice.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Stock Signals", layout="wide")

# Dark theme: Streamlit reads .streamlit/config.toml when the server starts.
# Create it next to this file if it's missing, so the next start is dark.
THEME_FILE = Path(__file__).parent / ".streamlit" / "config.toml"
THEME = """[theme]
base = "dark"
primaryColor = "#8fd3ff"
backgroundColor = "#0a2540"
secondaryBackgroundColor = "#123559"
textColor = "#f2f7fc"
"""
if not THEME_FILE.exists():
    try:
        THEME_FILE.parent.mkdir(exist_ok=True)
        THEME_FILE.write_text(THEME)
    except Exception:
        pass

SKY, PINK, MUTE, LINE = "#8fd3ff", "#ff5c8a", "#9db8d4", "#1f4468"
RANGES = {"1D": 1, "1W": 5, "1M": 21, "3M": 63, "6M": 126, "1Y": 252}
SECTORS = {
    "Tech": [("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "NVIDIA"), ("GOOGL", "Alphabet"),
             ("META", "Meta Platforms"), ("AMZN", "Amazon"), ("AVGO", "Broadcom"),
             ("AMD", "Advanced Micro Devices"), ("ORCL", "Oracle"), ("CRM", "Salesforce")],
    "Finance": [("JPM", "JPMorgan Chase"), ("BAC", "Bank of America"), ("GS", "Goldman Sachs"),
                ("V", "Visa"), ("MA", "Mastercard"), ("WFC", "Wells Fargo"),
                ("AXP", "American Express"), ("MS", "Morgan Stanley")],
    "Healthcare": [("LLY", "Eli Lilly"), ("UNH", "UnitedHealth"), ("JNJ", "Johnson & Johnson"),
                   ("ABBV", "AbbVie"), ("MRK", "Merck"), ("PFE", "Pfizer"), ("TMO", "Thermo Fisher")],
    "Consumer": [("WMT", "Walmart"), ("COST", "Costco"), ("KO", "Coca-Cola"), ("PEP", "PepsiCo"),
                 ("MCD", "McDonald's"), ("NKE", "Nike"), ("SBUX", "Starbucks"), ("HD", "Home Depot"),
                 ("TSLA", "Tesla")],
    "Energy & industrial": [("XOM", "Exxon Mobil"), ("CVX", "Chevron"), ("CAT", "Caterpillar"),
                            ("GE", "GE Aerospace"), ("BA", "Boeing"), ("UPS", "UPS"), ("HON", "Honeywell")],
    "ETFs": [("SPY", "S&P 500 ETF"), ("QQQ", "Nasdaq-100 ETF"), ("DIA", "Dow Jones ETF"),
             ("IWM", "Russell 2000 ETF"), ("VTI", "Total Market ETF"), ("XLK", "Tech Sector ETF")],
}
SECTOR_NAMES = {s: n for items in SECTORS.values() for s, n in items}
DEFAULT_WATCH = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "TSLA"]
STATE_FILE = Path(__file__).with_name("watchlist.json")

# ---------------------------------------------------------------- state
ss = st.session_state


def load_state():
    try:
        saved = json.loads(STATE_FILE.read_text())
        return list(saved.get("watch", DEFAULT_WATCH)), dict(saved.get("names", {}))
    except Exception:
        return DEFAULT_WATCH.copy(), {}


def save_state():
    try:
        STATE_FILE.write_text(json.dumps({"watch": ss.watch, "names": ss.names}, indent=2))
    except Exception:
        pass  # read-only hosting: the watchlist still lasts for this session


if "watch" not in ss:
    ss.watch, ss.names = load_state()
    ss.wsel = ss.watch[0] if ss.watch else None
    ss.bsel = None
    ss.view, ss.rng, ss.sector = "Watchlist", "6M", "Tech"
    ss.keep50 = ss.keep200 = True
# segmented controls return None if the active option is tapped again
for key, fallback in (("view", "Watchlist"), ("rng", "6M"), ("sector", "Tech")):
    if not ss.get(key):
        ss[key] = ss.get(f"_last_{key}", fallback)
    ss[f"_last_{key}"] = ss[key]

# ---------------------------------------------------------------- data
@st.cache_data(ttl=3600, show_spinner=False)
def get_daily(sym: str) -> dict:
    try:
        df = yf.Ticker(sym).history(period="2y", interval="1d", auto_adjust=True)
    except Exception as e:
        return {"err": f"Couldn't load {sym} ({e})"}
    if df is None or df.empty or "Close" not in df:
        return {"err": "No data for this symbol"}
    s = df["Close"].dropna()
    return {"dates": [d.strftime("%Y-%m-%d") for d in s.index], "closes": [float(v) for v in s.values]}


@st.cache_data(ttl=300, show_spinner=False)
def get_intraday(sym: str) -> dict:
    try:
        df = yf.Ticker(sym).history(period="5d", interval="5m", auto_adjust=True)
    except Exception as e:
        return {"err": f"Couldn't load today's prices ({e})"}
    if df is None or df.empty or "Close" not in df:
        return {"err": "No intraday data"}
    s = df["Close"].dropna()
    last_day = s.index[-1].date()
    s = s[[ts.date() == last_day for ts in s.index]]
    return {"date": last_day.isoformat(),
            "times": [ts.strftime("%Y-%m-%d %H:%M") for ts in s.index],
            "closes": [float(v) for v in s.values]}


@st.cache_data(ttl=86400, show_spinner=False)
def lookup_name(sym: str) -> str:
    try:
        info = yf.Ticker(sym).info
        return info.get("shortName") or info.get("longName") or ""
    except Exception:
        return ""


@st.cache_data(ttl=600, show_spinner=False)
def search(query: str):
    try:
        quotes = yf.Search(query, max_results=12).quotes
    except Exception:
        return None
    out, seen = [], set()
    for q in quotes:
        sym = q.get("symbol")
        if not sym or sym in seen or q.get("quoteType") not in ("EQUITY", "ETF"):
            continue
        seen.add(sym)
        out.append({"symbol": sym, "name": q.get("longname") or q.get("shortname") or "",
                    "exch": q.get("exchDisp") or q.get("exchange") or ""})
    return out[:8]


def name_of(sym: str) -> str:
    return ss.names.get(sym) or SECTOR_NAMES.get(sym) or lookup_name(sym)

# ---------------------------------------------------------------- indicators
def sma(a, n):
    out, s = [None] * len(a), 0.0
    for i, v in enumerate(a):
        s += v
        if i >= n:
            s -= a[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(a, n):
    out, k, e = [None] * len(a), 2 / (n + 1), None
    for i, v in enumerate(a):
        if i == n - 1:
            e = sum(a[:n]) / n
        elif i >= n:
            e = v * k + e * (1 - k)
        out[i] = e
    return out


def rsi(a, n=14):
    out, g, l = [None] * len(a), 0.0, 0.0
    for i in range(1, len(a)):
        d = a[i] - a[i - 1]
        up, dn = max(d, 0), max(-d, 0)
        if i <= n:
            g += up
            l += dn
            if i == n:
                g, l = g / n, l / n
                out[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
        else:
            g = (g * (n - 1) + up) / n
            l = (l * (n - 1) + dn) / n
            out[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def indicators(c):
    e12, e26 = ema(c, 12), ema(c, 26)
    macd = [a - b if a is not None and b is not None else None for a, b in zip(e12, e26)]
    first = next(i for i, v in enumerate(macd) if v is not None)
    sig = [None] * len(c)
    for i, v in enumerate(ema(macd[first:], 9)):
        sig[first + i] = v
    return {"s50": sma(c, 50), "s200": sma(c, 200), "rsi": rsi(c), "macd": macd, "sig": sig}


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def pct(x):
    return f"{'+' if x >= 0 else '−'}{abs(x) * 100:.1f}%"


def score_at(c, ind, i):
    if i < 200 or ind["s200"][i] is None:
        return None
    p, parts = c[i], []

    def add(label, pts, note):
        parts.append({"l": label, "pts": int(round(pts)), "note": note})

    s50, s200 = ind["s50"][i], ind["s200"][i]
    add("Price vs 50-day", 15 if p > s50 else -15, "Above average" if p > s50 else "Below average")
    add("50 vs 200-day", 20 if s50 > s200 else -20, "Long-term uptrend" if s50 > s200 else "Long-term downtrend")
    h = ind["macd"][i] - ind["sig"][i]
    h0 = ind["macd"][i - 1] - ind["sig"][i - 1]
    if h > 0:
        add("MACD momentum", 15 if h > h0 else 7, "Strengthening" if h > h0 else "Positive, fading")
    else:
        add("MACD momentum", -15 if h < h0 else -7, "Weakening" if h < h0 else "Negative, improving")
    r1, r3 = p / c[i - 21] - 1, p / c[i - 63] - 1
    add("1-month return", clamp(r1 / 0.10 * 15, -15, 15), pct(r1))
    add("3-month return", clamp(r3 / 0.20 * 20, -20, 20), pct(r3))
    r = ind["rsi"][i]
    add("RSI (14)", -15 if r > 70 else 10 if r < 30 else 5 if r >= 50 else 0,
        f"{r:.0f}" + (" · overbought" if r > 70 else " · oversold" if r < 30 else ""))
    off = p / max(c[max(0, i - 251):i + 1]) - 1
    add("vs 52-week high", 10 if off > -0.05 else -5 if off < -0.25 else 0, pct(off))
    return {"score": int(clamp(sum(x["pts"] for x in parts), -100, 100)), "parts": parts, "rsi": r}


def backtest(c, ind):
    n = hit = all_days = up = 0
    total = 0.0
    for i in range(200, len(c) - 20):
        sc = score_at(c, ind, i)
        if not sc:
            continue
        f = c[i + 20] / c[i] - 1
        all_days += 1
        up += f > 0
        if sc["score"] >= 30:
            n += 1
            total += f
            hit += f > 0
    return {"n": n, "hit": hit, "avg": total / n if n else 0, "all": all_days, "up": up}


@st.cache_data(show_spinner=False)
def analyse(closes: tuple):
    c = list(closes)
    if len(c) < 221:
        return None
    ind = indicators(c)
    return {"ind": ind, "sc": score_at(c, ind, len(c) - 1), "bt": backtest(c, ind)}


def label(score):
    if score >= 30:
        return "Bullish", SKY
    if score <= -30:
        return "Bearish", PINK
    return "Neutral", MUTE


def prev_close(daily, intra):
    dates = daily["dates"]
    k = len(dates) - 1 - dates[::-1].index(intra["date"]) if intra["date"] in dates else -1
    return daily["closes"][k - 1] if k > 0 else daily["closes"][-1]

# ---------------------------------------------------------------- actions
def pick(sym, name=""):
    sym = sym.upper()
    if name:
        ss.names[sym] = name
        save_state()
    if ss.view == "Watchlist":
        ss.wsel = sym
    else:
        ss.bsel = sym


def toggle_watch(sym):
    if sym in ss.watch:
        ss.watch.remove(sym)
        if ss.wsel == sym:
            ss.wsel = ss.watch[0] if ss.watch else None
    else:
        ss.watch.append(sym)
    save_state()


def add_ticker():
    sym = "".join(ch for ch in ss.get("add_in", "").strip().upper() if ch.isalnum() or ch in ".-^=")
    if sym:
        if sym not in ss.watch:
            ss.watch.append(sym)
            save_state()
        ss.wsel = sym
    ss.add_in = ""


def refresh():
    get_daily.clear()
    get_intraday.clear()

# ---------------------------------------------------------------- tables
def table_rows(symbols):
    rows = []
    for s in symbols:
        d = get_daily(s)
        a = analyse(tuple(d["closes"])) if "closes" in d else None
        if not a:
            rows.append({"Ticker": s, "Name": name_of(s), "Price": None, "Change": None, "RSI": None,
                         "Signal": d.get("err", "Not enough history"), "Score": None})
            continue
        c = d["closes"]
        start = c[max(0, len(c) - 1 - RANGES[ss.rng])]
        rows.append({"Ticker": s, "Name": name_of(s), "Price": c[-1], "Change": (c[-1] / start - 1) * 100,
                     "RSI": a["sc"]["rsi"], "Signal": label(a["sc"]["score"])[0], "Score": a["sc"]["score"]})
    df = pd.DataFrame(rows, columns=["Ticker", "Name", "Price", "Change", "RSI", "Signal", "Score"])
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
        return "" if pd.isna(v) else f"color:{SKY if v >= 0 else PINK}"

    def col_signal(v):
        return {"Bullish": f"color:{SKY};font-weight:600", "Bearish": f"color:{PINK};font-weight:600"}.get(v, "")

    styled = (df[cols].style
              .format({"Price": "{:,.2f}", "Change": "{:+.1f}%", "RSI": "{:.0f}"}, na_rep="—")
              .map(col_change, subset=["Change"])
              .map(col_signal, subset=["Signal"]))
    config = {"Change": st.column_config.Column(f"{ss.rng} change")}
    if "Score" in cols:
        config["Score"] = st.column_config.ProgressColumn("Score", min_value=-100, max_value=100, format="%d")
    st.dataframe(styled, key=key, on_select="rerun", selection_mode="single-row",
                 hide_index=True, width="stretch", column_config=config)
    st.caption("Tap a row to open its chart.")

# ---------------------------------------------------------------- chart + detail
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


def detail(sym, where):
    d = get_daily(sym)
    name = name_of(sym)
    left, right = st.columns([1.7, 1], gap="medium")
    with left.container(border=True):
        head, ctrl = st.columns([1, 1])
        with ctrl:
            st.segmented_control("Range", list(RANGES), key="rng", label_visibility="collapsed")
            in_w = sym in ss.watch
            st.button("★ In watchlist" if in_w else "☆ Add to watchlist", key=f"wb_{where}",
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
                            f"{last - pc:+,.2f} ({(last / pc - 1) * 100:+.1f}%) vs prev close")
                head.caption(f"{intra['date']} · {hhmm(intra['times'][-1])}")
                st.plotly_chart(intraday_chart(intra, pc), width="stretch",
                                config={"displayModeBar": False}, key=f"ch_{where}")
        else:
            start = c[max(0, len(c) - 1 - RANGES[ss.rng])]
            head.metric(f"{name} · {sym}", f"{c[-1]:,.2f}",
                        f"{c[-1] - start:+,.2f} ({(c[-1] / start - 1) * 100:+.1f}%) past {ss.rng}")
            head.caption(f"As of {d['dates'][-1]}")
            st.plotly_chart(daily_chart(d, a), width="stretch",
                            config={"displayModeBar": False}, key=f"ch_{where}")
            m1, m2, _ = st.columns([1, 1, 2])
            m1.checkbox("50-day avg", value=ss.keep50, key=f"cb50_{where}",
                        on_change=lambda: ss.update(keep50=ss[f"cb50_{where}"]))
            m2.checkbox("200-day avg", value=ss.keep200, key=f"cb200_{where}",
                        on_change=lambda: ss.update(keep200=ss[f"cb200_{where}"]))

    with right.container(border=True):
        sc, bt = a["sc"], a["bt"]
        lab, color = label(sc["score"])
        st.caption("Signal score")
        st.markdown(f"<div style='display:flex;justify-content:space-between;align-items:center'>"
                    f"<span style='font-size:40px;font-weight:600;line-height:1'>{sc['score']:+d}</span>"
                    f"<span style='background:{color};color:#0a2540;padding:3px 12px;border-radius:99px;"
                    f"font-weight:700;font-size:13px'>{lab}</span></div>", unsafe_allow_html=True)
        st.progress((sc["score"] + 100) / 200)
        st.caption("Bearish −100 · · · +100 Bullish")
        rows = "".join(
            f"<tr><td style='padding:6px 0;border-top:1px solid {LINE}'>{p['l']} "
            f"<span style='color:{MUTE}'>· {p['note']}</span></td>"
            f"<td style='padding:6px 0;border-top:1px solid {LINE};text-align:right;font-weight:700;"
            f"color:{SKY if p['pts'] > 0 else PINK if p['pts'] < 0 else MUTE}'>{p['pts']:+d}</td></tr>"
            for p in sc["parts"])
        st.markdown(f"<table style='width:100%;border-collapse:collapse;font-size:14px'>{rows}</table>",
                    unsafe_allow_html=True)
        if bt["n"] < 5:
            st.info("Not enough past bullish days to test this signal.")
        else:
            hit, base = bt["hit"] / bt["n"], bt["up"] / bt["all"]
            st.info(f"**Track record:** after {bt['n']} past bullish days, {sym} was higher 20 trading days "
                    f"later {hit:.0%} of the time, vs {base:.0%} on any day. "
                    f"{'A small edge.' if hit > base + 0.03 else 'No clear edge.'}")

# ---------------------------------------------------------------- page
try:
    _light = st.context.theme.type == "light"
except Exception:
    _light = False
if _light:
    st.info(f"**Dark theme is ready.** Stop the app (Ctrl+C in the terminal), then start it again from its "
            f"folder: `cd {Path(__file__).parent}` and `streamlit run app.py`. If it's still light, open the "
            f"⋮ menu (top right) → Settings → choose Dark.")
top_l, top_r = st.columns([3, 1], vertical_alignment="center")
with top_l:
    st.segmented_control("View", ["Watchlist", "Browse"], key="view", label_visibility="collapsed")
top_r.button("Refresh", on_click=refresh, width="stretch")

if ss.view == "Watchlist":
    with st.spinner("Loading prices…"):
        wdf = table_rows(ss.watch)
    tapped = selected_from(wdf, "wt")
    if tapped:
        ss.wsel = tapped
    if ss.wsel:
        detail(ss.wsel, "w")
    with st.container(border=True):
        st.subheader("Watchlist")
        with st.form("add_form", clear_on_submit=False, border=False):
            f1, f2 = st.columns([3, 1], vertical_alignment="bottom")
            f1.text_input("Add ticker", key="add_in", placeholder="e.g. NVDA", label_visibility="collapsed")
            f2.form_submit_button("Add", on_click=add_ticker, width="stretch")
        if wdf.empty:
            st.write("Your watchlist is empty. Add a ticker above or find one in Browse.")
        else:
            show_table(wdf, "wt", ["Ticker", "Name", "Price", "Change", "RSI", "Signal", "Score"])
else:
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
        show_table(cdf, f"ct_{ss.sector}", ["Ticker", "Name", "Price", "Change", "Signal", "Score"])

st.caption("Prices: Yahoo Finance via yfinance, daily closes and 5-minute bars. "
           "Scores are technical signals, not predictions, and not financial advice.")
