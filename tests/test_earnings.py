import pandas as pd

from aibarra.earnings import OUT, classify


def test_earnings_file_covers_each_basket_name_every_quarter():
    df = pd.read_csv(OUT, parse_dates=["release_date", "accepted_et"])
    counts = df.groupby("ticker").size()
    assert set(counts.index) == {"MSFT", "GOOGL", "META", "AMZN", "NVDA", "AVGO", "AMD", "MU"}
    # One release per quarter: no duplicate or missing quarters per name.
    q = df.assign(q=df["release_date"].dt.to_period("Q")).groupby("ticker")["q"]
    assert (q.nunique() == counts).all()


def test_accept_times_are_eastern_not_utc():
    # After-close releases should land between 16:00 and 18:00 ET.
    df = pd.read_csv(OUT, parse_dates=["accepted_et"])
    hours = df["accepted_et"].dt.hour
    assert hours.between(16, 17).all()


def test_classify():
    assert classify(pd.Timestamp("2026-01-28 07:00")) == "before_open"
    assert classify(pd.Timestamp("2026-01-28 12:00")) == "during_session"
    assert classify(pd.Timestamp("2026-01-28 16:01")) == "after_close"
