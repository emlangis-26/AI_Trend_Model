"""Step 14 buffer-step checks (listed in config/spec.yaml `robustness.buffer_day` before results).
Exploratory and descriptive: no significance claims, no FDR.

  lagged   r_g,t = a + controls_t + b0*AI_t + b1*AI_{t-1} + ... + b5*AI_{t-5} + e
           Reports b0, the sum of lags 1-5, and a Newey-West Wald test that lags 1-5 are all zero.
           Do groups keep reacting to AI moves in the days after?
  updown   r_g,t = a + controls_t + b_up*AI_t*[AI_t>0] + b_down*AI_t*[AI_t<0] + e
           Do groups respond differently to AI rallies and AI sell-offs?

The AI factor is orthogonalized to the controls over the full analysis period, as in the
headline. Run:  python -m aibarra.exploratory  -> results/day14_lagged.csv, results/day14_updown.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from aibarra.model import Data, ai_factor, basket_weighting, controls
from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec

LAGS = 5


def view_inputs(data, spec, k, days):
    f = data.factors.loc[days]
    X = controls(f, k, spec)
    ai = ai_factor(data.baskets.loc[days, f"{k}_{basket_weighting(spec, k)}"] - f["RF"], X)
    groups = data.groups[k].loc[days]
    ig = [g for g in groups.columns if g.startswith("IG:")]
    return f, X, ai, groups[ig]


def lagged(data, spec, k, days):
    f, X, ai, G = view_inputs(data, spec, k, days)
    lagged_ai = pd.concat({f"AI_L{l}": ai.shift(l) for l in range(LAGS + 1)}, axis=1)
    Z = sm.add_constant(pd.concat([X, lagged_ai], axis=1)).iloc[LAGS:]   # drop rows without full lags
    lag_cols = [f"AI_L{l}" for l in range(1, LAGS + 1)]
    R = np.zeros((LAGS, Z.shape[1]))
    for i, c in enumerate(lag_cols):
        R[i, Z.columns.get_loc(c)] = 1
    rows = []
    for g in G.columns:
        y = (G[g] - f["RF"]).iloc[LAGS:]
        m = sm.OLS(y, Z).fit(cov_type="HAC", cov_kwds={"maxlags": spec["model"]["hac_lags"]})
        wald = m.wald_test(R, scalar=True)
        rows.append({"factor": k, "group": g, "beta_same_day": m.params["AI_L0"],
                     "sum_lags_1_5": float(m.params[lag_cols].sum()),
                     "wald_p_lags_1_5": float(wald.pvalue)})
    return pd.DataFrame(rows)


def updown(data, spec, k, days):
    f, X, ai, G = view_inputs(data, spec, k, days)
    up, down = (ai * (ai > 0)).rename("AI_up"), (ai * (ai < 0)).rename("AI_down")
    Z = sm.add_constant(pd.concat([X, up, down], axis=1))
    rows = []
    for g in G.columns:
        m = sm.OLS(G[g] - f["RF"], Z).fit(cov_type="HAC", cov_kwds={"maxlags": spec["model"]["hac_lags"]})
        diff = m.t_test("AI_up - AI_down = 0")
        rows.append({"factor": k, "group": g, "beta_up_days": m.params["AI_up"], "beta_down_days": m.params["AI_down"],
                     "p_difference": float(np.squeeze(diff.pvalue)), "n_up": int((ai > 0).sum()), "n_down": int((ai < 0).sum())})
    return pd.DataFrame(rows)


def main():
    spec = load_spec()
    data = Data.load()
    days = data.factors.index[-spec["data"]["analysis_days"]:]
    lag = pd.concat([lagged(data, spec, k, days) for k in spec["reported_factors"]], ignore_index=True)
    ud = pd.concat([updown(data, spec, k, days) for k in spec["reported_factors"]], ignore_index=True)
    lag.to_csv(RESULTS / "day14_lagged.csv", index=False)
    ud.to_csv(RESULTS / "day14_updown.csv", index=False)

    for k in spec["reported_factors"]:
        sig = pd.read_csv(RESULTS / f"day7_significance_{k}.csv")
        sig = set(sig.loc[sig.significant, "group"])
        l, u = lag[lag.factor == k].set_index("group"), ud[ud.factor == k].set_index("group")
        print(f"\n=== {k}: groups with lags 1-5 jointly nonzero at p<0.05: {int((l.wald_p_lags_1_5 < 0.05).sum())} of {len(l)} "
              f"(about {0.05 * len(l):.1f} expected by chance); up/down differ at p<0.05: {int((u.p_difference < 0.05).sum())}")
        show = l.loc[sorted(sig)].join(u.loc[sorted(sig), ["beta_up_days", "beta_down_days", "p_difference"]])
        show.index = show.index.str[3:]
        print(show.drop(columns="factor").round(3).to_string())


if __name__ == "__main__":
    main()
