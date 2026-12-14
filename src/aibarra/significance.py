"""Step 7: apply the locked significance rule.

A group is significant only if BOTH hold (config/spec.yaml `significance`):
  1. BH-FDR q <= 0.10 on two-sided Newey-West p-values within the factor's family
     (unflagged industry groups), and
  2. its AI beta is outside the 5th-95th percentile band of its placebo distribution.

Also reported, not part of the headline: Benjamini-Yekutieli FDR, and the placebo pool
with Apple and Tesla added back.

Run:  python -m aibarra.significance
  -> results/day7_significance_{H,S}.csv, results/day7_headline.json
"""
from __future__ import annotations

import json

import pandas as pd

from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec


def combine(spec: dict, k: str) -> pd.DataFrame:
    d5 = pd.read_csv(RESULTS / "day5_full_period.csv")
    d5 = d5[(d5["factor"] == k) & d5["group"].str.startswith("IG:")]
    q = spec["significance"]["fdr_q"]
    pl = pd.read_csv(RESULTS / f"day6_placebo_{k}.csv")
    pl_rob = pd.read_csv(RESULTS / f"day6_placebo_{k}_with_aapl_tsla.csv")
    out = d5.merge(pl[["group", "placebo_pct", "placebo_p05", "placebo_p50", "placebo_p95",
                       "n_clean_draws", "outside_band"]], on="group")
    out = out.merge(pl_rob[["group", "placebo_pct", "outside_band"]].rename(
        columns={"placebo_pct": "placebo_pct_aapl_tsla", "outside_band": "outside_band_aapl_tsla"}), on="group")
    fam = out["in_family"]
    out["significant"] = fam & out["fdr_pass"] & out["outside_band"]
    out["significant_by"] = fam & (out["q_by"] <= q) & out["outside_band"]
    out["significant_aapl_tsla_pool"] = fam & out["fdr_pass"] & out["outside_band_aapl_tsla"]
    out["direction"] = out["beta_AI"].map(lambda b: "positive" if b > 0 else "negative")
    return out.sort_values("beta_AI", ascending=False)


def main():
    spec = load_spec()
    conc = pd.read_csv(RESULTS / "day4_group_concentration.csv")
    headline = {}
    for k in spec["reported_factors"]:
        out = combine(spec, k)
        c = conc[conc["factor"] == k].set_index("group")
        out["top_name"] = out["group"].map(c["top_name"])
        out["top_weight"] = out["group"].map(c["top_weight"])
        out["single_stock_dominated"] = out["group"].map(c["single_stock_dominated"])
        out.to_csv(RESULTS / f"day7_significance_{k}.csv", index=False)
        sig = out[out["significant"]]
        headline[k] = {
            "family_size": int(out["in_family"].sum()),
            "fdr_pass": int((out["fdr_pass"] & out["in_family"]).sum()),
            "outside_placebo_band": int((out["outside_band"] & out["in_family"]).sum()),
            "significant": int(len(sig)),
            "significant_groups": [
                {"group": g[3:], "beta_AI": round(b, 3), "q_bh": round(qv, 4), "placebo_pct": round(p, 1),
                 "top_name": t, "top_weight": round(w, 2)}
                for g, b, qv, p, t, w in sig[["group", "beta_AI", "q_bh", "placebo_pct", "top_name", "top_weight"]].values],
            "significant_by_fdr": int(out["significant_by"].sum()),
            "significant_aapl_tsla_pool": int(out["significant_aapl_tsla_pool"].sum()),
        }
    x = headline["H"]["significant"]
    s = spec["headline_sentences"]
    headline["headline_factor"] = spec["headline"]["factor"]
    headline["sentence_template"] = "results" if x > 0 else "null"
    headline["sentence"] = (s["results"].replace("{X}", str(x)) if x > 0 else s["null"])
    headline["sentence_note"] = "{Y} (survives dropping largest AI days and earnings days) is filled in Step 8."
    (RESULTS / "day7_headline.json").write_text(json.dumps(headline, indent=2))
    print(json.dumps(headline, indent=2))


if __name__ == "__main__":
    main()
