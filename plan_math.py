"""
"How this plan is calculated": the flow behind My Plan, one formula per step.
Shown as a dropdown at the bottom of the My Plan tab.
"""
from __future__ import annotations

import streamlit as st

from forecast import HORIZON, PARAMS, ROUNDS
from planner import MARKET_RETURN, MAX_RETURN, PATHS, SHRINK


def _step(n: int, title: str, text: str, *formulas: str) -> None:
    st.markdown(f"**{n}. {title}**: {text}")
    for f in formulas:
        st.latex(f)


def render_calculation() -> None:
    exp = st.expander("How this plan is calculated", key="plan_math_exp", on_change="rerun")
    with exp:
        if not exp.open:
            return
        st.markdown("**The flow:** prices → returns → your basket's growth and swings → toned-down growth "
                    "rate → XGBoost nudge (only if it proved itself) → thousands of simulated futures → "
                    "middle outcome and range.")

        _step(1, "Returns",
              "each day's price change becomes a return, and your basket's monthly return is the "
              "weighted average of its stocks (w = each stock's share of your money).",
              r"r_t = \ln\frac{P_t}{P_{t-1}} \qquad R_m = \sum_i w_i\, R_{i,m}")

        _step(2, "Growth and swings",
              "the average monthly return gives a yearly growth rate (μ), and how much it bounces "
              "around gives the volatility (σ).",
              r"\mu_{\text{hist}} = 12 \cdot \operatorname{mean}(R_m) \qquad "
              r"\sigma = \sqrt{12} \cdot \operatorname{sd}(R_m)")

        _step(3, "Toning it down",
              f"past winners rarely repeat their best years, so the past rate is blended with a typical "
              f"market return of {MARKET_RETURN:.0%} and capped.",
              rf"\mu = \operatorname{{clip}}\big({SHRINK:.1f}\,\mu_{{\text{{hist}}}} + {1 - SHRINK:.1f} \times "
              rf"{MARKET_RETURN * 100:.0f}\%,\; -5\%,\; {MAX_RETURN * 100:.0f}\%\big)")

        _step(4, "XGBoost forecast",
              f"XGBoost adds up {ROUNDS} small decision trees. Each looks at the stock's recent "
              f"returns, volatility, RSI, MACD and moving averages (x) to predict next month's return (y). "
              f"Each new tree fixes some of the mistakes the earlier ones made, scaled down by "
              f"η = {PARAMS['eta']}.",
              rf"y = \ln\frac{{P_{{t+{HORIZON}}}}}{{P_t}} \qquad \hat y = b + \eta \sum_{{k=1}}^{{{ROUNDS}}} f_k(x)")

        _step(5, "Grading the model",
              "it's tested on the last 20% of history it never saw. Its hit rate must beat simply "
              "guessing the usual direction by 2+ points, or its skill (s) is zero.",
              r"\text{hit} = \frac{\#\,\text{right direction}}{\#\,\text{test days}} \qquad "
              r"s = \begin{cases} \max(0, \rho) & \text{hit} > \text{guess} + 2\% \\ 0 & \text{otherwise} "
              r"\end{cases}")

        _step(6, "Year-one nudge",
              "the forecast (as a yearly rate) is compared with the stock's past average. The difference "
              "shifts year one only, in proportion to skill.",
              r"\tau = \operatorname{clip}\Big(\sum_i w_i\, s_i\,(12\,\hat y_i - \mu_{\text{hist},i}),\; -10\%,\; 10\%\Big)")

        _step(7, "Simulating the future",
              f"{PATHS:,} possible futures are run month by month. Each month gets a random return around "
              f"the expected rate; your money (A) grows with it and your monthly addition (C) is added.",
              r"r_m \sim \mathcal{N}\!\left(\frac{\mu + \tau\,[m \le 12]}{12},\; \frac{\sigma}{\sqrt{12}}\right) "
              r"\qquad V_0 = A, \quad V_m = V_{m-1}\, e^{r_m} + C")

        _step(8, "Results",
              "the end values of all futures are sorted: the middle one is the median outcome, the 10th–90th "
              "percentiles are the likely range, and the share that beat what you put in is your chance "
              "of ending ahead.",
              r"\text{middle} = P_{50} \qquad \text{range} = [P_{10},\, P_{90}] \qquad "
              r"\Pr(\text{ahead}) = \frac{\#\,(V_{\text{end}} > A + 12\,C\,Y)}{N}")

        st.caption("Limits: it ignores fees, taxes, inflation, dividends paid out, and events that never "
                   "happened in the last 10 years. The past does not guarantee the future.")
