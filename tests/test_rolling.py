"""Step 7: rolling windows and the significance rule."""
import numpy as np
import pandas as pd
import pytest

from aibarra.portfolios import RESULTS

needs = pytest.mark.skipif(not (RESULTS / "rolling.parquet").exists(), reason="run: python -m aibarra.rolling")


@needs
@pytest.mark.parametrize("k", ["H", "S", "C"])
def test_last_252_window_equals_full_period(k):
    """The 252-day window ending on the last analysis day is the full period, so the fast
    estimator must reproduce the Step 5 statsmodels results exactly."""
    roll = pd.read_parquet(RESULTS / "rolling.parquet")
    last = roll[(roll.model == k) & (roll.window == 252) & (roll.end == roll.end.max())].set_index("group")
    d5 = pd.read_csv(RESULTS / "day5_full_period.csv")
    d5 = d5[d5.factor == k].set_index("group")
    g = d5.index
    assert np.allclose(last.loc[g, "beta"], d5["beta_AI"], rtol=1e-8)
    assert np.allclose(last.loc[g, "se"], d5["se_AI"], rtol=1e-8)
    assert np.allclose(last.loc[g, "added_r2"], d5["added_r2"], rtol=1e-6, atol=1e-12)


@needs
def test_rolling_shape():
    roll = pd.read_parquet(RESULTS / "rolling.parquet")
    assert roll.end.nunique() == 252 and set(roll.window) == {60, 126, 252}
    assert set(roll.model) == {"H", "S", "C", "HS"}
    assert not roll[["beta", "se"]].isna().any().any()


@needs
def test_significant_requires_both_tests_and_family():
    for k in ["H", "S", "C"]:
        s = pd.read_csv(RESULTS / f"day7_significance_{k}.csv")
        sig = s[s.significant]
        assert sig.in_family.all() and sig.fdr_pass.all() and sig.outside_band.all()
        assert not s[s.flagged].significant.any()
