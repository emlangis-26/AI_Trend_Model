"""Step 4 checks: groups partition the market control, basket construction, variance shares."""
import numpy as np
import pandas as pd
import pytest

from aibarra.clean import PROCESSED
from aibarra.portfolios import basket_caps, variance_shares
from aibarra.spec import load_spec

needs = pytest.mark.skipif(not (PROCESSED / "groups_H.parquet").exists(),
                           reason="run: python -m aibarra.portfolios")


def _reaggregate(k: str, prefix: str) -> pd.Series:
    g = pd.read_parquet(PROCESSED / f"groups_{k}.parquet")
    gc = pd.read_parquet(PROCESSED / f"group_caps_{k}.parquet")
    cols = [c for c in g.columns if c.startswith(prefix)]
    return (g[cols] * gc[cols]).sum(axis=1) / gc[cols].sum(axis=1)


@needs
@pytest.mark.parametrize("k", ["H", "S", "C"])
@pytest.mark.parametrize("prefix", ["IG:", "SEC:"])
def test_groups_add_up_to_market_control(k, prefix):
    # Industry groups (and sectors) partition the ex-basket market, so their
    # cap-weighted sum must equal MKT_ex_k exactly. The identity in Section 6 rests on this.
    f = pd.read_parquet(PROCESSED / "factors.parquet")
    assert np.allclose(_reaggregate(k, prefix), f[f"MKT_ex_{k}"], atol=1e-12)


@needs
def test_group_counts():
    g = pd.read_parquet(PROCESSED / "groups_H.parquet")
    assert sum(c.startswith("IG:") for c in g.columns) == 25
    assert sum(c.startswith("SEC:") for c in g.columns) == 11
    assert not g.isna().any().any()


@needs
def test_baskets_complete():
    b = pd.read_parquet(PROCESSED / "baskets.parquet")
    assert {f"{k}_{w}" for k in "HSC" for w in ["eq", "cap", "ivol"]} == set(b.columns)
    assert len(b) == 504 and not b.isna().any().any()


def test_alphabet_basket_cap_is_combined():
    spec = load_spec()
    c = pd.DataFrame({"MSFT": [10.0], "GOOGL": [3.0], "GOOG": [2.0], "META": [4.0], "AMZN": [5.0]})
    out = basket_caps(c, spec["factors"]["H"]["tickers"], spec)
    assert out["GOOGL"].iloc[0] == 5.0 and "GOOG" not in out.columns


def test_variance_shares_sum_to_one_and_equal_for_iid():
    rng = np.random.default_rng(0)
    r = pd.DataFrame(rng.normal(size=(20000, 4)), columns=list("ABCD"))
    vs = variance_shares(r, pd.Series(0.25, index=r.columns))
    assert np.isclose(vs.sum(), 1) and np.allclose(vs, 0.25, atol=0.02)
