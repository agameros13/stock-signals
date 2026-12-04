"""Everything that talks to Yahoo Finance (via yfinance). Results are cached."""
from __future__ import annotations

import streamlit as st
import yfinance as yf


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


@st.cache_data(ttl=86400, show_spinner=False)
def _get_long(sym: str) -> dict:
    df = yf.Ticker(sym).history(period="10y", interval="1d", auto_adjust=True)
    if df is None or df.empty or "Close" not in df:
        raise LookupError(sym)  # don't cache a failure
    s = df["Close"].dropna()
    return {"dates": [d.strftime("%Y-%m-%d") for d in s.index], "closes": [float(v) for v in s.values]}


def get_long(sym: str) -> dict:
    """Up to 10 years of daily closes, used to train the forecast model and size the projection."""
    try:
        return _get_long(sym)
    except Exception:
        return {"err": f"Couldn't load long-term prices for {sym}"}
