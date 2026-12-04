"""Constants: colours, chart ranges, sector lists and market symbols."""
from __future__ import annotations

SKY, PINK, MUTE, LINE = "#8fd3ff", "#ff5c8a", "#9db8d4", "#1f4468"


RANGES = {"1D": 1, "1W": 5, "1M": 21, "3M": 63, "6M": 126, "1Y": 252}


SECTORS = {
    "Tech": [("AAPL", "Apple"), ("MSFT", "Microsoft"), ("NVDA", "NVIDIA"), ("GOOGL", "Alphabet"),
             ("META", "Meta Platforms"), ("AMZN", "Amazon"), ("AVGO", "Broadcom"),
             ("AMD", "Advanced Micro Devices"), ("ORCL", "Oracle"), ("CRM", "Salesforce")],
    "Finance": [("JPM", "JPMorgan Chase"), ("BAC", "Bank of America"), ("GS", "Goldman Sachs"),
                ("V", "Visa"), ("MA", "Mastercard"), ("WFC", "Wells Fargo"),
                ("AXP", "American Express"), ("MS", "Morgan Stanley")],
    "Healthcare": [("LLY", "Eli Lilly"), ("UNH", "UnitedHealth"), ("JNJ", "Johnson & Johnson"),
                   ("ABBV", "AbbVie"), ("MRK", "Merck"), ("PFE", "Pfizer"), ("TMO", "Thermo Fisher")],
    "Consumer": [("WMT", "Walmart"), ("COST", "Costco"), ("KO", "Coca-Cola"), ("PEP", "PepsiCo"),
                 ("MCD", "McDonald's"), ("NKE", "Nike"), ("SBUX", "Starbucks"), ("HD", "Home Depot"),
                 ("TSLA", "Tesla")],
    "Energy & industrial": [("XOM", "Exxon Mobil"), ("CVX", "Chevron"), ("CAT", "Caterpillar"),
                            ("GE", "GE Aerospace"), ("BA", "Boeing"), ("UPS", "UPS"), ("HON", "Honeywell")],
    "ETFs": [("SPY", "S&P 500 ETF"), ("QQQ", "Nasdaq-100 ETF"), ("DIA", "Dow Jones ETF"),
             ("IWM", "Russell 2000 ETF"), ("VTI", "Total Market ETF"), ("XLK", "Tech Sector ETF")],
}


SECTOR_NAMES = {s: n for items in SECTORS.values() for s, n in items}


DEFAULT_WATCH = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "TSLA"]


INDEXES = [("^DJI", "Dow Jones"), ("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq")]


FUTURES = [("YM=F", "Dow futures"), ("ES=F", "S&P futures"), ("NQ=F", "Nasdaq futures")]


MORE_MARKETS = [("^RUT", "Russell 2000"), ("^VIX", "VIX"), ("^TNX", "10-yr yield"),
                ("CL=F", "Crude oil"), ("GC=F", "Gold"), ("BTC-USD", "Bitcoin")]
