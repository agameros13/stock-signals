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
        return {"err": "No intraday prices for this symbol. Mutual funds are only priced once a day, "
                       "after the market closes."}
    s = df["Close"].dropna()
    last_day = s.index[-1].date()
    s = s[[ts.date() == last_day for ts in s.index]]
    return {"date": last_day.isoformat(),
            "times": [ts.strftime("%Y-%m-%d %H:%M") for ts in s.index],
            "closes": [float(v) for v in s.values]}


@st.cache_data(ttl=86400, show_spinner=False)
def _fetch_name(sym: str) -> str:
    # 1) Yahoo's search endpoint: light, and rarely blocked on cloud servers
    try:
        for q in yf.Search(sym, max_results=10).quotes:
            if q.get("symbol", "").upper() == sym.upper():
                n = q.get("longname") or q.get("shortname")
                if n:
                    return n
    except Exception:
        pass
    # 2) Fall back to the (heavier) quote summary
    try:
        info = yf.Ticker(sym).info or {}
        n = info.get("longName") or info.get("shortName")
        if n:
            return n
    except Exception:
        pass
    raise LookupError(sym)  # failures are not cached, so it retries next time


def lookup_name(sym: str) -> str:
    try:
        return _fetch_name(sym)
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
        if not sym or sym in seen or q.get("quoteType") not in ("EQUITY", "ETF", "MUTUALFUND"):
            continue
        seen.add(sym)
        out.append({"symbol": sym, "name": q.get("longname") or q.get("shortname") or "",
                    "exch": q.get("exchDisp") or q.get("exchange") or ""})
    return out[:8]


def name_of(sym: str) -> str:
    n = ss.names.get(sym) or SECTOR_NAMES.get(sym)
    if not n:
        n = lookup_name(sym)
        if n:
            ss.names[sym] = n
            save_state()
    return n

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


# ---------------------------------------------------------------- glossary
TERMS = {
    "Signal score": "A number from −100 to +100 that adds up the seven checks below. +30 or more is "
                    "labelled Bullish, −30 or less Bearish, anything between Neutral. It describes recent "
                    "price behaviour; it does not predict the future.",
    "Bullish / Bearish": "Bullish means the price signals lean upward (trend and momentum are positive). "
                         "Bearish means they lean downward. Neutral means they're mixed.",
    "50-day average": "The average closing price over the last 50 trading days (about 2½ months). "
                      "It smooths out daily noise. A price above it suggests a short-term uptrend.",
    "200-day average": "The average closing price over the last 200 trading days (about 10 months). "
                       "Traders use it as the dividing line between a long-term uptrend and downtrend.",
    "Golden cross / death cross": "A golden cross is when the 50-day average rises above the 200-day "
                                  "average, often read as a long-term uptrend starting. A death cross is "
                                  "the opposite. Both lag the price, so they confirm trends rather than "
                                  "call them early.",
    "MACD": "Moving Average Convergence Divergence. It's the gap between a fast (12-day) and slow (26-day) "
            "exponential average of the price, compared with its own 9-day average (the signal line). "
            "MACD above its signal line means upward momentum; a widening gap means it's strengthening.",
    "RSI": "Relative Strength Index (14-day). It measures how strong recent gains are compared with recent "
           "losses, on a 0–100 scale. Above 70 is called overbought (it may have run up too fast and could "
           "pull back); below 30 is oversold (it may have fallen too far and could bounce).",
    "Return": "How much the price changed over the period, in percent. 1-month return looks back 21 "
              "trading days; 3-month return looks back 63.",
    "52-week high": "The highest closing price in the past year. Stocks trading near their 52-week high "
                    "are often in strong uptrends; ones far below it are usually in downtrends.",
    "Track record (back-test)": "The app replays the same score on every past day in the last two years "
                                "and checks how often the stock was higher 20 trading days after a Bullish "
                                "reading. If that rate isn't clearly better than how often it rose on any "
                                "day, the signal hasn't added much for this stock.",
    "Previous close": "The last price at which the stock traded at the end of the previous trading day. "
                      "The 1D change is measured from it.",
    "Market cap": "Market capitalization: share price × number of shares. It's what the whole company is "
                  "worth on the stock market. Over $200B is mega-cap, $10–200B large-cap, $2–10B mid-cap.",
    "P/E ratio": "Price-to-earnings: the share price divided by the last 12 months of earnings per share. "
                 "A P/E of 25 means investors pay $25 for each $1 of yearly profit. High P/E usually means "
                 "high growth expectations; compare it with similar companies, not across industries.",
    "Forward P/E": "Like P/E, but using analysts' estimates of next year's earnings instead of last year's.",
    "EPS": "Earnings per share: the company's profit over the last 12 months divided by its number of shares.",
    "Dividend yield": "Yearly dividends paid per share divided by the share price. A 2% yield pays about "
                      "$2 a year for every $100 invested. Many growth companies pay none.",
    "Beta": "How much the stock tends to move compared with the overall market. Beta 1 moves with the "
            "market; 1.5 moves about 50% more (riskier); 0.5 about half as much.",
    "52-week range": "The lowest and highest prices over the past year.",
    "Average volume": "The average number of shares traded per day. Higher volume means it's easier to buy "
                      "and sell without moving the price.",
    "ETF": "Exchange-traded fund: a basket of many stocks (or bonds) that trades like a single stock. "
           "SPY, for example, holds the 500 companies in the S&P 500.",
}
PART_TERMS = {
    "Price vs 50-day": ("50-day average", "+15 if the price is above its 50-day average, −15 if below."),
    "50 vs 200-day": ("Golden cross / death cross", "+20 if the 50-day average is above the 200-day, −20 if below."),
    "MACD momentum": ("MACD", "+15 if MACD is above its signal line and the gap is growing, +7 if above but "
                              "shrinking; −15 / −7 for the same cases below the line."),
    "1-month return": ("Return", "Scaled: +10% or more over a month earns the full +15; −10% or worse gets −15."),
    "3-month return": ("Return", "Scaled: +20% or more over three months earns the full +20; −20% or worse gets −20."),
    "RSI (14)": ("RSI", "−15 if overbought (above 70), +10 if oversold (below 30), +5 between 50 and 70, 0 otherwise."),
    "vs 52-week high": ("52-week high", "+10 if within 5% of its 52-week high, −5 if more than 25% below it, 0 otherwise."),
}


