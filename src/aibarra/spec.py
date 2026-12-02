"""Load and validate the locked project specification (config/spec.yaml)."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = ROOT / "config" / "spec.yaml"


def load_spec(path: Path = SPEC_PATH) -> dict:
    with open(path) as f:
        spec = yaml.safe_load(f)
    validate(spec)
    return spec


def family(spec: dict, factor: str) -> list[str]:
    """Industry groups in a factor's FDR family: all groups minus that factor's flags."""
    flagged = set(spec["flags"][factor])
    return [g for g in spec["groupings"]["industry_groups"] if g not in flagged]


def basket_exclusions(spec: dict, factor: str) -> set[str]:
    """Every ticker removed from groups and the market control for this factor,
    including all share classes of basket companies."""
    tickers = set(spec["factors"][factor]["tickers"])
    for sc in spec["universe"]["share_classes"].values():
        if sc["basket_ticker"] in tickers:
            tickers |= set(sc["all_tickers"])
    return tickers


def validate(spec: dict) -> None:
    groups = spec["groupings"]["industry_groups"]
    assert len(groups) == 25 and len(set(groups)) == 25, "need 25 distinct GICS industry groups"

    for f, flagged in spec["flags"].items():
        unknown = set(flagged) - set(groups)
        assert not unknown, f"flags for {f} name unknown groups: {unknown}"

    h = spec["headline"]
    assert len(family(spec, h["factor"])) == h["family_size"], "headline family size mismatch"

    c = set(spec["factors"]["C"]["tickers"])
    assert c == set(spec["factors"]["H"]["tickers"]) | set(spec["factors"]["S"]["tickers"]), \
        "C must be the union of H and S"
    assert not set(spec["factors"]["H"]["tickers"]) & set(spec["factors"]["S"]["tickers"]), \
        "H and S must not overlap"

    assert set(spec["flags"]["C"]) == set(spec["flags"]["H"]) | set(spec["flags"]["S"]), \
        "C flags must be the union of H and S flags"

    lo, hi = spec["significance"]["placebo_band"]
    assert 0 < lo < hi < 100
    assert spec["model"]["windows"]["full"] == spec["data"]["analysis_days"], \
        "full window must equal the analysis period"
