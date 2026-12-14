"""Step 8: frozen export and robustness outputs."""
import hashlib
import json

import pytest

from aibarra.portfolios import RESULTS

SITE = RESULTS / "site_data.json"
needs = pytest.mark.skipif(not SITE.exists(), reason="run: python -m aibarra.export")


@pytest.fixture(scope="module")
def site():
    return json.loads(SITE.read_text())


@needs
def test_headline_is_filled(site):
    s = site["meta"]["headline_sentence"]
    assert "{X}" not in s and "{Y}" not in s


@needs
def test_all_views_present(site):
    for block in ["full", "placebo", "scenario", "robustness", "robustness_summary"]:
        assert set(site[block]) == {"H", "S", "C"}, block


@needs
def test_scenario_has_10_up_and_10_down_days(site):
    for k, sc in site["scenario"].items():
        dirs = [d["direction"] for d in sc["days"]]
        assert dirs.count("up") == 10 and dirs.count("down") == 10, k
        assert all(len(v["raw"]) == 20 for v in sc["groups"].values())


@needs
def test_significant_rows_match_headline(site):
    for k, v in site["meta"]["views"].items():
        n = sum(1 for r in site["full"][k] if r.get("significant"))
        assert n == v["significant"], k


@needs
def test_rolling_series_lengths(site):
    n = len(site["rolling"]["dates"])
    assert n == 252
    for model, by_w in site["rolling"]["series"].items():
        for w, groups in by_w.items():
            assert all(len(g["beta"]) == n for g in groups.values()), (model, w)


@needs
def test_freeze_keeps_original_time_and_logs_amendments():
    m = json.loads((RESULTS / "FROZEN.json").read_text())
    assert m["frozen_utc"].startswith("2026-12-02")
    assert any("growth-matched" in a["description"] for a in m.get("amendments", []))
    # the headline file must not have been touched by any amendment
    assert all("day8_headline.json" not in a["files_changed_or_added"] for a in m["amendments"])


@needs
def test_growth_matched_check_present_for_every_significant_group(site):
    for k, rows in site["full"].items():
        for r in rows:
            if r.get("significant"):
                assert "placebo_growth_matched" in r["robustness"], (k, r["group"])


@needs
def test_exploratory_outputs_cover_all_views_and_groups():
    import pandas as pd
    for name in ["day14_lagged.csv", "day14_updown.csv"]:
        d = pd.read_csv(RESULTS / name)
        assert set(d.factor) == {"H", "S", "C"} and (d.groupby("factor").size() == 25).all(), name


@needs
def test_frozen_hashes_match():
    m = json.loads((RESULTS / "FROZEN.json").read_text())
    for name, h in m["sha256"].items():
        assert hashlib.sha256((RESULTS / name).read_bytes()).hexdigest() == h, name
