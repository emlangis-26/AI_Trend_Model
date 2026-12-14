"""Step 4: group portfolios, AI baskets, variance-contribution check, H-S separation.

Group portfolios are built separately for each factor (H, S, C), excluding only that
factor's basket names (all share classes). Groups then add up to that factor's market
control MKT_ex_k, which is what makes the accounting identity exact.

Outputs (data/processed):
  groups_{H,S,C}.parquet       cap-weighted returns: 25 industry groups, 11 sectors, drill-downs
  group_caps_{H,S,C}.parquet   prior-day total cap per group (for identity test and placebo)
  baskets.parquet              {H,S,C}_{eq,cap,ivol} basket returns
Results:
  results/day4_weighting.json  variance shares, weighting decision, H-S correlation, VIFs

Run:  python -m aibarra.portfolios
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

from aibarra.clean import PROCESSED, cap_weighted
from aibarra.spec import ROOT, basket_exclusions, load_spec

RESULTS = ROOT / "results"
ANALYSIS_DAYS = 252


def load_processed():
    r = pd.read_parquet(PROCESSED / "returns.parquet")
    c = pd.read_parquet(PROCESSED / "caps.parquet")
    f = pd.read_parquet(PROCESSED / "factors.parquet")
    m = pd.read_parquet(PROCESSED / "members.parquet")
    return r, c, f, m


# ---------------------------------------------------------------- groups
def group_definitions(members: pd.DataFrame, spec: dict) -> dict[str, list[str]]:
    """Every portfolio we report: 25 industry groups, 11 sectors, sub-industry drill-downs."""
    m = members.set_index("yahoo_ticker")
    defs = {}
    for g in spec["groupings"]["industry_groups"]:
        defs[f"IG:{g}"] = m.index[m["industry_group"] == g].tolist()
    for s in sorted(m["sector"].unique()):
        defs[f"SEC:{s}"] = m.index[m["sector"] == s].tolist()
    for name, subs in spec["groupings"]["sub_industry_drilldown"].items():
        defs[f"SUB:{name}"] = m.index[m["sub_industry"].isin(subs)].tolist()
    return defs


def build_groups(r, c, defs, exclude):
    rets, caps = {}, {}
    for name, tickers in defs.items():
        cols = [t for t in tickers if t not in exclude and t in r.columns]
        rets[name] = cap_weighted(r[cols], c[cols])
        caps[name] = c[cols].where(r[cols].notna()).sum(axis=1, min_count=1)
    return pd.DataFrame(rets), pd.DataFrame(caps)


# ---------------------------------------------------------------- baskets
def basket_caps(c: pd.DataFrame, tickers: list[str], spec: dict) -> pd.DataFrame:
    """Prior-day caps for basket names; dual-class companies use combined cap of all lines."""
    caps = c[tickers].copy()
    for sc in spec["universe"]["share_classes"].values():
        if sc["basket_ticker"] in tickers:
            caps[sc["basket_ticker"]] = c[sc["all_tickers"]].sum(axis=1)
    return caps


def inverse_vol_weights(r: pd.DataFrame) -> pd.Series:
    w = 1 / r.std()
    return w / w.sum()


def build_baskets(r, c, spec, est_days):
    """Equal, cap and inverse-volatility versions of each basket. Inverse-vol weights are
    fixed, estimated on `est_days` (the pre-period) so they don't use analysis-period data."""
    out = {}
    for k in ["H", "S", "C"]:
        t = spec["factors"][k]["tickers"]
        out[f"{k}_eq"] = r[t].mean(axis=1)
        out[f"{k}_cap"] = cap_weighted(r[t], basket_caps(c, t, spec))
        out[f"{k}_ivol"] = r[t] @ inverse_vol_weights(r.loc[est_days, t])
    return pd.DataFrame(out)


# ---------------------------------------------------------------- checks
def variance_shares(r: pd.DataFrame, w: pd.Series) -> pd.Series:
    """Each name's share of basket variance: w_i (Σw)_i / w'Σw. Shares sum to 1."""
    cov = r.cov()
    contrib = w * (cov @ w)
    return contrib / contrib.sum()


