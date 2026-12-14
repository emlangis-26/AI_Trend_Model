"""Step 2 raw data pulls.

Sources and destinations:
  Fama-French daily 5 factors + momentum -> data/external/ff_daily.csv   (decimals)
  FRED DGS10                               -> data/external/dgs10.csv      (percent level)
  Wikipedia S&P 500 constituents           -> data/reference/sp500_constituents_<date>.csv
  Yahoo daily prices                       -> data/raw/prices.parquet      (git-ignored)
  Yahoo shares outstanding                 -> data/raw/shares.parquet      (git-ignored)

Run one step:  python -m aibarra.pull ff|fred|constituents|prices|shares
Run all:       python -m aibarra.pull all
"""
from __future__ import annotations

import io
import sys
import time
import zipfile
from datetime import date

import pandas as pd
import requests

from aibarra.spec import ROOT

EXTERNAL = ROOT / "data" / "external"
REFERENCE = ROOT / "data" / "reference"
RAW = ROOT / "data" / "raw"

FF_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FF_FILES = {
    "five": "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
    "mom": "F-F_Momentum_Factor_daily_CSV.zip",
}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10"
WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
HEADERS = {"User-Agent": "aibarra-research-script"}

PRICE_START = "2024-09-01"   # ~27 months: 504 trading days before the last FF date, plus margin
EXTRA_TICKERS = ["SPY"]      # unit test 2: rebuilt index vs SPY


# ---------------------------------------------------------------- Fama-French
def _read_ff_zip(name: str) -> pd.DataFrame:
    r = requests.get(FF_BASE + name, headers=HEADERS, timeout=60)
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        text = z.read(z.namelist()[0]).decode("latin-1")
    lines = text.splitlines()
    # Header row is the line just before the first YYYYMMDD data row.
    first = next(i for i, l in enumerate(lines) if l.split(",")[0].strip().isdigit()
                 and len(l.split(",")[0].strip()) == 8)
    cols = ["date"] + [c.strip() for c in lines[first - 1].split(",")[1:]]
    rows = []
    for l in lines[first:]:
        parts = [p.strip() for p in l.split(",")]
        if not (parts[0].isdigit() and len(parts[0]) == 8):
            break  # end of the daily block (footer / copyright)
        rows.append(parts)
    df = pd.DataFrame(rows, columns=cols)
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d")
    return df.set_index("date").astype(float) / 100.0   # percent -> decimal


def pull_ff() -> pd.DataFrame:
    five = _read_ff_zip(FF_FILES["five"])
    mom = _read_ff_zip(FF_FILES["mom"])
    mom.columns = ["MOM"]
    df = five.join(mom, how="inner").rename(columns={"Mkt-RF": "MKT"})
    df = df[df.index >= "2023-01-01"]
    EXTERNAL.mkdir(parents=True, exist_ok=True)
    df.to_csv(EXTERNAL / "ff_daily.csv")
    print(f"FF: {len(df)} days, {df.index.min().date()} to {df.index.max().date()}, cols {list(df.columns)}")
    return df


# ---------------------------------------------------------------- FRED
def pull_fred(retries: int = 4) -> pd.DataFrame:
    for attempt in range(retries):
        try:
            # FRED stalls requests with a custom User-Agent; the requests default works.
            r = requests.get(FRED_URL + "&cosd=2023-01-01", timeout=60)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            print(f"  FRED attempt {attempt + 1} failed: {e!r}"[:200])
            if attempt == retries - 1:
                raise
            time.sleep(10 * (attempt + 1))
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "DGS10"]
    df["date"] = pd.to_datetime(df["date"])
    df["DGS10"] = pd.to_numeric(df["DGS10"], errors="coerce")   # "." on bond holidays -> NaN
    df = df[df["date"] >= "2023-01-01"].set_index("date")
    df.to_csv(EXTERNAL / "dgs10.csv")
    print(f"FRED DGS10: {len(df)} rows, {df.index.min().date()} to {df.index.max().date()}, "
          f"{df['DGS10'].isna().sum()} missing (bond holidays)")
    return df


