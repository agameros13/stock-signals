"""My Plan tab: pick a basket, choose an amount and a time span, see a projected range of outcomes."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from charts import importance_chart, model_compare_chart, model_test_chart, plan_chart
from config import C, SECTOR_NAMES
from data import get_long
from forecast import MODEL_LABELS, for_model, train_forecast
from glossary import define
from planner import MARKET_RETURN, MAX_RETURN, SHRINK, basket_history, expected_return, model_tilt, project
from state import name_of, ss
from theme import table_color

MAX_STOCKS = 10


def _keep(store_key, default):
    """Inputs on this tab keep their values when you switch tabs and come back."""
    if store_key not in ss:
        ss[store_key] = default
    return ss[store_key]


def _saver(store_key, widget_key):
    return lambda: ss.update({store_key: ss[widget_key]})


def _clean(symbols):
    out = []
    for s in symbols:
        s = "".join(ch for ch in str(s).strip().upper() if ch.isalnum() or ch in ".-^=")
        if s and s not in out:
            out.append(s)
    return out[:MAX_STOCKS]


def _money(v):
    return f"${v:,.0f}"


def plan_view():
    st.subheader("My plan")
    st.warning("**This is not a reliable prediction.** It's a learning tool that shows a *range* of what "
               "could happen, based on past prices and an experimental XGBoost model. Real results can be "
               "far better or far worse. Not financial advice.")

    # ------------------------------------------------------------ 1. basket
    with st.container(border=True):
        st.markdown("#### 1. Choose your basket")
        basket = _keep("plan_basket", (ss.watch[:3] or ["SPY"]))
        options = list(dict.fromkeys([*ss.watch, *basket, *SECTOR_NAMES]))
        picked = st.multiselect(
            "Stocks in your basket", options, default=basket, key="w_plan_basket",
            on_change=_saver("plan_basket", "w_plan_basket"), accept_new_options=True,
            max_selections=MAX_STOCKS, placeholder="Pick one or more, or type any ticker",
            format_func=lambda s: f"{s} · {name_of(s)}" if name_of(s) else s,
            help="Pick from your favorites and the sector lists, or type any ticker and press Enter. "
                 "One stock is fine too.")
        basket = _clean(picked)
        if not basket:
            st.info("Add at least one stock to build a plan.")
            return

        split = st.radio("How to split your money", ["Equally", "Custom"], horizontal=True,
                         index=["Equally", "Custom"].index(_keep("plan_split", "Equally")),
                         key="w_plan_split", on_change=_saver("plan_split", "w_plan_split"))
        raw = {s: 1.0 for s in basket}
        if split == "Custom" and len(basket) > 1:
            saved = _keep("plan_weights", {})
            cols = st.columns(min(len(basket), 3))
            for i, s in enumerate(basket):
                key = f"w_pw_{s}"
                raw[s] = cols[i % len(cols)].slider(
                    f"{s} share", 0, 100, int(saved.get(s, round(100 / len(basket)))), step=5, format="%d%%",
                    key=key, on_change=lambda s=s, key=key: ss.plan_weights.update({s: ss[key]}))
        total = sum(raw.values())
        if total <= 0:
            st.warning("Give at least one stock a share above 0%.")
            return
        weights = {s: v / total for s, v in raw.items()}
        if split == "Custom":
            st.caption("Shares are rescaled to add up to 100%: " +
                       ", ".join(f"{s} {w:.0%}" for s, w in weights.items()))

    # ------------------------------------------------------------ 2. money and time
    with st.container(border=True):
        st.markdown("#### 2. Your money and time")
        amount = st.slider("How much money do you want to put down?", 100, 100_000,
                           _keep("plan_amount", 10_000), step=100, format="$%d", key="w_plan_amount",
                           on_change=_saver("plan_amount", "w_plan_amount"))
        monthly = st.slider("Add every month (optional)", 0, 5_000, _keep("plan_monthly", 0), step=50,
                            format="$%d", key="w_plan_monthly", on_change=_saver("plan_monthly", "w_plan_monthly"))
        years = st.slider("For how many years?", 1, 40, _keep("plan_years", 10), key="w_plan_years",
                          on_change=_saver("plan_years", "w_plan_years"))
        use_model = st.toggle("Let the XGBoost model adjust the first year", value=_keep("plan_model", True),
                              key="w_plan_model", on_change=_saver("plan_model", "w_plan_model"),
                              help="The model only gets a say if it beat simple guessing on years it never "
                                   "saw, and then only in proportion to how well it did.")

    # ------------------------------------------------------------ data + models
    algo = _keep("plan_algo", "xgboost")
    if algo not in MODEL_LABELS:
        algo = ss.plan_algo = "xgboost"
    series, results, failed = {}, {}, []
    with st.spinner("Loading 10 years of prices and training the models… "
                    "(the first time takes a few seconds per stock)"):
        for s in basket:
            d = get_long(s)
            if "closes" not in d:
                failed.append(s)
                continue
            fc = train_forecast(s, tuple(d["dates"]), tuple(d["closes"]))
            if fc is None:
                failed.append(s)
                continue
            series[s] = pd.Series(d["closes"], index=pd.to_datetime(d["dates"]))
            results[s] = fc
    if failed:
        st.warning(f"Left out {', '.join(failed)}: not enough price history (the model needs about 3+ years).")
    if not series:
        st.error("None of these stocks have enough history to plan with. Try others.")
        return
    forecasts = {s: for_model(results[s], algo) for s in series}  # the model you picked
    weights = {s: weights[s] for s in series}
    wsum = sum(weights.values())
    weights = {s: w / wsum for s, w in weights.items()}

    hist = basket_history(series, weights)
    if hist["months"] < 24:  # basket members barely overlap: fall back to a weighted average
        hist["mu"] = sum(weights[s] * forecasts[s]["hist_return"] for s in series)
        hist["vol"] = sum(weights[s] * forecasts[s]["volatility"] for s in series)
    mu = expected_return(hist["mu"])
    tilt = model_tilt(forecasts, weights, {s: forecasts[s]["hist_return"] for s in series}) if use_model else 0.0
    proj = project(amount, monthly, years, mu, hist["vol"], tilt)

    # ------------------------------------------------------------ 3. projection
    with st.container(border=True):
        st.markdown(f"#### 3. What {_money(amount)}{f' + {_money(monthly)}/month' if monthly else ''} "
                    f"could become in {years} year{'s' if years > 1 else ''}")
        put_in = proj["contributed"][-1]
        mid = proj["pct"][50][-1]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("You put in", _money(put_in))
        c2.metric("Middle outcome", _money(mid), f"{(mid / put_in - 1):+.0%}",
                  help="Half the simulated futures ended above this, half below.")
        c3.metric("Likely range", f"{_money(proj['pct'][10][-1])} – {_money(proj['pct'][90][-1])}",
                  help="8 out of 10 simulated futures ended inside this range.")
        c4.metric("Chance of ending ahead", f"{proj['prob_gain']:.0%}",
                  help="Share of simulated futures that ended above the money you put in.")
        st.plotly_chart(plan_chart(proj), theme=None, width="stretch", config={"displayModeBar": False}, key="plan_chart")
        st.caption(f"Based on {hist['months']} months of basket history (since {hist['start']}): "
                   f"{hist['mu']:+.1%} a year on average, {hist['vol']:.0%} volatility. "
                   f"Projection uses {mu:+.1%} a year after toning down toward a typical market"
                   f"{f', plus a {tilt:+.1%} model adjustment in year one' if tilt else ''}.")
        p1, p2 = st.columns(2)
        with p1.popover("What is this chart?", type="tertiary"):
            define("Monte Carlo simulation")
            define("Volatility")
        with p2.popover("Why one stock vs a basket?", type="tertiary"):
            define("Diversification")

    # ------------------------------------------------------------ 4. model
    with st.container(border=True):
        st.markdown(f"#### 4. What {MODEL_LABELS[algo]} says about next month")
        st.segmented_control("Forecast model", list(MODEL_LABELS), default=algo, key="w_plan_algo",
                             format_func=MODEL_LABELS.get, on_change=_pick_algo,
                             help="Which model's forecast to show here and to use for the first-year "
                                  "nudge in the projection. Section 5 compares them all.")
        rows = []
        for s, fc in forecasts.items():
            rows.append({"Stock": s, "Name": name_of(s), "Share": weights[s] * 100,
                         "Past yearly return": fc["hist_return"] * 100, "Volatility": fc["volatility"] * 100,
                         "Model: next month": fc["forecast"] * 100,
                         "Model was right": fc["hit"] * 100, "Always-up guess": fc["baseline"] * 100,
                         "Verdict": "Slight edge" if fc["skill"] > 0 else "No better than guessing"})
        df = pd.DataFrame(rows)

        def color(v):
            return "" if pd.isna(v) else f"color:{table_color(C.up if v >= 0 else C.down)}"

        def verdict(v):
            return (f"color:{table_color(C.up)};font-weight:600" if v == "Slight edge"
                    else f"color:{table_color(C.mute)}")

        st.dataframe(df.style.format({"Share": "{:.0f}%", "Past yearly return": "{:+.1f}%",
                                      "Volatility": "{:.0f}%", "Model: next month": "{:+.1f}%",
                                      "Model was right": "{:.0f}%", "Always-up guess": "{:.0f}%"})
                     .map(color, subset=["Past yearly return", "Model: next month"])
                     .map(verdict, subset=["Verdict"]),
                     hide_index=True, width="stretch",
                     column_config={
                         "Model was right": st.column_config.Column(
                             help="How often the model got the direction (up or down) right on the most "
                                  "recent ~2 years, which it never trained on."),
                         "Always-up guess": st.column_config.Column(
                             help="How often you'd be right by always guessing the more common direction. "
                                  "The model has to beat this to be useful."),
                         "Model: next month": st.column_config.Column(
                             help="The model's guess for the return over the next 21 trading days.")})
        st.caption("Even an edge here is small and can vanish. A month's return is mostly luck.")
        q1, q2 = st.columns(2)
        with q1.popover(f"What is {MODEL_LABELS[algo]}?", type="tertiary"):
            define(MODEL_LABELS[algo])
        with q2.popover("How was it tested?", type="tertiary"):
            define("Out-of-sample test")

        exp = st.expander("See how the model did on data it never saw", key="plan_model_exp", on_change="rerun")
        with exp:
            if exp.open:
                pick = st.selectbox("Stock", list(forecasts), key="plan_model_pick",
                                    format_func=lambda s: f"{s} · {name_of(s)}" if name_of(s) else s)
                fc = forecasts[pick]
                st.caption(f"Tested on {fc['n_test']} trading days from {fc['test_from']} onward. "
                           f"Correlation between prediction and reality: {fc['corr']:+.2f} "
                           f"(0 = no relationship, 1 = perfect).")
                st.plotly_chart(model_test_chart(fc), theme=None, width="stretch", config={"displayModeBar": False},
                                key="plan_test_chart")
                st.caption("If the blue line looks flat and doesn't track the grey line, the model "
                           "isn't predicting much, which is the usual result.")
                st.markdown("**What the model looked at most**")
                st.plotly_chart(importance_chart(fc["importance"]), theme=None, width="stretch",
                                config={"displayModeBar": False}, key="plan_imp_chart")

    # ------------------------------------------------------------ 5. compare models
    _compare_models(results, weights, algo)

    with st.expander("How this plan is calculated"):
        st.markdown(f"""