def define(term, extra=""):
    st.markdown(f"**{term}**")
    st.write(TERMS[term])
    if extra:
        st.caption(f"How it scores: {extra}")


@st.cache_data(ttl=86400, show_spinner=False)
def company_info(sym: str) -> dict:
    try:
        info = yf.Ticker(sym).info or {}
    except Exception:
        return {}
    keys = ("longName", "shortName", "longBusinessSummary", "sector", "industry", "website", "quoteType",
            "marketCap", "totalAssets", "trailingPE", "forwardPE", "trailingEps", "dividendRate",
            "currentPrice", "regularMarketPrice", "beta", "beta3Year", "fiftyTwoWeekLow", "fiftyTwoWeekHigh",
            "averageVolume", "fullTimeEmployees", "category", "fundFamily", "city", "country")
    return {k: info.get(k) for k in keys if info.get(k) not in (None, "", "Infinity")}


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
        if not ss.names.get(sym) and sym not in SECTOR_NAMES:
            found = lookup_name(sym)
            if found:
                ss.names[sym] = found
        save_state()
        ss.wsel = sym
    ss.add_in = ""


def refresh():
    _market_quotes.clear()
    get_daily.clear()
    get_intraday.clear()

# ---------------------------------------------------------------- tables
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
        return "" if pd.isna(v) else f"color:{SKY if v >= 0 else PINK}"

    def col_signal(v):
        return {"Bullish": f"color:{SKY};font-weight:600", "Bearish": f"color:{PINK};font-weight:600"}.get(v, "")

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
                            f"{last - pc:+,.2f} ({(last / pc - 1) * 100:+.1f}%) vs prev close",
                            help=TERMS["Previous close"])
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
                    f"<span style='background:{color};color:#0a2540;padding:3px 12px;border-radius:99px;"
                    f"font-weight:700;font-size:13px'>{lab}</span></div>", unsafe_allow_html=True)
        st.progress((sc["score"] + 100) / 200)
        st.caption("Bearish −100 · · · +100 Bullish  ·  tap any line for what it means")
        for i, p in enumerate(sc["parts"]):
            term, how = PART_TERMS[p["l"]]
            c1, c2 = st.columns([5, 1], vertical_alignment="center", gap="small")
            with c1.popover(f"{p['l']} · {p['note']}", type="tertiary"):
                define(term, how)
            pc = SKY if p["pts"] > 0 else PINK if p["pts"] < 0 else MUTE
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


# ---------------------------------------------------------------- market overview
INDEXES = [("^DJI", "Dow Jones"), ("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq")]
FUTURES = [("YM=F", "Dow futures"), ("ES=F", "S&P futures"), ("NQ=F", "Nasdaq futures")]
MORE_MARKETS = [("^RUT", "Russell 2000"), ("^VIX", "VIX"), ("^TNX", "10-yr yield"),
                ("CL=F", "Crude oil"), ("GC=F", "Gold"), ("BTC-USD", "Bitcoin")]
TERMS.update({
    "Indexes": "A stock index tracks a group of stocks to show how the market is doing. The Dow Jones follows "
               "30 large US companies, the S&P 500 follows 500 of the largest, and the Nasdaq Composite "
               "follows about 3,000 stocks on the Nasdaq exchange and leans heavily on tech.",
    "Futures": "Contracts that trade almost 24 hours a day, Sunday evening to Friday afternoon, betting on "
               "where an index will be. Before 9:30 AM ET they hint at whether stocks will open higher or "
               "lower; during the day they move with the index.",
    "VIX": "The market's \"fear gauge\": how much movement traders expect in the S&P 500 over the next 30 days. "
           "Below about 15 is calm, 20–30 is nervous, above 30 is fearful.",
    "10-yr yield": "The interest rate on 10-year US government bonds. Rising yields make borrowing pricier "
                   "and often weigh on growth stocks.",
})


