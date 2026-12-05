"""Constants: colour themes, chart ranges, sector lists and market symbols."""
from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------- themes
# up / down: price moves and bullish / bearish   accent: buttons, sliders, selected tabs
# on_accent: text drawn on top of up/down/accent pills
THEMES = {
    "midnight": dict(label="Midnight", dark=True, bg="#0a2540", card="#0e2c4c", field="#123559",
                     line="#1f4468", ink="#f2f7fc", mute="#9db8d4", up="#8fd3ff", down="#ff5c8a",
                     accent="#8fd3ff", on_accent="#0a2540"),
    "graphite": dict(label="Graphite", dark=True, bg="#121417", card="#1a1d22", field="#23272e",
                     line="#2f343c", ink="#eef0f3", mute="#9ba4ae", up="#4ade80", down="#f87171",
                     accent="#f5b942", on_accent="#121417"),
    "daylight": dict(label="Daylight", dark=False, bg="#f6f9fc", card="#ffffff", field="#edf2f8",
                     line="#d3dde8", ink="#0f2236", mute="#56697d", up="#0866c6", down="#c8174f",
                     accent="#0866c6", on_accent="#ffffff"),
    "sand": dict(label="Sand", dark=False, bg="#f4eee3", card="#fbf8f2", field="#ece3d3",
                 line="#d9ccb6", ink="#2a2119", mute="#76685a", up="#2e7d4f", down="#b23a2b",
                 accent="#8a5a2b", on_accent="#ffffff"),
}
DEFAULT_THEME = "midnight"


def theme_key() -> str:
    key = st.session_state.get("theme", DEFAULT_THEME)
    return key if key in THEMES else DEFAULT_THEME


class _Palette:
    """C.up, C.bg, … always return the colour from the theme the viewer picked."""

    def __getattr__(self, name):
        return THEMES[theme_key()][name]


C = _Palette()


def rgba(hex_color: str, alpha: float) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alpha})"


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


INDEXES = [("^DJI", "Dow Jones"), ("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq")]


FUTURES = [("YM=F", "Dow futures"), ("ES=F", "S&P futures"), ("NQ=F", "Nasdaq futures")]


MORE_MARKETS = [("^RUT", "Russell 2000"), ("^VIX", "VIX"), ("^TNX", "10-yr yield"),
                ("CL=F", "Crude oil"), ("GC=F", "Gold"), ("BTC-USD", "Bitcoin")]
