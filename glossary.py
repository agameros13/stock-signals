"""Plain-English definitions shown when a term is tapped."""
from __future__ import annotations

import streamlit as st

TERMS = {
    "Signal score": "A number from −100 to +100 that adds up the seven checks below. +30 or more is "
                    "labelled Bullish, −30 or less Bearish, anything between Neutral. It describes recent "
                    "price behaviour; it does not predict the future.",
    "Bullish / Bearish": "Bullish means the price signals lean upward (trend and momentum are positive). "
                         "Bearish means they lean downward. Neutral means they're mixed.",
    "50-day average": "The average closing price over the last 50 trading days (about 2½ months). "
                      "It smooths out daily noise. A price above it suggests a short-term uptrend.",
    "200-day average": "The average closing price over the last 200 trading days (about 10 months). "
                       "Traders use it as the dividing line between a long-term uptrend and downtrend.",
    "Golden cross / death cross": "A golden cross is when the 50-day average rises above the 200-day "
                                  "average, often read as a long-term uptrend starting. A death cross is "
                                  "the opposite. Both lag the price, so they confirm trends rather than "
                                  "call them early.",
    "MACD": "Moving Average Convergence Divergence. It's the gap between a fast (12-day) and slow (26-day) "
            "exponential average of the price, compared with its own 9-day average (the signal line). "
            "MACD above its signal line means upward momentum; a widening gap means it's strengthening.",
    "RSI": "Relative Strength Index (14-day). It measures how strong recent gains are compared with recent "
           "losses, on a 0–100 scale. Above 70 is called overbought (it may have run up too fast and could "
           "pull back); below 30 is oversold (it may have fallen too far and could bounce).",
    "Return": "How much the price changed over the period, in percent. 1-month return looks back 21 "
              "trading days; 3-month return looks back 63.",
    "52-week high": "The highest closing price in the past year. Stocks trading near their 52-week high "
                    "are often in strong uptrends; ones far below it are usually in downtrends.",
    "Track record (back-test)": "The app replays the same score on every past day in the last two years "
                                "and checks how often the stock was higher 20 trading days after a Bullish "
                                "reading. If that rate isn't clearly better than how often it rose on any "
                                "day, the signal hasn't added much for this stock.",
    "Previous close": "The last price at which the stock traded at the end of the previous trading day. "
                      "The 1D change is measured from it.",
    "Market cap": "Market capitalization: share price × number of shares. It's what the whole company is "
                  "worth on the stock market. Over $200B is mega-cap, $10–200B large-cap, $2–10B mid-cap.",
    "P/E ratio": "Price-to-earnings: the share price divided by the last 12 months of earnings per share. "
                 "A P/E of 25 means investors pay $25 for each $1 of yearly profit. High P/E usually means "
                 "high growth expectations; compare it with similar companies, not across industries.",
    "Forward P/E": "Like P/E, but using analysts' estimates of next year's earnings instead of last year's.",
    "EPS": "Earnings per share: the company's profit over the last 12 months divided by its number of shares.",
    "Dividend yield": "Yearly dividends paid per share divided by the share price. A 2% yield pays about "
                      "$2 a year for every $100 invested. Many growth companies pay none.",
    "Beta": "How much the stock tends to move compared with the overall market. Beta 1 moves with the "
            "market; 1.5 moves about 50% more (riskier); 0.5 about half as much.",
    "52-week range": "The lowest and highest prices over the past year.",
    "Average volume": "The average number of shares traded per day. Higher volume means it's easier to buy "
                      "and sell without moving the price.",
    "ETF": "Exchange-traded fund: a basket of many stocks (or bonds) that trades like a single stock. "
           "SPY, for example, holds the 500 companies in the S&P 500.",
}

TERMS.update(  # market terms
    {
    "Indexes": "A stock index tracks a group of stocks to show how the market is doing. The Dow Jones follows "
               "30 large US companies, the S&P 500 follows 500 of the largest, and the Nasdaq Composite "
               "follows about 3,000 stocks on the Nasdaq exchange and leans heavily on tech.",
    "Futures": "Contracts that trade almost 24 hours a day, Sunday evening to Friday afternoon, betting on "
               "where an index will be. Before 9:30 AM ET they hint at whether stocks will open higher or "
               "lower; during the day they move with the index.",
    "VIX": "The market's \"fear gauge\": how much movement traders expect in the S&P 500 over the next 30 days. "
           "Below about 15 is calm, 20–30 is nervous, above 30 is fearful.",
    "10-yr yield": "The interest rate on 10-year US government bonds. Rising yields make borrowing pricier "
                   "and often weigh on growth stocks.",
})

TERMS.update({  # My Plan terms
    "XGBoost": "A machine-learning method that builds hundreds of small decision trees, each one correcting "
               "the mistakes of the ones before. Here it looks at a stock's recent behaviour (returns, "
               "volatility, RSI, MACD, moving averages) and guesses next month's return.",
    "Out-of-sample test": "Checking a model on data it never saw while learning. The app trains on the "
                          "first 80% of the stock's history and grades it on the most recent 20%, which "
                          "is the only fair way to see whether it would have helped.",
    "Volatility": "How much the price swings, as a yearly percentage. 20% is typical for a big, steady "
                  "company; 50%+ means very large ups and downs. Higher volatility widens the range of "
                  "possible outcomes.",
    "Monte Carlo simulation": "Running thousands of possible futures with random ups and downs that match "
                              "the basket's past behaviour, then looking at the spread of results. It "
                              "shows a range, not a promise.",
    "LightGBM": "Microsoft's version of gradient-boosted trees, like XGBoost. It grows trees leaf by leaf "
                "instead of level by level, which makes it fast and often slightly more accurate, but also "
                "a bit quicker to overfit.",
    "Random forest": "Hundreds of decision trees, each trained on a random sample of the data and "
                     "features, with their predictions averaged. Unlike boosting, the trees don't correct "
                     "each other, which makes it steadier and harder to overfit.",
    "Ridge regression": "A straight-line (linear) model that adds up the features with weights, while "
                        "shrinking weak signals toward zero. Simple, fast and hard to fool, so it's a strong "
                        "benchmark for noisy data like stock returns.",
    "Baseline": "The simplest possible forecast: always predict the average monthly return seen in "
                "training (which means always guessing \"up\" for most stocks). A model is only useful if "
                "it beats this on data it never saw.",
    "Diversification": "Spreading money across several stocks so one bad company hurts less. A basket of "
                       "different industries usually has lower volatility than any single stock in it.",
})


PART_TERMS = {
    "Price vs 50-day": ("50-day average", "+15 if the price is above its 50-day average, −15 if below."),
    "50 vs 200-day": ("Golden cross / death cross", "+20 if the 50-day average is above the 200-day, −20 if below."),
    "MACD momentum": ("MACD", "+15 if MACD is above its signal line and the gap is growing, +7 if above but "
                              "shrinking; −15 / −7 for the same cases below the line."),
    "1-month return": ("Return", "Scaled: +10% or more over a month earns the full +15; −10% or worse gets −15."),
    "3-month return": ("Return", "Scaled: +20% or more over three months earns the full +20; −20% or worse gets −20."),
    "RSI (14)": ("RSI", "−15 if overbought (above 70), +10 if oversold (below 30), +5 between 50 and 70, 0 otherwise."),
    "vs 52-week high": ("52-week high", "+10 if within 5% of its 52-week high, −5 if more than 25% below it, 0 otherwise."),
}


def define(term, extra=""):
    st.markdown(f"**{term}**")
    st.write(TERMS[term])
    if extra:
        st.caption(f"How it scores: {extra}")
