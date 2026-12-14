"""Checks on the Step 2 pulls. Tests needing git-ignored Yahoo data skip if it isn't pulled."""
import pandas as pd
import pytest

from aibarra.pull import EXTERNAL, RAW

PRICES = RAW / "prices.parquet"
needs_prices = pytest.mark.skipif(not PRICES.exists(), reason="run: python -m aibarra.pull prices")


def ff():
    return pd.read_csv(EXTERNAL / "ff_daily.csv", parse_dates=["date"]).set_index("date")


def test_ff_is_in_decimals():
    # Daily factor returns in percent would routinely exceed 0.2; in decimals they never should.
    assert ff().drop(columns="RF").abs().max().max() < 0.2


def test_ff_has_all_controls():
    assert {"MKT", "SMB", "HML", "RMW", "CMA", "MOM", "RF"} <= set(ff().columns)


def test_dgs10_level_is_in_percent():
    y = pd.read_csv(EXTERNAL / "dgs10.csv", parse_dates=["date"])["DGS10"].dropna()
    assert y.between(0.5, 10).all()


@needs_prices
def test_enough_history_before_ff_end():
    p = pd.read_parquet(PRICES, columns=["date", "ticker"])
    days = pd.DatetimeIndex(sorted(p.loc[p["ticker"] == "SPY", "date"].unique()))
    assert (days <= ff().index.max()).sum() >= 505   # 504 returns need 505 prices


@needs_prices
def test_stock_and_ff_calendars_align():
    p = pd.read_parquet(PRICES, columns=["date", "ticker"])
    f = ff()
    days = pd.DatetimeIndex(sorted(p.loc[p["ticker"] == "SPY", "date"].unique()))
    span = days[(days >= days[days <= f.index.max()][-505]) & (days <= f.index.max())]
    assert span.difference(f.index).empty
    assert f.index[f.index >= span[0]].difference(span).empty
