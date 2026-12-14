"""Step 6: placebo machinery."""
import numpy as np
import pandas as pd
import pytest

from aibarra.clean import PROCESSED, cap_weighted
from aibarra.model import Data, ai_factor, controls, fit_group
from aibarra.placebo import build_pool, draw_baskets, placebo_betas, remove_names
from aibarra.portfolios import RESULTS, group_definitions
from aibarra.spec import basket_exclusions, load_spec

needs = pytest.mark.skipif(not (RESULTS / "placebo_draws_H.csv").exists(),
                           reason="run: python -m aibarra.placebo")


@pytest.fixture(scope="module")
def ctx():
    spec = load_spec()
    data = Data.load()
    return dict(spec=spec, data=data,
                members=pd.read_parquet(PROCESSED / "members.parquet"),
                returns=pd.read_parquet(PROCESSED / "returns.parquet"),
                caps=pd.read_parquet(PROCESSED / "caps.parquet"),
                days=data.factors.index[-spec["data"]["analysis_days"]:])


def test_remove_names_matches_recomputing_from_scratch():
    r = pd.DataFrame({"A": [0.01, 0.02], "B": [0.03, -0.01], "C": [-0.02, 0.04]})
    w = pd.DataFrame({"A": [1.0, 1.1], "B": [2.0, 2.2], "C": [3.0, 2.9]})
    full = cap_weighted(r, w)
    out = remove_names(full, w.sum(axis=1), r[["B"]], w[["B"]])
    assert np.allclose(out, cap_weighted(r[["A", "C"]], w[["A", "C"]]))


def test_placebo_weights_mirror_real_basket_rule():
    from aibarra.placebo import placebo_weights
    pre = pd.DataFrame({"A": [0.01, -0.01, 0.01, -0.01], "B": [0.02, -0.02, 0.02, -0.02]})
    assert np.allclose(placebo_weights(("A", "B"), "eq", pre), [0.5, 0.5])
    assert np.allclose(placebo_weights(("A", "B"), "ivol", pre), [2 / 3, 1 / 3])   # B twice as volatile


@needs
def test_combined_placebo_uses_inverse_vol():
    import json
    q = json.loads((RESULTS / "day6_placebo_quality_C.json").read_text())
    assert q["basket_weighting"] == "ivol"


def test_draws_are_distinct_no_repeats_and_reproducible():
    cands = {n: pd.Series(1.0, index=[f"{n}{i}" for i in range(5)] + ["X", "Y"]) for n in "ABCD"}
    d1, d2 = draw_baskets(cands, 300, 7), draw_baskets(cands, 300, 7)
    assert d1 == d2
    assert all(len(set(d)) == 4 for d in d1)
    assert len({frozenset(d) for d in d1}) == 300


@needs
def test_pool_excludes_ai_names(ctx):
    pool = build_pool(ctx["spec"], ctx["members"], ctx["returns"], ctx["caps"], ctx["days"][0],
                      basket_exclusions(ctx["spec"], "H"))
    banned = {"AAPL", "TSLA", "CEG", "VST", "PWR", "NVDA", "MSFT", "GOOG", "GOOGL", "EQIX", "DLR", "GEV"}
    assert not banned & set(pool) and len(pool) == ctx["spec"]["placebo"]["pool"]["size"]


@needs
def test_shortcut_beta_matches_full_rebuild_for_a_real_draw(ctx):
    """For one saved draw: rebuild groups and market from constituents without the drawn
    names, orthogonalize, run the full regression; compare with the fast path."""
    spec, data, days = ctx["spec"], ctx["data"], ctx["days"]
    draw = tuple(pd.read_csv(RESULTS / "placebo_draws_H.csv", index_col="draw").iloc[0])
    defs = group_definitions(ctx["members"], spec)
    membership = {g: set(t) for g, t in defs.items()}
    fast = placebo_betas(data, spec, "H", days, [draw], membership, ctx["returns"], ctx["caps"]).iloc[0]

    r, c = ctx["returns"].loc[days], ctx["caps"].loc[days]
    excl = basket_exclusions(spec, "H") | set(draw)
    f = data.factors.loc[days]
    X = controls(f, "H", spec)
    ig = [t for g, ts in defs.items() if g.startswith("IG:") for t in ts]
    X["MKT_ex"] = cap_weighted(r[ig], c[ig], excl) - f["RF"]
    ai = ai_factor(r[list(draw)].mean(axis=1) - f["RF"], X)
    for g in ["IG:Capital Goods", "IG:Utilities", "IG:Consumer Staples Distribution & Retail"]:
        y = cap_weighted(r[defs[g]], c[defs[g]], excl) - f["RF"]
        slow = fit_group(y, X, ai, 5)["beta_AI"]
        assert np.isclose(fast[g], slow, rtol=1e-8), g