1. **History.** The app downloads up to 10 years of daily prices for each stock and combines them into
   your basket, rebalanced to your chosen shares every month.
2. **Toning it down.** Past winners rarely repeat their best years, so the basket's average yearly return
   is blended {SHRINK:.0%} history / {1 - SHRINK:.0%} market with a typical stock-market return of about
   {MARKET_RETURN:.0%} a year, and capped between −5% and +{MAX_RETURN:.0%}.
3. **Models.** For each stock, four models (XGBoost, LightGBM, random forest and ridge regression) learn
   from the same 12 chart features (returns, volatility, RSI, MACD, moving averages, distance from the 52-week
   high) to predict the next month's return. Each is graded on the most recent ~20% of history it never saw,
   next to a baseline that always predicts the average. The model you pick is the one used here. If it beat simply guessing the usual direction by at least 2 points, it may nudge
   the **first year** of the projection, scaled by how well it did. Otherwise it's ignored.
4. **Simulation.** {3000:,} possible futures are simulated month by month with random ups and downs that
   match the basket's volatility. The chart shows the middle outcome and the ranges most futures fall in.

**Limits:** it ignores fees, taxes, inflation, dividends paid out, and events that never happened in the
last 10 years. The past does not guarantee the future.
""")
    st.caption("Not financial advice. For learning only.")


def _pick_algo():
    if ss.get("w_plan_algo"):  # tapping the active option again returns None: keep the old choice
        ss.plan_algo = ss.w_plan_algo


def _use_model(key):
    ss.plan_algo = key
    ss.pop("w_plan_algo", None)  # the switch in section 4 re-reads plan_algo


def _compare_models(results, weights, algo):
    """Section 5: every model graded on the same unseen years, averaged across the basket."""
    keys = [*MODEL_LABELS, "baseline"]
    rows = []
    for k in keys:
        per = {s: results[s]["models"][k] for s in results if k in results[s]["models"]}
        if not per:
            continue
        w = {s: weights[s] for s in per}
        tot = sum(w.values()) or 1.0
        avg = lambda f: sum(w[s] * per[s][f] for s in per) / tot  # noqa: E731
        edge = sum(1 for s in per if per[s]["skill"] > 0)
        rows.append({"key": k, "Model": MODEL_LABELS.get(k, "Baseline: always the average"),
                     "Direction right": avg("hit") * 100, "Always-up guess": avg("baseline") * 100,
                     "Beat guessing by": (avg("hit") - avg("baseline")) * 100,
                     "Correlation": avg("corr"),
                     "Error vs baseline": (avg("mae") / avg("base_mae") - 1) * 100,
                     "Basket next month": avg("forecast") * 100,
                     "Edge on": "—" if k == "baseline" else f"{edge} of {len(per)}"})
    df = pd.DataFrame(rows)
    models = df[df["key"] != "baseline"]
    best = models.sort_values(["Beat guessing by", "Correlation"], ascending=False).iloc[0] if len(models) else None

    with st.container(border=True):
        st.markdown("#### 5. Which model predicts best?")
        st.caption(f"Every model got the same features, the same training years and the same unseen test "
                   f"years{'' if len(results) == 1 else ', averaged across your basket by share'}. "
                   f"Higher “Direction right” and lower “Error vs baseline” are better.")
        st.plotly_chart(model_compare_chart(df), theme=None, width="stretch",
                        config={"displayModeBar": False}, key="plan_compare_chart")

        def color(v):
            return "" if pd.isna(v) else f"color:{table_color(C.up if v >= 0 else C.down)}"

        def err_color(v):  # negative error vs baseline = better
            return "" if pd.isna(v) else f"color:{table_color(C.up if v < 0 else C.down)}"

        show = df.drop(columns=["key"])
        st.dataframe(show.style.format({"Direction right": "{:.1f}%", "Always-up guess": "{:.1f}%",
                                        "Beat guessing by": "{:+.1f} pts", "Correlation": "{:+.2f}",
                                        "Error vs baseline": "{:+.1f}%", "Basket next month": "{:+.1f}%"})
                     .map(color, subset=["Beat guessing by", "Correlation", "Basket next month"])
                     .map(err_color, subset=["Error vs baseline"]),
                     hide_index=True, width="stretch",
                     column_config={
                         "Direction right": st.column_config.Column(
                             help="How often the model called up vs down correctly on the unseen years."),
                         "Beat guessing by": st.column_config.Column(
                             help="Direction right minus the always-up guess, in percentage points. "
                                  "Below +2 is within normal luck."),
                         "Correlation": st.column_config.Column(
                             help="How well the size of its predictions lined up with what happened. "
                                  "0 = no relationship, 1 = perfect."),
                         "Error vs baseline": st.column_config.Column(
                             help="Average size of its mistakes compared with always predicting the "
                                  "average. Negative means smaller mistakes than the baseline."),
                         "Edge on": st.column_config.Column(
                             help="On how many stocks in your basket it beat guessing by 2+ points.")})
        if best is not None and best["Beat guessing by"] >= 2:
            msg = (f"**{best['Model']}** did best on your basket, calling the direction right "
                   f"{best['Direction right']:.0f}% of the time vs {best['Always-up guess']:.0f}% for always "
                   f"guessing up. That's a small edge, and it may not last.")
        elif best is not None:
            msg = (f"**No model clearly beat simple guessing** on your basket. The best was "
                   f"{best['Model']}, {best['Beat guessing by']:+.1f} points vs always guessing up, which is "
                   f"within normal luck. This is the usual result for monthly stock returns.")
        else:
            msg = "No models could be trained for this basket."
        st.info(msg)
        if best is not None and best["key"] != algo:
            st.button(f"Use {best['Model']} for my plan", on_click=_use_model, args=(best["key"],),
                      key="use_best_model")
        p1, p2, p3 = st.columns(3)
        with p1.popover("LightGBM vs XGBoost?", type="tertiary"):
            define("XGBoost")
            define("LightGBM")
        with p2.popover("Random forest and ridge?", type="tertiary"):
            define("Random forest")
            define("Ridge regression")
        with p3.popover("What's the baseline?", type="tertiary"):
            define("Baseline")
