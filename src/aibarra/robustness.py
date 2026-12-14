"""Step 8: core robustness checks for each reported view (H, S, C).

Survival rule (config/spec.yaml `robustness.survival_rule`, fixed before results): a
significant group survives a check if its AI beta keeps the same sign and passes BH-FDR
(q <= 0.10) within its family under the altered specification. Placebo band held at
its headline value.

Checks:
  drop_top5_abs_ai_days   drop the 5 days with the largest |AI factor|, re-run
  exclude_earnings_days   drop the view's own basket earnings reaction days, re-run
  cap_weighted_basket     cap-weighted basket (C also: equal-weighted)
  ff_market               Fama-French market factor instead of MKT_ex
  fdr_by                  Benjamini-Yekutieli instead of BH (from Step 7)
  placebo_aapl_tsla_pool  placebo pool with Apple and Tesla (from Step 7)
  joint_h_s               H and S entered jointly (H and S views only)
  prior_year              same regressions on the pre-period (regime comparison)
  raw_corr_sign           sign of raw correlation agrees with the beta (informational)
  placebo_growth_matched  outside the growth-matched placebo range (added Step 13, after the
                          freeze; None = fewer than 100 clean draws, no decision)

Run:  python -m aibarra.robustness  -> results/day8_robustness_{H,S,C}.csv, results/day8_summary.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from aibarra.clean import PROCESSED
from aibarra.model import Data, ai_factor, basket_weighting, controls, run
from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec


def ig(res: pd.DataFrame) -> pd.DataFrame:
    return res[res["group"].str.startswith("IG:")].set_index("group")


def top_ai_days(data, spec, k, days, n=5) -> pd.DatetimeIndex:
    f = data.factors.loc[days]
    ai = ai_factor(data.baskets.loc[days, f"{k}_{basket_weighting(spec, k)}"] - f["RF"], controls(f, k, spec))
    return ai.abs().nlargest(n).index


def earnings_days(spec, k, days) -> pd.DatetimeIndex:
    e = pd.read_parquet(PROCESSED / "earnings.parquet")
    e = e[e["ticker"].isin(spec["factors"][k]["tickers"])]
    return pd.DatetimeIndex(e["reaction_date"].dropna().unique()).intersection(days)


def joint_view(spec, k) -> pd.DataFrame | None:
    if k not in ("H", "S"):
        return None
    j = pd.read_csv(RESULTS / "day7_joint_full.csv")
    j = j[(j["term"] == f"AI_{k}") & j["group"].str.startswith("IG:")].set_index("group")
    flagged = {f"IG:{g}" for g in spec["flags"][k]}
    fam = ~j.index.isin(flagged)
    j["q_bh"] = np.nan
    j.loc[fam, "q_bh"] = multipletests(j.loc[fam, "p"], method="fdr_bh")[1]
    return j.rename(columns={"beta": "beta_AI"})


def survives(base_beta: float, alt: pd.Series | None, q: float) -> bool | None:
    if alt is None:
        return None
    return bool(np.sign(alt["beta_AI"]) == np.sign(base_beta) and alt["q_bh"] <= q)


def main():
    spec = load_spec()
    data = Data.load()
    n_an = spec["data"]["analysis_days"]
    days, pre = data.factors.index[-n_an:], data.factors.index[:-n_an]
    q = spec["significance"]["fdr_q"]
    summary = {"survival_rule": spec["robustness"]["survival_rule"]}

    for k in spec["reported_factors"]:
        base = pd.read_csv(RESULTS / f"day7_significance_{k}.csv").set_index("group")
        dropped = top_ai_days(data, spec, k, days)
        earn = earnings_days(spec, k, days)
        alts = {
            "drop_top5_abs_ai_days": ig(run(data, spec, k, days.difference(dropped), prefixes=("IG:",))),
            "exclude_earnings_days": ig(run(data, spec, k, days.difference(earn), prefixes=("IG:",))),
            "cap_weighted_basket": ig(run(data, spec, k, days, weighting="cap", prefixes=("IG:",))),
            "ff_market": ig(run(data, spec, k, days, market="ff", prefixes=("IG:",))),
            "prior_year": ig(run(data, spec, k, pre, prefixes=("IG:",))),
        }
        if k == "C":
            alts["equal_weighted_basket"] = ig(run(data, spec, k, days, weighting="eq", prefixes=("IG:",)))
        joint = joint_view(spec, k)
        if joint is not None:
            alts["joint_h_s"] = joint

        table = base[["beta_AI", "q_bh", "significant", "flagged", "raw_corr"]].copy()
        for name, alt in alts.items():
            table[f"{name}_beta"] = alt["beta_AI"]
            table[f"{name}_q"] = alt["q_bh"]
        table["raw_corr_sign_agrees"] = np.sign(table["raw_corr"]) == np.sign(table["beta_AI"])
        table["fdr_by_pass"] = base["significant_by"]
        table["placebo_aapl_tsla_pass"] = base["significant_aapl_tsla_pool"]
        gpath = RESULTS / f"day13_placebo_{k}_growth_matched.csv"
        growth = pd.read_csv(gpath).set_index("group") if gpath.exists() else None
        if growth is not None:
            table["growth_placebo_pct"] = growth["placebo_pct"]
            table["growth_placebo_sufficient"] = growth["sufficient_draws"]
            table["growth_placebo_outside_band"] = growth["outside_band"]
        table.to_csv(RESULTS / f"day8_robustness_{k}.csv")

        sig = table[table["significant"]]
        per_group = {}
        for g, row in sig.iterrows():
            checks = {name: survives(row["beta_AI"], alt.loc[g] if g in alt.index else None, q)
                      for name, alt in alts.items() if name != "prior_year"}
            if growth is not None:
                # Step 13 addition: None when the group has too few clean draws for a decision
                gr = growth.loc[g]
                checks["placebo_growth_matched"] = bool(gr["outside_band"]) if gr["sufficient_draws"] else None
            checks["fdr_by"] = bool(row["fdr_by_pass"])
            checks["placebo_aapl_tsla_pool"] = bool(row["placebo_aapl_tsla_pass"])
            checks["raw_corr_sign_agrees"] = bool(row["raw_corr_sign_agrees"])
            checks["significant_in_prior_year"] = survives(row["beta_AI"], alts["prior_year"].loc[g], q)
            per_group[g[3:]] = checks
        counts = {}
        for c in (next(iter(per_group.values())).keys() if per_group else []):
            counts[c] = sum(bool(v[c]) for v in per_group.values())
        if growth is not None:
            counts["placebo_growth_matched_insufficient_draws"] = sum(v.get("placebo_growth_matched") is None for v in per_group.values())
        both = [g for g, v in per_group.items() if v["drop_top5_abs_ai_days"] and v["exclude_earnings_days"]]

        py = alts["prior_year"]
        fam = ~py.index.isin({f"IG:{x}" for x in spec["flags"][k]})
        rank_corr = float(base.loc[py.index[fam], "beta_AI"].rank().corr(py.loc[fam, "beta_AI"].rank()))
        summary[k] = {
            "significant": len(per_group),
            "survival_counts": counts,
            "survive_drop_days_and_earnings": both,
            "per_group": per_group,
            "dropped_top5_days": [d.date().isoformat() for d in sorted(dropped)],
            "earnings_days_excluded": len(earn),
            "prior_year": {"fdr_pass_in_family": int((py.loc[fam, "q_bh"] <= q).sum()),
                           "family_size": int(fam.sum()),
                           "rank_corr_with_analysis_period": round(rank_corr, 3)},
        }

    y = len(summary["H"]["survive_drop_days_and_earnings"])
    hl = json.loads((RESULTS / "day7_headline.json").read_text())
    if hl["sentence_template"] == "results":
        hl["sentence"] = hl["sentence"].replace("{Y}", str(y))
    hl["Y"] = y
    hl.pop("sentence_note", None)
    (RESULTS / "day8_headline.json").write_text(json.dumps(hl, indent=2))
    (RESULTS / "day8_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "per_group"} if isinstance(v, dict) else v
                      for k, v in summary.items()}, indent=1))
    for k in spec["reported_factors"]:
        print(f"\n{k} per group:")
        print(pd.DataFrame(summary[k]["per_group"]).T.to_string())
    print("\nHEADLINE:", hl["sentence"])


if __name__ == "__main__":
    main()
