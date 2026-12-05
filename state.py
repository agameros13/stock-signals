"""App state: the saved watchlist, what's selected, and the actions buttons trigger."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from config import DEFAULT_THEME, DEFAULT_WATCH, SECTOR_NAMES, THEMES
from data import _get_long, _market_quotes, get_daily, get_intraday, lookup_name

ss = st.session_state
VIEWS = ["Home", "Browse", "My Plan"]


class WatchlistStore:
    """Saves the watchlist and company names to watchlist.json next to app.py."""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> tuple[list[str], dict[str, str]]:
        try:
            saved = json.loads(self.path.read_text())
            return list(saved.get("watch", DEFAULT_WATCH)), dict(saved.get("names", {}))
        except Exception:
            return DEFAULT_WATCH.copy(), {}

    def save(self, watch: list[str], names: dict[str, str]) -> None:
        try:
            self.path.write_text(json.dumps({"watch": watch, "names": names}, indent=2))
        except Exception:
            pass  # read-only hosting: the watchlist still lasts for this session


store = WatchlistStore(Path(__file__).resolve().parent / "watchlist.json")


def save_state():
    store.save(ss.watch, ss.names)


def init_state():
    """Run at the top of every page load."""
    if "watch" not in ss:
        ss.watch, ss.names = store.load()
        ss.wsel = ss.watch[0] if ss.watch else None
        ss.bsel = None
        ss.view, ss.rng, ss.sector = "Home", "6M", "Tech"
        ss.keep50 = ss.keep200 = True
    # segmented controls return None if the active option is tapped again
    if "theme" not in ss:  # from the page link (?theme=sand), else the default
        qp = st.query_params.get("theme", DEFAULT_THEME)
        ss.theme = qp if qp in THEMES else DEFAULT_THEME
    if ss.get("view") not in (None, *VIEWS):  # e.g. "Watchlist" from an older version
        ss.view = "Home"
    for key, fallback in (("view", "Home"), ("rng", "6M"), ("sector", "Tech")):
        if not ss.get(key):
            ss[key] = ss.get(f"_last_{key}", fallback)
        ss[f"_last_{key}"] = ss[key]


def name_of(sym: str) -> str:
    n = ss.names.get(sym) or SECTOR_NAMES.get(sym)
    if not n:
        n = lookup_name(sym)
        if n:
            ss.names[sym] = n
            save_state()
    return n


# ---------------------------------------------------------------- actions (button callbacks)
def pick(sym, name=""):
    sym = sym.upper()
    if name:
        ss.names[sym] = name
        save_state()
    if ss.view == "Home":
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
    _get_long.clear()
    get_daily.clear()
    get_intraday.clear()
