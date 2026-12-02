from aibarra.gics import INDUSTRY_GROUPS, SUB_TO_GROUP, add_industry_group
from aibarra.pull import latest_constituents
from aibarra.spec import load_spec


def test_groups_match_locked_spec():
    assert INDUSTRY_GROUPS == load_spec()["groupings"]["industry_groups"]


def test_each_sub_industry_maps_to_one_group():
    # dict construction would silently keep the last group for a duplicate name
    from aibarra.gics import _GROUPS
    subs = [s for v in _GROUPS.values() for s in v]
    assert len(subs) == len(set(subs)) == len(SUB_TO_GROUP)


def test_every_constituent_maps_and_all_25_groups_present():
    df = add_industry_group(latest_constituents())
    assert df["industry_group"].nunique() == 25


def test_known_classifications():
    df = add_industry_group(latest_constituents()).set_index("ticker")["industry_group"]
    assert df["MSFT"] == "Software & Services"
    assert df["GOOGL"] == df["GOOG"] == df["META"] == "Media & Entertainment"
    assert df["AMZN"] == "Consumer Discretionary Distribution & Retail"
    assert df["NVDA"] == df["MU"] == "Semiconductors & Semiconductor Equipment"
    assert df["EQIX"] == "Equity Real Estate Investment Trusts (REITs)"
