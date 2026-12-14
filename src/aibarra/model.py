"""Step 5: orthogonalized AI factor and group regressions.

For factor k and a window of days:
  1. Controls X = [MKT_ex_k - RF, SMB, HML, RMW, CMA, MOM, d10y].
  2. AI factor = residual of (basket - RF) regressed on X within the window.
  3. For each group g: (r_g - RF) = a + X b + beta_AI * AI + e, Newey-West (HAC) errors.

Outputs per group: AI beta, HAC standard error, t, two-sided p, added R-squared
(full R-squared minus controls-only R-squared), raw correlation with the basket,
control betas, flag status. BH-FDR q-values are computed within the factor's family.

Run:  python -m aibarra.model     -> results/day5_full_period.csv
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

from aibarra.clean import PROCESSED
from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec

FACTORS = ["H", "S", "C"]


@dataclass
class Data:
    factors: pd.DataFrame
    baskets: pd.DataFrame
    groups: dict[str, pd.DataFrame]
    group_caps: dict[str, pd.DataFrame]

    @classmethod
    def load(cls) -> "Data":
        return cls(
            factors=pd.read_parquet(PROCESSED / "factors.parquet"),
            baskets=pd.read_parquet(PROCESSED / "baskets.parquet"),
            groups={k: pd.read_parquet(PROCESSED / f"groups_{k}.parquet") for k in FACTORS},
            group_caps={k: pd.read_parquet(PROCESSED / f"group_caps_{k}.parquet") for k in FACTORS},
        )


def controls(f: pd.DataFrame, k: str, spec: dict, market: str = "ex") -> pd.DataFrame:
    """Control matrix with the market control in excess-return form. market="ff" swaps
    in the Fama-French market factor (robustness check)."""
    X = pd.DataFrame(index=f.index)
    for c in spec["model"]["controls"]:
        if c == "MKT_ex":
            X["MKT_ex"] = f[f"MKT_ex_{k}"] - f["RF"] if market == "ex" else f["MKT_ff"]
        else:
            X[c] = f[c]
    return X


def basket_weighting(spec: dict, k: str) -> str:
    """Equal-weight unless Step 4 switched that basket to inverse volatility."""
    import json
    rep = json.loads((RESULTS / "day4_weighting.json").read_text())
    return {"equal": "eq", "inverse_vol": "ivol"}[rep["baskets"][k]["weighting"]]


def ai_factor(basket_ex: pd.Series, X: pd.DataFrame) -> pd.Series:
    """Residual of the basket's excess return on the controls, within the window."""
    return sm.OLS(basket_ex, sm.add_constant(X)).fit().resid.rename("AI")


def fit_group(y: pd.Series, X: pd.DataFrame, ai: pd.Series, lags: int) -> dict:
    Xc = sm.add_constant(X)
    restricted = sm.OLS(y, Xc).fit()
    full = sm.OLS(y, pd.concat([Xc, ai], axis=1)).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    out = {"beta_AI": full.params["AI"], "se_AI": full.bse["AI"], "t_AI": full.tvalues["AI"],
           "p_AI": full.pvalues["AI"], "r2_full": full.rsquared,
           "added_r2": full.rsquared - restricted.rsquared, "alpha_daily": full.params["const"]}
    for c in X.columns:
        out[f"b_{c}"] = full.params[c]
    return out


def run(data: Data, spec: dict, k: str, days: pd.DatetimeIndex, weighting: str | None = None,
        prefixes=("IG:", "SEC:", "SUB:"), market: str = "ex") -> pd.DataFrame:
    f = data.factors.loc[days]
    w = weighting or basket_weighting(spec, k)
    X = controls(f, k, spec, market)
    basket_ex = data.baskets.loc[days, f"{k}_{w}"] - f["RF"]
    ai = ai_factor(basket_ex, X)
    lags = spec["model"]["hac_lags"]
    flagged = {f"IG:{g}" for g in spec["flags"][k]}
    g = data.groups[k].loc[days]
    caps = data.group_caps[k].loc[days]

    rows = []
    for name in g.columns:
        if not name.startswith(prefixes):
            continue
        y = g[name] - f["RF"]
        res = fit_group(y, X, ai, lags)
        res.update(factor=k, weighting=w, group=name, flagged=name in flagged,
                   raw_corr=float(y.corr(basket_ex)), avg_cap=float(caps[name].mean()),
                   start=days[0].date().isoformat(), end=days[-1].date().isoformat(), n=len(days))
        rows.append(res)
    out = pd.DataFrame(rows)
    return add_fdr(out, spec)


def add_fdr(out: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """BH and BY q-values within the family: unflagged industry groups."""
    out = out.copy()
    fam = out["group"].str.startswith("IG:") & ~out["flagged"]
    out["in_family"] = fam
    for method, col in [(spec["significance"]["fdr_method"], "q_bh"),
                        (spec["significance"]["robustness_fdr_method"], "q_by")]:
        out[col] = np.nan
        out.loc[fam, col] = multipletests(out.loc[fam, "p_AI"], method=method)[1]
    out["fdr_pass"] = out["q_bh"] <= spec["significance"]["fdr_q"]
    return out


def identity_sum(res: pd.DataFrame) -> float:
    """Cap-weighted average AI beta across all 25 industry groups (should be ~0)."""
    ig = res[res["group"].str.startswith("IG:")]
    return float((ig["beta_AI"] * ig["avg_cap"]).sum() / ig["avg_cap"].sum())


def main():
    spec = load_spec()
    data = Data.load()
    days = data.factors.index[-spec["data"]["analysis_days"]:]
    res = pd.concat([run(data, spec, k, days) for k in FACTORS], ignore_index=True)
    res.to_csv(RESULTS / "day5_full_period.csv", index=False)

    for k in spec["reported_factors"]:
        r = res[(res["factor"] == k) & res["group"].str.startswith("IG:")].sort_values("beta_AI", ascending=False)
        print(f"\n=== Factor {k}: industry groups, full analysis period "
              f"({days[0].date()} to {days[-1].date()}) ===")
        show = r[["group", "beta_AI", "t_AI", "p_AI", "q_bh", "added_r2", "raw_corr", "flagged"]].copy()
        show["group"] = show["group"].str[3:]
        print(show.round(3).to_string(index=False))
        print(f"identity: cap-weighted average AI beta = {identity_sum(r):+.4f}; "
              f"FDR (BH q<=0.10) passes in family: {int(r['fdr_pass'].sum())} of {int(r['in_family'].sum())}")


if __name__ == "__main__":
    main()
