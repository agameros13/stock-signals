"""
Wealth projection: a Monte Carlo simulation of how a basket of stocks could grow,
using the basket's own history (toned down toward a typical market return) and,
optionally, a small first-year nudge from the XGBoost forecast when it tested better
than guessing.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MARKET_RETURN = 0.07   # long-run yearly log return assumed for "a typical stock market" (~7.3%/yr)
SHRINK = 0.4           # weight on the basket's own history vs the market assumption
MAX_RETURN = 0.12       # never project more than this per year
PATHS = 3000


def basket_history(series: dict[str, pd.Series], weights: dict[str, float]) -> dict:
    """Yearly return and volatility of the basket, rebalanced monthly, from overlapping history."""
    monthly = pd.DataFrame({s: ser.resample("ME").last() for s, ser in series.items()}).dropna()
    rets = monthly.pct_change().dropna()
    w = np.array([weights[s] for s in rets.columns])
    port = np.log1p(rets.to_numpy() @ w)
    return {"mu": float(port.mean() * 12), "vol": float(port.std(ddof=1) * np.sqrt(12)),
            "months": len(port), "start": monthly.index[0].strftime("%b %Y") if len(monthly) else ""}


def expected_return(hist_mu: float) -> float:
    """Blend the basket's past return with a market-like return, so hot streaks aren't extrapolated."""
    return float(np.clip(SHRINK * hist_mu + (1 - SHRINK) * MARKET_RETURN, -0.05, MAX_RETURN))


def model_tilt(forecasts: dict[str, dict], weights: dict[str, float], hist_mu: dict[str, float]) -> float:
    """Year-one adjustment from the model, scaled by how much skill it showed on unseen data."""
    tilt = 0.0
    for s, fc in forecasts.items():
        annualised = fc["forecast"] * 12
        tilt += weights[s] * fc["skill"] * (annualised - hist_mu[s])
    return float(np.clip(tilt, -0.10, 0.10))


def project(amount: float, monthly: float, years: int, mu: float, vol: float,
            tilt_year1: float = 0.0, seed: int = 42) -> dict:
    """Simulate PATHS possible futures month by month; return percentiles at each year end."""
    months = years * 12
    rng = np.random.default_rng(seed)
    r = rng.normal(mu / 12, vol / np.sqrt(12), size=(PATHS, months))
    r[:, :12] += tilt_year1 / 12
    value = np.full(PATHS, float(amount))
    yearly = [value.copy()]
    for t in range(months):
        value = value * np.exp(r[:, t]) + monthly
        if (t + 1) % 12 == 0:
            yearly.append(value.copy())
    yearly = np.array(yearly)                        # (years+1, PATHS)
    pct = {p: np.percentile(yearly, p, axis=1).tolist() for p in (10, 25, 50, 75, 90)}
    contributed = [amount + monthly * 12 * y for y in range(years + 1)]
    final = yearly[-1]
    return {"years": list(range(years + 1)), "pct": pct, "contributed": contributed,
            "prob_gain": float(np.mean(final > contributed[-1])),
            "prob_double": float(np.mean(final > 2 * contributed[-1]))}
