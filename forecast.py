"""
Next-month forecasts from several models (XGBoost, LightGBM, random forest, ridge regression),
each trained on the same chart features and graded on the same recent years it never saw,
next to a simple baseline that always predicts the average.

This is an experiment, not a reliable predictor. Stock returns are mostly noise, and
the out-of-sample test usually shows the model is only slightly better than (or no
better than) simply guessing "up" every time.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st
import xgboost as xgb

try:  # optional: the app still works without it
    import lightgbm as lgb
except Exception:  # pragma: no cover
    lgb = None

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


# ---------------------------------------------------------------- models
# Every model gets the same features, the same training years and the same unseen test years.
# Settings are deliberately simple and heavily regularised: with noisy data, simple overfits less.

def _xgb_fit(X, y):
    params = {"objective": "reg:squarederror", "max_depth": 3, "eta": 0.03, "subsample": 0.8,
              "colsample_bytree": 0.8, "min_child_weight": 20, "lambda": 1.0, "seed": 42, "nthread": 2}
    return xgb.train(params, xgb.DMatrix(X, label=y), num_boost_round=300)


def _rf_fit(X, y):
    # XGBoost's built-in random-forest mode: 200 independent trees averaged in a single round
    params = {"objective": "reg:squarederror", "num_parallel_tree": 200, "eta": 1.0, "max_depth": 6,
              "subsample": 0.632, "colsample_bynode": 0.5, "min_child_weight": 20, "lambda": 1e-5,
              "seed": 42, "nthread": 2}
    return xgb.train(params, xgb.DMatrix(X, label=y), num_boost_round=1)


def _xgb_predict(model, X):
    return model.predict(xgb.DMatrix(X))


def _xgb_importance(model, cols):
    gain = model.get_score(importance_type="gain")
    return {c: gain.get(c, 0.0) for c in cols}


def _lgb_fit(X, y):
    params = {"objective": "regression", "learning_rate": 0.03, "num_leaves": 8, "max_depth": 3,
              "min_data_in_leaf": 20, "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1,
              "lambda_l2": 1.0, "seed": 42, "num_threads": 2, "verbose": -1}
    return lgb.train(params, lgb.Dataset(X, label=y), num_boost_round=300)


def _lgb_predict(model, X):
    return model.predict(X)


def _lgb_importance(model, cols):
    return dict(zip(cols, model.feature_importance(importance_type="gain")))


def _ridge_fit(X, y, alpha=10.0):
    # Linear regression that shrinks weak signals toward zero (closed form, on standardised features)
    mu, sd = X.mean(), X.std().replace(0, 1)
    Z = ((X - mu) / sd).to_numpy()
    w = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y.to_numpy() - y.mean()))
    return {"mu": mu, "sd": sd, "w": w, "b": float(y.mean())}


def _ridge_predict(model, X):
    return ((X - model["mu"]) / model["sd"]).to_numpy() @ model["w"] + model["b"]


def _ridge_importance(model, cols):
    return dict(zip(cols, np.abs(model["w"])))


MODELS = {  # key -> (label, fit, predict, importance)
    "xgboost": ("XGBoost", _xgb_fit, _xgb_predict, _xgb_importance),
    "lightgbm": ("LightGBM", _lgb_fit, _lgb_predict, _lgb_importance),
    "rf": ("Random forest", _rf_fit, _xgb_predict, _xgb_importance),
    "ridge": ("Ridge regression", _ridge_fit, _ridge_predict, _ridge_importance),
}
if lgb is None:
    MODELS.pop("lightgbm")
MODEL_LABELS = {k: v[0] for k, v in MODELS.items()}


def _grade(pred, actual, baseline_pred):
    """How a set of predictions did on the unseen years, next to the simple baseline."""
    hit = float(np.mean(np.sign(pred) == np.sign(actual)))
    up_share = float(np.mean(actual > 0))
    baseline = max(up_share, 1 - up_share)  # best you'd do by always guessing the same direction
    corr = float(np.corrcoef(pred, actual)[0, 1]) if np.std(pred) > 0 else 0.0
    mae = float(np.mean(np.abs(pred - actual)))
    base_mae = float(np.mean(np.abs(baseline_pred - actual)))
    # 0 = no evidence the model helps; it must beat guessing by 2+ points to count
    skill = max(0.0, corr) if hit > baseline + 0.02 else 0.0
    return {"hit": hit, "baseline": baseline, "corr": corr, "mae": mae, "base_mae": base_mae, "skill": skill}


@st.cache_data(ttl=86400, show_spinner=False)
def train_forecast(sym: str, dates: tuple, closes: tuple) -> dict | None:
    """Train every model, grade them on unseen later years, then retrain on everything and forecast."""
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
    actual = test["target"].to_numpy()
    latest = f.loc[has_features, cols].iloc[[-1]]
    step = max(1, len(test) // 250)  # keep the test chart light

    # Baseline: always predict the average monthly return seen in training
    base_train = float(train["target"].mean())
    base_pred = np.full(len(test), base_train)

    models = {}
    for key, (label, fit, predict, importance) in MODELS.items():
        try:
            m = fit(train[cols], train["target"])
            pred = np.asarray(predict(m, test[cols]), dtype=float)
            final = fit(labeled[cols], labeled["target"])
            imp = importance(final, cols)
        except Exception:  # one model failing shouldn't break the page
            continue
        total = float(sum(imp.values())) or 1.0
        models[key] = {
            **_grade(pred, actual, base_pred),
            "forecast": float(np.asarray(predict(final, latest), dtype=float)[0]),  # next-month log return
            "importance": {FEATURES[k]: float(v) / total for k, v in imp.items()},
            "test_pred": [float(v) for v in pred[::step]],
        }
    models["baseline"] = {**_grade(base_pred, actual, base_pred),
                          "forecast": float(labeled["target"].mean()), "importance": {}, "test_pred": []}

    logr = np.log(c).diff().dropna()
    return {
        "models": models,
        "hist_return": float(logr.mean() * 252),    # average yearly log return
        "volatility": float(logr.std() * np.sqrt(252)),
        "years": len(c) / 252,
        "n_test": len(test), "test_from": test.index[0].strftime("%b %Y"),
        "test_dates": [d.strftime("%Y-%m-%d") for d in test.index[::step]],
        "test_actual": [float(v) for v in actual[::step]],
    }


def for_model(result: dict, key: str) -> dict:
    """One model's view of a stock: its scores plus the shared history and test data."""
    shared = {k: v for k, v in result.items() if k != "models"}
    model = result["models"].get(key) or result["models"]["baseline"]
    return {**shared, **model}
