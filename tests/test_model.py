"""Step 5: plan unit tests 3 (FWL equality) and 4 (accounting identity)."""
import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from aibarra.clean import PROCESSED
from aibarra.model import Data, ai_factor, controls, fit_group, identity_sum, run
from aibarra.spec import load_spec

needs = pytest.mark.skipif(not (PROCESSED / "groups_H.parquet").exists(),
                           reason="run the pipeline through aibarra.portfolios")


@pytest.fixture(scope="module")
def setup():
    spec = load_spec()
    data = Data.load()
    days = data.factors.index[-spec["data"]["analysis_days"]:]
    return spec, data, days


@needs
@pytest.mark.parametrize("k", ["H", "S"])
def test_unit3_fwl_equality(setup, k):
    """beta_AI, its HAC t-stat and added R-squared are identical whether the regression
    uses the orthogonalized factor or the raw basket return with the same controls."""
    spec, data, days = setup
    f = data.factors.loc[days]
    X = controls(f, k, spec)
    basket_ex = (data.baskets.loc[days, f"{k}_eq"] - f["RF"]).rename("AI")
    ai = ai_factor(basket_ex, X)
    lags = spec["model"]["hac_lags"]
    for g in ["IG:Utilities", "IG:Banks", "IG:Semiconductors & Semiconductor Equipment"]:
        y = data.groups[k].loc[days, g] - f["RF"]
        orth, raw = fit_group(y, X, ai, lags), fit_group(y, X, basket_ex, lags)
        for key in ["beta_AI", "t_AI", "se_AI", "added_r2", "r2_full"]:
            assert np.isclose(orth[key], raw[key], rtol=1e-8, atol=1e-12), (g, key)


@needs
@pytest.mark.parametrize("k", ["H", "S", "C"])
def test_ai_factor_is_orthogonal_to_controls(setup, k):
    spec, data, days = setup
    f = data.factors.loc[days]
    X = controls(f, k, spec)
    ai = ai_factor(data.baskets.loc[days, f"{k}_eq"] - f["RF"], X)
    assert np.allclose(X.T @ ai, 0, atol=1e-10) and abs(ai.mean()) < 1e-12


@needs
@pytest.mark.parametrize("k", ["H", "S", "C"])
def test_unit4_identity_market_control_has_zero_ai_beta(setup, k):
    """Exact part: the market control is a regressor, so its own AI beta is exactly zero."""
    spec, data, days = setup
    f = data.factors.loc[days]
    X = controls(f, k, spec)
    ai = ai_factor(data.baskets.loc[days, f"{k}_eq"] - f["RF"], X)
    res = fit_group(X["MKT_ex"], X, ai, spec["model"]["hac_lags"])
    assert abs(res["beta_AI"]) < 1e-10


@needs
@pytest.mark.parametrize("k", ["H", "S", "C"])
def test_unit4_identity_group_betas_average_near_zero(setup, k):
    """Approximate part: cap-weighted average group AI beta is ~0. Not exact because group
    weights move daily; 0.02 is small next to group betas of 0.1-0.5."""
    spec, data, days = setup
    res = run(data, spec, k, days, prefixes=("IG:",))
    assert abs(identity_sum(res)) < 0.02


@needs
def test_family_sizes_match_spec(setup):
    spec, data, days = setup
    res = run(data, spec, "H", days, prefixes=("IG:",))
    assert res["in_family"].sum() == spec["headline"]["family_size"]