# ---------------------------------------------------------------- Constituents
def pull_constituents() -> pd.DataFrame:
    r = requests.get(WIKI_URL, headers=HEADERS, timeout=60)
    r.raise_for_status()
    tables = pd.read_html(io.StringIO(r.text))
    df = tables[0]
    df = df.rename(columns={"Symbol": "ticker", "Security": "name", "GICS Sector": "sector",
                            "GICS Sub-Industry": "sub_industry", "CIK": "cik",
                            "Date added": "date_added"})
    df = df[["ticker", "name", "sector", "sub_industry", "cik", "date_added"]].copy()
    df["yahoo_ticker"] = df["ticker"].str.replace(".", "-", regex=False)   # BRK.B -> BRK-B
    stamp = date.today().isoformat()
    REFERENCE.mkdir(parents=True, exist_ok=True)
    out = REFERENCE / f"sp500_constituents_{stamp}.csv"
    df.to_csv(out, index=False)
    print(f"Constituents: {len(df)} lines, {df['sector'].nunique()} sectors, "
          f"{df['sub_industry'].nunique()} sub-industries -> {out.name}")
    return df


def latest_constituents() -> pd.DataFrame:
    files = sorted(REFERENCE.glob("sp500_constituents_*.csv"))
    if not files:
        raise FileNotFoundError("run: python -m aibarra.pull constituents")
    return pd.read_csv(files[-1])


# ---------------------------------------------------------------- Prices
def pull_prices(chunk: int = 100) -> pd.DataFrame:
    import yfinance as yf

    tickers = sorted(set(latest_constituents()["yahoo_ticker"]) | set(EXTRA_TICKERS))
    frames = []
    for i in range(0, len(tickers), chunk):
        batch = tickers[i:i + chunk]
        raw = yf.download(batch, start=PRICE_START, auto_adjust=False, actions=False,
                          group_by="column", threads=True, progress=False)
        long = (raw[["Close", "Adj Close", "Volume"]]
                .stack(level=1, future_stack=True)
                .reset_index())
        long.columns = ["date", "ticker", "close", "adj_close", "volume"]
        frames.append(long.dropna(subset=["adj_close"]))
        print(f"  prices {i + len(batch)}/{len(tickers)}")
        time.sleep(1)
    df = pd.concat(frames, ignore_index=True)
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_parquet(RAW / "prices.parquet", index=False)
    missing = sorted(set(tickers) - set(df["ticker"]))
    print(f"Prices: {df['ticker'].nunique()} tickers, {df['date'].min().date()} to "
          f"{df['date'].max().date()}, {len(df)} rows; missing: {missing}")
    return df


# ---------------------------------------------------------------- Shares
def pull_shares(sleep: float = 0.25) -> pd.DataFrame:
    import yfinance as yf

    tickers = sorted(latest_constituents()["yahoo_ticker"])
    out_path = RAW / "shares.parquet"
    done = pd.read_parquet(out_path) if out_path.exists() else pd.DataFrame()
    have = set(done["ticker"]) if len(done) else set()
    rows = []
    for n, t in enumerate(tickers, 1):
        if t in have:
            continue
        rec = {"ticker": t, "shares_outstanding": None, "implied_shares": None,
               "market_cap": None, "error": None}
        for attempt in range(3):
            try:
                info = yf.Ticker(t).get_info()
                rec.update(shares_outstanding=info.get("sharesOutstanding"),
                           implied_shares=info.get("impliedSharesOutstanding"),
                           market_cap=info.get("marketCap"), error=None)
                break
            except Exception as e:  # rate limit or transient error: back off and retry
                rec["error"] = repr(e)[:200]
                time.sleep(2 * (attempt + 1))
        rows.append(rec)
        time.sleep(sleep)
        if n % 50 == 0:
            print(f"  shares {n}/{len(tickers)}")
            _save_shares(done, rows, out_path)
    df = _save_shares(done, rows, out_path)
    bad = df[df["shares_outstanding"].isna()]["ticker"].tolist()
    print(f"Shares: {len(df)} tickers; missing shares for {len(bad)}: {bad}")
    return df


def _save_shares(done: pd.DataFrame, rows: list, path) -> pd.DataFrame:
    df = pd.concat([done, pd.DataFrame(rows)], ignore_index=True).drop_duplicates("ticker", keep="last")
    df["pulled_on"] = date.today().isoformat()
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return df


STEPS = {"ff": pull_ff, "fred": pull_fred, "constituents": pull_constituents,
         "prices": pull_prices, "shares": pull_shares}

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in STEPS.items():
        if which in (name, "all"):
            fn()