@st.cache_data(ttl=120, show_spinner=False)
def _market_quotes(syms: tuple) -> dict:
    out = {}
    try:
        df = yf.download(list(syms), period="1mo", interval="1d", group_by="ticker",
                         auto_adjust=False, progress=False, threads=True)
    except Exception:
        df = None
    for s in syms:
        try:
            c = df[s]["Close"].dropna()
        except Exception:
            try:  # fall back to one symbol at a time
                c = yf.Ticker(s).history(period="1mo", interval="1d")["Close"].dropna()
            except Exception:
                continue
        if len(c) >= 2:
            out[s] = {"last": float(c.iloc[-1]), "prev": float(c.iloc[-2]),
                      "date": c.index[-1].strftime("%Y-%m-%d"), "spark": [float(v) for v in c.values[-22:]]}
    if not out:
        raise LookupError("no market data")  # don't cache a failure
    return out


def market_quotes(syms):
    try:
        return _market_quotes(tuple(syms))
    except Exception:
        return {}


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
        col = SKY if ch >= 0 else PINK
        val = f"{q['last']:.2f}%" if sym == "^TNX" else f"{q['last']:,.2f}"
        cells.append(f"<div class='mk'><div class='mk-n'>{nm}</div><div class='mk-v'>{val}</div>"
                     f"<div class='mk-c' style='color:{col}'>{'▲' if ch >= 0 else '▼'} {ch:+,.2f} ({pc:+.2f}%)</div>"
                     f"{spark_svg(q['spark'], col)}</div>")
    return "<div class='mk-grid'>" + "".join(cells) + "</div>"


MARKET_CSS = f"""<style>
.mk-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:4px 0 10px}}
.mk{{background:rgba(255,255,255,.04);border:1px solid {LINE};border-radius:12px;padding:10px 12px}}
.mk-n{{font-size:13px;color:{MUTE}}}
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
        mood = ("Up", SKY) if idx is not None and idx > 0.25 else \
               ("Down", PINK) if idx is not None and idx < -0.25 else ("Mixed", MUTE)
        if fut is None:
            fut_line = ""
        elif is_open:
            fut_line = f"Futures {'+' if fut >= 0 else ''}{fut:.2f}% today."
        else:
            way = "higher" if fut > 0.1 else "lower" if fut < -0.1 else "a flat"
            fut_line = f"Futures {'+' if fut >= 0 else ''}{fut:.2f}%, pointing to {way} open."
        status = "Market open" if is_open else "Market closed"
        st.markdown(
            MARKET_CSS +
            f"<div style='display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin-bottom:6px'>"
            f"<span style='font-size:20px;font-weight:600'>Market overview</span>"
            f"<span style='background:{mood[1]};color:#0a2540;padding:2px 12px;border-radius:99px;"
            f"font-weight:700;font-size:13px'>Stocks: {mood[0]}"
            f"{f' {idx:+.2f}%' if idx is not None else ''}</span>"
            f"<span style='color:{MUTE};font-size:13px'>{status} · {now:%a %b %d}, "
            f"{now.strftime('%I:%M %p').lstrip('0')} ET</span></div>"
            f"<div style='color:{MUTE};font-size:14px;margin-bottom:8px'>{fut_line}</div>",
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
                st.markdown(MARKET_CSS + tiles(MORE_MARKETS, mq), unsafe_allow_html=True)
                with st.popover("What are VIX and the 10-yr yield?", type="tertiary"):
                    define("VIX")
                    define("10-yr yield")
        st.caption("Changes are from the previous close. Data from Yahoo Finance, can be delayed by up to 15 minutes.")

# ---------------------------------------------------------------- page
try:
    _light = st.context.theme.type == "light"
except Exception:
    _light = False
if _light:
    st.info(f"**Dark theme is ready.** Stop the app (Ctrl+C in the terminal), then start it again from its "
            f"folder: `cd {Path(__file__).parent}` and `streamlit run app.py`. If it's still light, open the "
            f"⋮ menu (top right) → Settings → choose Dark.")
market_overview()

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
            show_table(wdf, "wt", ["Ticker", "Name", "Price", "Chg $", "Chg %", "Signal", "Score", "RSI"])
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
        show_table(cdf, f"ct_{ss.sector}", ["Ticker", "Name", "Price", "Chg $", "Chg %", "Signal", "Score"])

with st.expander("Glossary: what the terms mean"):
    for t in TERMS:
        define(t)

st.caption("Prices: Yahoo Finance via yfinance, daily closes and 5-minute bars. "
           "Scores are technical signals, not predictions, and not financial advice.")
