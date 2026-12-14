"""Earnings release dates for basket names, from SEC EDGAR 8-K Item 2.02 filings.

Each quarterly earnings release is furnished on Form 8-K under Item 2.02
("Results of Operations and Financial Condition"). EDGAR records when the filing
was accepted, which tells us whether the release came before the open, during
the session, or after the close. After-close releases map to the next trading day.

Run:  python -m aibarra.earnings
Output: data/reference/earnings_dates.csv
"""
from __future__ import annotations

import time

import pandas as pd
import requests

from aibarra.spec import ROOT, load_spec

CIK = {"MSFT": 789019, "GOOGL": 1652044, "META": 1326801, "AMZN": 1018724,
       "NVDA": 1045810, "AVGO": 1730168, "AMD": 2488, "MU": 723125}
# SEC asks automated clients to identify themselves; a generic project name is used here.
HEADERS = {"User-Agent": "aibarra-research-script research@example.com"}
OUT = ROOT / "data" / "reference" / "earnings_dates.csv"

MARKET_OPEN = pd.Timestamp("09:30").time()
MARKET_CLOSE = pd.Timestamp("16:00").time()


def fetch_item_202(ticker: str) -> pd.DataFrame:
    url = f"https://data.sec.gov/submissions/CIK{CIK[ticker]:010d}.json"
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    recent = r.json()["filings"]["recent"]
    df = pd.DataFrame({k: recent[k] for k in
                       ["form", "filingDate", "acceptanceDateTime", "items", "accessionNumber"]})
    df = df[(df["form"] == "8-K") & df["items"].str.contains("2.02", regex=False)].copy()
    df["ticker"] = ticker
    return df


def classify(accepted_et: pd.Timestamp) -> str:
    t = accepted_et.time()
    if t < MARKET_OPEN:
        return "before_open"
    if t >= MARKET_CLOSE:
        return "after_close"
    return "during_session"


def build(start: str = "2024-09-01") -> pd.DataFrame:
    spec = load_spec()
    frames = []
    for t in spec["factors"]["C"]["tickers"]:          # all eight basket names
        frames.append(fetch_item_202(t))
        time.sleep(0.3)  # stay well under SEC's 10 requests/second limit
    df = pd.concat(frames, ignore_index=True)
    # EDGAR's acceptanceDateTime is UTC (releases at ~4:01pm ET show as 20:01 in
    # summer and 21:01 in winter), so convert to New York time before classifying.
    df["accepted_et"] = (pd.to_datetime(df["acceptanceDateTime"], utc=True)
                         .dt.tz_convert("America/New_York").dt.tz_localize(None))
    df = df[df["accepted_et"] >= start]
    df["timing"] = df["accepted_et"].map(classify)
    df["release_date"] = df["accepted_et"].dt.normalize()
    # The trading day the market reacts on (next trading day for after-close
    # releases) is assigned in Step 3 from the price calendar.
    out = (df[["ticker", "release_date", "accepted_et", "timing", "accessionNumber"]]
           .sort_values(["release_date", "ticker"]).reset_index(drop=True))
    return out


if __name__ == "__main__":
    out = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(out.to_string())
    print(f"\nSaved {len(out)} rows to {OUT}")
