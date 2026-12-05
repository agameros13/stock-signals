# Stock Signal Tracker

A web app that tracks stocks, ETFs and mutual funds and scores each one on common technical signals: trend, momentum and RSI. You can see at a glance which ones are leaning bullish or bearish, and why.

Built with **Python**, **Streamlit**, **yfinance** (Yahoo Finance data), **Plotly**, **XGBoost** and **LightGBM**. No API key needed.

> ⚠️ For learning and research only. The signal score describes recent price behaviour; it does not predict the future and is not financial advice.

---

## Features

**Home**
- Market overview plus your favorite stocks

**Market overview**
- Dow Jones, S&P 500 and Nasdaq plus their futures, with point and % changes and a one-month trend line
- An at-a-glance outlook, market open/closed status, and more markets (VIX, 10-yr yield, oil, gold, Bitcoin)

**Favorites**
- Add any ticker and see its price, $ and % change over the selected range, signal, score and RSI
- Ranked from most bullish to most bearish
- Tap a row to open its chart and full breakdown

**Browse**
- Search any company, ETF or mutual fund by name or ticker
- Ready-made sector lists: Tech, Finance, Healthcare, Consumer, Energy & industrial, ETFs
- Add anything to your watchlist with one tap

**Interactive charts**
- Ranges: **1D** (5-minute prices with previous close), **1W, 1M, 3M, 6M, 1Y**
- 50-day and 200-day moving averages you can switch on or off
- Hover or drag to see the price on any day

**Signal score (−100 to +100)**

| Check | Points |
|---|---|
| Price vs 50-day average | ±15 |
| 50-day vs 200-day average (golden / death cross) | ±20 |
| MACD momentum | ±15 |
| 1-month return | up to ±15 |
| 3-month return | up to ±20 |
| RSI (overbought / oversold) | −15 to +10 |
| Distance from 52-week high | −5 to +10 |

+30 or more = **Bullish**, −30 or less = **Bearish**, otherwise **Neutral**.

**Track record (back-test)**
For every stock, the app replays the score over the past two years and checks how often a Bullish reading was followed by a higher price 20 trading days later, compared with how often the stock rose on any day. This makes it clear whether the signal has actually helped for that stock.

**My Plan**
- Build a basket of one or more stocks (equal or custom split)
- Sliders for how much to put down, optional monthly additions, and how many years
- A Monte Carlo projection showing the middle outcome and likely range, toned down toward a typical market return
- Four models (**XGBoost**, **LightGBM**, **random forest**, **ridge regression**) forecast each stock's next-month return and are graded on recent years they never saw
- **Which model predicts best?** compares them side by side against a simple baseline (always predict the average), and you choose which model drives the plan. A model only nudges the first year of the projection if it beat simple guessing
- ⚠️ Not a reliable prediction: a learning tool only

**Themes**
- Four themes from the 🎨 Theme menu (top right): **Midnight** and **Graphite** (dark), **Daylight** and **Sand** (light)
- Your choice is saved in the page link (`?theme=sand`), so it survives a refresh and can be shared
- Smooth scrolling and gentle fade-ins throughout

**Learn as you go**
- An **About** section for each stock: what the company does, sector, market cap, P/E, EPS, dividend yield, beta and more
- Tap any term (MACD, RSI, P/E, beta…) for a plain-English definition
- A full glossary at the bottom of the page

---

## Run it on your computer

```bash
pip install -r requirements.txt
streamlit run app.py
```

Run it from inside the project folder. It opens at `http://localhost:8501`.

## Project files

```
├── app.py              # puts the page together (run this)
├── requirements.txt    # Python packages
├── packages.txt        # system library LightGBM needs on Streamlit Cloud
├── .streamlit/
│   └── config.toml     # dark theme
├── config.py           # theme palettes, ranges, sectors, market symbols
├── data.py             # Yahoo Finance downloads (cached)
├── indicators.py       # moving averages, RSI, MACD, signal score, back-test
├── glossary.py         # definitions shown when a term is tapped
├── state.py            # watchlist saving (WatchlistStore), selections, button actions
├── charts.py           # Plotly charts
├── theme.py            # 4 themes + Theme menu, smooth scrolling and fade-ins
├── market.py           # market overview strip
├── detail.py           # stock panel: chart, score, About section
├── tables.py           # watchlist and sector tables
├── views.py            # Home and Browse pages, glossary
├── forecast.py         # XGBoost, LightGBM, random forest, ridge: forecasts + out-of-sample tests
├── planner.py          # wealth projection (Monte Carlo)
└── plan_view.py        # My Plan tab
```

## Deploy for free

1. Push this repo to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub.
3. Click **Create app**, choose this repo and `app.py`, then **Deploy**.

## Notes

- Data comes from Yahoo Finance through the unofficial `yfinance` library. If prices stop loading, update it with `pip install -U yfinance`.
- Daily prices are cached for an hour and intraday prices for five minutes.
- On Streamlit Cloud the watchlist resets to the default list when the app restarts.
- Mutual funds are priced once a day, so they have no 1D chart.
