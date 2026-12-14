"""Step 3 checks. Unit tests 1-2 from the plan need processed data and skip without it;
the function tests use small synthetic inputs and always run."""
import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from aibarra.clean import PROCESSED, cap_weighted, d10y, daily_returns, reaction_days

FACTORS = PROCESSED / "factors.parquet"
needs_processed = pytest.mark.skipif(not FACTORS.exists(), reason="run: python -m aibarra.clean")


# ---------------------------------------------------------------- plan unit tests 1-2
@needs_processed
def test_unit1_rebuilt_sp500_market_beta_near_one():
    f = pd.read_parquet(FACTORS)
    m = sm.OLS(f["SP500_rebuilt"] - f["RF"], sm.add_constant(f["MKT_ff"])).fit()
    assert 0.95 < m.params["MKT_ff"] < 1.05


@needs_processed
def test_unit2_rebuilt_sp500_tracks_spy():
    f = pd.read_parquet(FACTORS)
    assert f["SP500_rebuilt"].corr(f["SPY"]) > 0.99


@needs_processed
def test_processed_factors_complete():
    f = pd.read_parquet(FACTORS)
    assert len(f) == 504 and not f.isna().any().any()


@needs_processed
def test_market_controls_exclude_both_alphabet_lines():
    r = pd.read_parquet(PROCESSED / "returns.parquet")
    c = pd.read_parquet(PROCESSED / "caps.parquet")
    f = pd.read_parquet(FACTORS)
    manual = cap_weighted(r, c, {"MSFT", "GOOGL", "GOOG", "META", "AMZN"})
    assert np.allclose(manual, f["MKT_ex_H"])
    with_goog = cap_weighted(r, c, {"MSFT", "GOOGL", "META", "AMZN"})
    assert not np.allclose(with_goog, f["MKT_ex_H"])


# ---------------------------------------------------------------- function tests
def test_returns_never_span_a_gap():
    adj = pd.DataFrame({"A": [100, 110, np.nan, 121]})
    r = daily_returns(adj)["A"]
    assert np.isclose(r[1], 0.10) and np.isnan(r[2]) and np.isnan(r[3])


def test_cap_weighted_renormalizes_over_names_with_returns():
    r = pd.DataFrame({"A": [0.01, 0.02], "B": [0.03, np.nan]})
    w = pd.DataFrame({"A": [1.0, 1.0], "B": [3.0, 3.0]})
    out = cap_weighted(r, w)
    assert np.isclose(out[0], 0.025) and np.isclose(out[1], 0.02)
    assert np.isclose(cap_weighted(r, w, {"B"})[0], 0.01)


def test_d10y_is_zero_on_bond_holiday():
    cal = pd.to_datetime(["2025-10-10", "2025-10-13", "2025-10-14"])   # 10-13 Columbus Day
    dgs = pd.DataFrame({"DGS10": [4.00, np.nan, 4.05]}, index=cal)
    out = d10y(dgs, cal)
    assert out.iloc[1] == 0 and np.isclose(out.iloc[2], 0.05)


def test_after_close_release_reacts_next_trading_day():
    cal = pd.to_datetime(["2026-01-28", "2026-01-29", "2026-01-30"])
    e = pd.DataFrame({"release_date": ["2026-01-28", "2026-01-28"],
                      "timing": ["after_close", "before_open"]})
    out = reaction_days(e, cal)["reaction_date"].tolist()
    assert out == [pd.Timestamp("2026-01-29"), pd.Timestamp("2026-01-28")]
