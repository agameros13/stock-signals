"""Technical indicators, the signal score and the back-test. Pure Python, no Streamlit UI."""
from __future__ import annotations

import streamlit as st

from .config import MUTE, PINK, SKY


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
