"""Rolling correlation between the hyperscaler and semis baskets (site chart: "Spenders and
suppliers came apart"). Descriptive; added after the freeze as a site exhibit.

Daily excess returns of the equal-weighted H and S baskets, correlated over a rolling 63-trading-day
window across the full 504-day sample (pre-period plus analysis period). Also reports the
full-period raw and residual (after controls) correlations from the Step 4 separation check.

Run:  python -m aibarra.decoupling   -> results/decoupling.json
"""
from __future__ import annotations

import json

import pandas as pd

from aibarra.clean import PROCESSED
from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec

WINDOW = 63


def main():
    spec = load_spec()
    f = pd.read_parquet(PROCESSED / "factors.parquet")
    b = pd.read_parquet(PROCESSED / "baskets.parquet")
    h, s = b["H_eq"] - f["RF"], b["S_eq"] - f["RF"]
    roll = h.rolling(WINDOW).corr(s).dropna()
    n_an = spec["data"]["analysis_days"]
    days = f.index
    analysis, pre = days[-n_an:], days[:-n_an]
    sep = json.loads((RESULTS / "day4_weighting.json").read_text())["separation"]
    out = {
        "window_days": WINDOW,
        "dates": [d.date().isoformat() for d in roll.index],
        "corr": [round(float(x), 4) for x in roll.values],
        "analysis_start": analysis[0].date().isoformat(),
        "pre_period_corr": round(float(h.loc[pre].corr(s.loc[pre])), 3),
        "analysis_corr": round(float(h.loc[analysis].corr(s.loc[analysis])), 3),
        "analysis_residual_corr": round(float(sep["residual_corr_H_S"]), 3),
    }
    (RESULTS / "decoupling.json").write_text(json.dumps(out, separators=(",", ":")))
    print({k: v for k, v in out.items() if k not in ("dates", "corr")}, "| points:", len(out["corr"]),
          "| range:", min(out["corr"]), "to", max(out["corr"]))


if __name__ == "__main__":
    main()
