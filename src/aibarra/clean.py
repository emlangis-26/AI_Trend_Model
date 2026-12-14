"""Step 3: clean raw pulls and build daily return, weight and factor tables.

Outputs (data/processed, git-ignored):
  returns.parquet   wide daily simple returns, one column per ticker (NaN where not trading)
  caps.parquet      wide prior-day market caps used as weights on each date
  factors.parquet   RF, FF factors, d10y, MKT_ff, rebuilt S&P 500, SPY, MKT_ex_{H,S,C}
  members.parquet   constituents with industry group
  earnings.parquet  H earnings with the trading day the market reacts on

All return series are simple daily returns in decimals. Excess returns are formed
downstream by subtracting RF. The sample runs over the pre-period plus analysis
period (504 trading days ending at the last Fama-French date).

Run:  python -m aibarra.clean
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from aibarra.gics import add_industry_group
from aibarra.pull import EXTERNAL, RAW, latest_constituents
from aibarra.spec import ROOT, basket_exclusions, load_spec

PROCESSED = ROOT / "data" / "processed"
N_DAYS = 504


def load_prices() -> pd.DataFrame:
    p = pd.read_parquet(RAW / "prices.parquet")
    p["date"] = pd.to_datetime(p["date"])
    return p


def trading_calendar(prices: pd.DataFrame, ff_end: pd.Timestamp) -> pd.DatetimeIndex:
    """SPY's trading days through the last FF date: the last N_DAYS + 1 (one extra for the first return)."""
    days = pd.DatetimeIndex(sorted(prices.loc[prices["ticker"] == "SPY", "date"].unique()))
    return days[days <= ff_end][-(N_DAYS + 1):]


def wide(prices: pd.DataFrame, col: str, cal: pd.DatetimeIndex) -> pd.DataFrame:
    return prices.pivot(index="date", columns="ticker", values=col).reindex(cal)


def daily_returns(adj: pd.DataFrame) -> pd.DataFrame:
    """Simple returns without filling gaps: a missing day yields NaN for that day and the
    next, so no return ever spans two trading days."""
    return adj / adj.shift(1) - 1


def prior_day_caps(close: pd.DataFrame, shares: pd.Series) -> pd.DataFrame:
    """Weight on date t = split-adjusted close on t-1 x current listed-class shares."""
    cols = close.columns.intersection(shares.index)
    return close[cols].shift(1) * shares[cols]


def cap_weighted(returns: pd.DataFrame, caps: pd.DataFrame, exclude: set[str] = frozenset()) -> pd.Series:
    """Cap-weighted return over names with both a return and a prior-day cap, renormalized daily."""
    cols = [c for c in returns.columns.intersection(caps.columns) if c not in exclude]
    r, w = returns[cols], caps[cols]
    w = w.where(r.notna())
    return (r * w).sum(axis=1, min_count=1) / w.sum(axis=1, min_count=1)


def d10y(dgs10: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.Series:
    """Daily change in the 10-year yield in percentage points. Bond holidays with stocks
    open: forward-fill the level, so the change is 0 that day."""
    lvl = dgs10["DGS10"].reindex(dgs10.index.union(cal)).ffill().reindex(cal)
    return lvl.diff().rename("d10y")


def reaction_days(earnings: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.DataFrame:
    """After-close releases move prices on the next trading day; others on the same day."""
    e = earnings.copy()
    e["release_date"] = pd.to_datetime(e["release_date"])
    def react(row):
        d = row["release_date"]
        after = cal[cal > d] if row["timing"] == "after_close" else cal[cal >= d]
        return after[0] if len(after) else pd.NaT
    e["reaction_date"] = e.apply(react, axis=1)
    return e


def build() -> dict[str, pd.DataFrame]:
    spec = load_spec()
    ff = pd.read_csv(EXTERNAL / "ff_daily.csv", parse_dates=["date"]).set_index("date")
    dgs = pd.read_csv(EXTERNAL / "dgs10.csv", parse_dates=["date"]).set_index("date")
    prices = load_prices()
    members = add_industry_group(latest_constituents())
    shares = pd.read_parquet(RAW / "shares.parquet").set_index("ticker")["shares_outstanding"].astype(float)

    cal = trading_calendar(prices, ff.index.max())
    adj, close = wide(prices, "adj_close", cal), wide(prices, "close", cal)

    rets = daily_returns(adj).iloc[1:]          # drop the extra first day
    caps = prior_day_caps(close, shares).iloc[1:]
    stock_cols = [t for t in members["yahoo_ticker"] if t in rets.columns]
    rets_stocks, caps = rets[stock_cols], caps.reindex(columns=stock_cols)

    f = ff.reindex(rets.index)
    factors = pd.DataFrame(index=rets.index)
    factors["RF"] = f["RF"]
    for c in ["SMB", "HML", "RMW", "CMA", "MOM"]:
        factors[c] = f[c]
    factors["MKT_ff"] = f["MKT"]                       # excess return; used in unit test 1 + robustness
    factors["d10y"] = d10y(dgs, cal).reindex(rets.index)   # full calendar so day 1 has a prior level
    factors["SP500_rebuilt"] = cap_weighted(rets_stocks, caps)
    factors["SPY"] = rets["SPY"]
    for k in ["H", "S", "C"]:
        factors[f"MKT_ex_{k}"] = cap_weighted(rets_stocks, caps, basket_exclusions(spec, k))

    earnings = reaction_days(pd.read_csv(ROOT / "data" / "reference" / "earnings_dates.csv"), rets.index)

    return {"returns": rets_stocks, "caps": caps, "factors": factors,
            "members": members, "earnings": earnings}


def quality_report(out: dict[str, pd.DataFrame]) -> None:
    r, f = out["returns"], out["factors"]
    present = r.notna()
    first = present.idxmax().where(present.any())
    gaps = {t: int(r.loc[first[t]:, t].isna().sum()) for t in r.columns
            if pd.notna(first[t]) and r.loc[first[t]:, t].isna().any()}
    print(f"sample: {r.index[0].date()} -> {r.index[-1].date()} ({len(r)} days), {r.shape[1]} stocks")
    print(f"stocks entering after day 1: {int((first > r.index[0]).sum())}; never trading in sample: "
          f"{[t for t in r.columns if pd.isna(first[t])]}")
    print(f"stocks with interior gaps (NaN days after first trade): {gaps or 'none'}")
    print(f"factor NaNs: {f.isna().sum()[f.isna().sum() > 0].to_dict() or 'none'}")
    e = out["earnings"]
    print(f"earnings in sample: {e['reaction_date'].between(r.index[0], r.index[-1]).sum()} of {len(e)}")


if __name__ == "__main__":
    out = build()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    for name, df in out.items():
        df.to_parquet(PROCESSED / f"{name}.parquet")
    quality_report(out)
