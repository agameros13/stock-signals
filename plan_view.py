"""My Plan tab: pick a basket, choose an amount and a time span, see a projected range of outcomes."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from charts import importance_chart, model_test_chart, plan_chart
from config import C, SECTOR_NAMES
from data import get_long
from forecast import train_forecast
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

    # ------------------------------------------------------------ data + model
    series, forecasts, failed = {}, {}, []
    with st.spinner("Loading 10 years of prices and training XGBoost… (first time takes a few seconds per stock)"):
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
            forecasts[s] = fc
    if failed:
        st.warning(f"Left out {', '.join(failed)}: not enough price history (the model needs about 3+ years).")
    if not series:
        st.error("None of these stocks have enough history to plan with. Try others.")
        return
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
        st.markdown("#### 4. What the XGBoost model says about next month")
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
        with q1.popover("What is XGBoost?", type="tertiary"):
            define("XGBoost")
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

    with st.expander("How this plan is calculated"):
        st.markdown(f"""
1. **History.** The app downloads up to 10 years of daily prices for each stock and combines them into
   your basket, rebalanced to your chosen shares every month.
2. **Toning it down.** Past winners rarely repeat their best years, so the basket's average yearly return
   is blended {SHRINK:.0%} history / {1 - SHRINK:.0%} market with a typical stock-market return of about
   {MARKET_RETURN:.0%} a year, and capped between −5% and +{MAX_RETURN:.0%}.
3. **XGBoost.** For each stock, an XGBoost model learns from 12 chart features (returns, volatility, RSI,
   MACD, moving averages, distance from the 52-week high) to predict the next month's return. It is graded on
   the most recent ~20% of history it never saw. If it beat simply guessing the usual direction by at least 2 points, it may nudge
   the **first year** of the projection, scaled by how well it did. Otherwise it's ignored.
4. **Simulation.** {3000:,} possible futures are simulated month by month with random ups and downs that
   match the basket's volatility. The chart shows the middle outcome and the ranges most futures fall in.

**Limits:** it ignores fees, taxes, inflation, dividends paid out, and events that never happened in the
last 10 years. The past does not guarantee the future.
""")
    st.caption("Not financial advice. For learning only.")
