"""Step 7: rolling-window AI betas for factors H, S and the joint H+S model.

For each window length w in {60, 126, 252} and each end date in the analysis period,
the factor is orthogonalized to the controls inside the window, then every group is
regressed on controls + factor(s) with Newey-West errors. Rolling estimates overlap
and are descriptive only: no significance tests are claimed on them.

Model specs:
  H   groups_H, MKT_ex_H, factor AI_H
  S   groups_S, MKT_ex_S, factor AI_S
  C   groups_C, MKT_ex_C, factor AI_C (combined basket, inverse-volatility weights)
  HS  groups_C, MKT_ex_C, factors AI_H and AI_S jointly (both orthogonalized to the controls)

Run:  python -m aibarra.rolling     -> results/rolling.parquet, results/day7_joint_full.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from aibarra.fast import hac_ols, normal_p, orthogonalize
from aibarra.model import Data, basket_weighting, controls
from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec

SPECS = {"H": ("H", ["H"]), "S": ("S", ["S"]), "C": ("C", ["C"]), "HS": ("C", ["H", "S"])}


def window_fit(data, spec, model, days):
    """One window: returns a long DataFrame of AI-term estimates for every group."""
    grp_key, terms = SPECS[model]
    f = data.factors.loc[days]
    X = controls(f, grp_key, spec)
    Xc = np.column_stack([np.ones(len(days)), X.values])
    B_ex = np.column_stack([data.baskets.loc[days, f"{t}_{basket_weighting(spec, t)}"].values - f["RF"].values
                            for t in terms])
    A = orthogonalize(Xc, B_ex)
    groups = data.groups[grp_key].loc[days]
    Y = groups.sub(f["RF"], axis=0).values
    Z = np.column_stack([Xc, A])
    B, se, E = hac_ols(Z, Y, spec["model"]["hac_lags"])
    Er = Y - Xc @ np.linalg.lstsq(Xc, Y, rcond=None)[0]
    sst = ((Y - Y.mean(axis=0)) ** 2).sum(axis=0)
    added_r2 = ((Er ** 2).sum(axis=0) - (E ** 2).sum(axis=0)) / sst
    rows = []
    for j, term in enumerate(terms):
        i = Xc.shape[1] + j
        t = B[i] / se[i]
        rows.append(pd.DataFrame({
            "model": model, "term": f"AI_{term}", "group": groups.columns, "beta": B[i], "se": se[i],
            "t": t, "p": normal_p(t), "added_r2": added_r2,
        }))
    return pd.concat(rows, ignore_index=True)


def run_all(data, spec) -> pd.DataFrame:
    n_an = spec["data"]["analysis_days"]
    idx = data.factors.index
    ends = idx[-n_an:]
    out = []
    for model in SPECS:
        for w in spec["model"]["windows"]["rolling"]:
            for d in ends:
                pos = idx.get_loc(d)
                days = idx[pos - w + 1: pos + 1]
                res = window_fit(data, spec, model, days)
                res["window"], res["end"] = w, d
                out.append(res)
    return pd.concat(out, ignore_index=True)


def main():
    spec = load_spec()
    data = Data.load()
    roll = run_all(data, spec)
    roll.to_parquet(RESULTS / "rolling.parquet", index=False)

    full_days = data.factors.index[-spec["data"]["analysis_days"]:]
    joint = window_fit(data, spec, "HS", full_days)
    joint.to_csv(RESULTS / "day7_joint_full.csv", index=False)
    print(f"rolling: {len(roll):,} rows; models {sorted(roll.model.unique())}, windows "
          f"{sorted(roll.window.unique())}, {roll.end.nunique()} end dates")
    piv = joint[joint.group.str.startswith("IG:")].pivot(index="group", columns="term", values=["beta", "t"])
    piv.index = piv.index.str[3:]
    print("\nJoint H+S model, full analysis period:")
    print(piv.round(3).sort_values(("beta", "AI_H"), ascending=False).to_string())


if __name__ == "__main__":
    main()