def residual(y: pd.Series, X: pd.DataFrame) -> pd.Series:
    return sm.OLS(y, sm.add_constant(X)).fit().resid


def controls(f: pd.DataFrame, k: str, spec: dict) -> pd.DataFrame:
    cols = [f"MKT_ex_{k}" if c == "MKT_ex" else c for c in spec["model"]["controls"]]
    return f[cols]


def separation(f, baskets, spec, days):
    """H vs S on the analysis period. Both use the ex-C market control so the joint model
    has one consistent set of controls."""
    X = controls(f, "C", spec).loc[days]
    ex = lambda s: s.loc[days] - f.loc[days, "RF"]
    h_res = residual(ex(baskets["H_eq"]), X)
    s_res = residual(ex(baskets["S_eq"]), X)
    design = sm.add_constant(pd.concat([X, ex(baskets["H_eq"]).rename("H"),
                                        ex(baskets["S_eq"]).rename("S")], axis=1))
    vif = {col: float(variance_inflation_factor(design.values, i))
           for i, col in enumerate(design.columns) if col != "const"}
    return {"residual_corr_H_S": float(h_res.corr(s_res)),
            "raw_corr_H_S": float(ex(baskets["H_eq"]).corr(ex(baskets["S_eq"]))),
            "vif": vif}


def concentration(r, c, defs, spec, days) -> pd.DataFrame:
    """Per factor and group: member count and largest name's cap weight on the last
    analysis day. Groups above 50% are effectively single-stock and get labeled on the site."""
    rows = []
    for k in ["H", "S", "C"]:
        ex = basket_exclusions(spec, k)
        for name, tickers in defs.items():
            t = [x for x in tickers if x not in ex and r.loc[days, x].notna().any()]
            w = c.loc[days[-1], t]
            w = w / w.sum()
            rows.append({"factor": k, "group": name, "n_names": len(t),
                         "top_name": w.idxmax(), "top_weight": round(float(w.max()), 4),
                         "single_stock_dominated": bool(w.max() > 0.5)})
    return pd.DataFrame(rows)


def main():
    spec = load_spec()
    r, c, f, members = load_processed()
    analysis = r.index[-ANALYSIS_DAYS:]
    pre = r.index[:-ANALYSIS_DAYS]

    defs = group_definitions(members, spec)
    for k in ["H", "S", "C"]:
        g, gc = build_groups(r, c, defs, basket_exclusions(spec, k))
        g.to_parquet(PROCESSED / f"groups_{k}.parquet")
        gc.to_parquet(PROCESSED / f"group_caps_{k}.parquet")

    baskets = build_baskets(r, c, spec, pre)
    baskets.to_parquet(PROCESSED / "baskets.parquet")

    thr = spec["weighting"]["variance_share_threshold"]
    report = {"threshold": thr, "baskets": {}}
    for k in ["H", "S", "C"]:
        t = spec["factors"][k]["tickers"]
        entry = {}
        for label, days in [("analysis", analysis), ("pre", pre)]:
            vs = variance_shares(r.loc[days, t], pd.Series(1 / len(t), index=t))
            entry[f"var_share_{label}"] = vs.round(4).to_dict()
            entry[f"max_name_{label}"] = float(vs.max())
            if k == "C":
                entry[f"semis_share_{label}"] = float(vs[spec["factors"]["S"]["tickers"]].sum())
        worst = max(entry["max_name_analysis"], entry.get("semis_share_analysis", 0))
        entry["weighting"] = "inverse_vol" if worst > thr else "equal"
        report["baskets"][k] = entry

    sep = separation(f, baskets, spec, analysis)
    sep["H_S_not_separable"] = sep["residual_corr_H_S"] > spec["weighting"]["separation_corr_threshold"]
    report["separation"] = sep

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "day4_weighting.json").write_text(json.dumps(report, indent=2))
    concentration(r, c, defs, spec, analysis).to_csv(RESULTS / "day4_group_concentration.csv", index=False)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
