"""
XGBoost forecast: predicts each stock's return over the next month (21 trading days)
from its recent price behaviour, and tests itself honestly on years it never trained on.

This is an experiment, not a reliable predictor. Stock returns are mostly noise, and
the out-of-sample test usually shows the model is only slightly better than (or no
better than) simply guessing "up" every time.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
import xgboost as xgb

from indicators import rsi

HORIZON = 21  # trading days ≈ one month

# column name -> plain-English label
FEATURES = {
    "ret_1w": "1-week return",
    "ret_1m": "1-month return",
    "ret_3m": "3-month return",
    "ret_6m": "6-month return",
    "ret_1y": "1-year return",
    "vol_1m": "1-month volatility",
    "vol_3m": "3-month volatility",
    "rsi": "RSI (14)",
    "macd_hist": "MACD momentum",
    "vs_50d": "Price vs 50-day avg",
    "vs_200d": "Price vs 200-day avg",
    "vs_high": "Distance from 52-week high",
}


def build_features(c: pd.Series) -> pd.DataFrame:
    """One row per trading day: what the chart looked like that day, plus the next month's return."""
    daily = c.pct_change()
    f = pd.DataFrame(index=c.index)
    for n, col in ((5, "ret_1w"), (21, "ret_1m"), (63, "ret_3m"), (126, "ret_6m"), (252, "ret_1y")):
        f[col] = c.pct_change(n)
    f["vol_1m"] = daily.rolling(21).std() * np.sqrt(252)
    f["vol_3m"] = daily.rolling(63).std() * np.sqrt(252)
    f["rsi"] = pd.Series(rsi(list(c.values)), index=c.index, dtype=float)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    f["macd_hist"] = (macd - macd.ewm(span=9, adjust=False).mean()) / c
    f["vs_50d"] = c / c.rolling(50).mean() - 1
    f["vs_200d"] = c / c.rolling(200).mean() - 1
    f["vs_high"] = c / c.rolling(252).max() - 1
    f["target"] = np.log(c.shift(-HORIZON) / c)  # next month's log return (what we predict)
    return f


# Small, heavily regularised trees: with noisy data, a simple model overfits less.
# (Uses XGBoost's own training API, so scikit-learn isn't needed.)
PARAMS = {"objective": "reg:squarederror", "max_depth": 3, "eta": 0.03, "subsample": 0.8,
          "colsample_bytree": 0.8, "min_child_weight": 20, "lambda": 1.0, "seed": 42, "nthread": 2}
ROUNDS = 300


def _fit(X: pd.DataFrame, y: pd.Series) -> xgb.Booster:
    return xgb.train(PARAMS, xgb.DMatrix(X, label=y), num_boost_round=ROUNDS)


def _predict(model: xgb.Booster, X: pd.DataFrame) -> np.ndarray:
    return model.predict(xgb.DMatrix(X))


def _importance(model: xgb.Booster, cols: list[str]) -> dict[str, float]:
    """Share of the model's total gain from each feature (unused features get 0)."""
    gain = model.get_score(importance_type="gain")
    total = sum(gain.values()) or 1.0
    return {FEATURES[c]: float(gain.get(c, 0.0) / total) for c in cols}


@st.cache_data(ttl=86400, show_spinner=False)
def train_forecast(sym: str, dates: tuple, closes: tuple) -> dict | None:
    """Train, test on unseen later years, then retrain on everything and forecast next month."""
    c = pd.Series(closes, index=pd.to_datetime(list(dates)), dtype=float)
    f = build_features(c)
    cols = list(FEATURES)
    has_features = f[cols].notna().all(axis=1)
    labeled = f[has_features & f["target"].notna()]
    if len(labeled) < 500:  # need roughly 3+ years of history after warm-up
        return None

    # Walk-forward test: train on the first 80%, test on the last 20%. The gap of one
    # horizon stops the training targets from overlapping the test period.
    split = int(len(labeled) * 0.8)
    train, test = labeled.iloc[:split - HORIZON], labeled.iloc[split:]
    m = _fit(train[cols], train["target"])
    pred, actual = _predict(m, test[cols]), test["target"].to_numpy()
    hit = float(np.mean(np.sign(pred) == np.sign(actual)))
    up_share = float(np.mean(actual > 0))
    baseline = max(up_share, 1 - up_share)  # best you'd do by always guessing the same direction
    corr = float(np.corrcoef(pred, actual)[0, 1]) if np.std(pred) > 0 else 0.0
    # 0 = no evidence the model helps; it must beat guessing by 2+ points to count
    skill = max(0.0, corr) if hit > baseline + 0.02 else 0.0

    final = _fit(labeled[cols], labeled["target"])
    latest = f.loc[has_features, cols].iloc[[-1]]
    forecast = float(_predict(final, latest)[0])

    logr = np.log(c).diff().dropna()
    step = max(1, len(test) // 250)  # keep the test chart light
    return {
        "forecast": forecast,                       # next-month log return
        "hit": hit, "baseline": baseline, "corr": corr, "skill": skill,
        "n_test": len(test), "test_from": test.index[0].strftime("%b %Y"),
        "importance": _importance(final, cols),
        "hist_return": float(logr.mean() * 252),    # average yearly log return
        "volatility": float(logr.std() * np.sqrt(252)),
        "years": len(c) / 252,
        "test_dates": [d.strftime("%Y-%m-%d") for d in test.index[::step]],
        "test_pred": [float(v) for v in pred[::step]],
        "test_actual": [float(v) for v in actual[::step]],
    }
