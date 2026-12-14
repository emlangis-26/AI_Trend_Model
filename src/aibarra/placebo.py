"""Step 6: style-matched placebo test.

1. Pool: current S&P 500 members excluding AI-related groups, sub-industries and names
   (config/spec.yaml `placebo.pool`), with full price history; the 150 largest by
   market cap on the first analysis day.
2. Matching: on the pre-period, regress each stock's excess return on the controls
   (market control ex the real basket) and record its loadings on MKT_ex, HML and MOM
   plus residual volatility. For each basket name, its 8 nearest pool stocks by
   Mahalanobis distance are its candidates.
3. Draws: each draw picks one candidate per basket name (no repeats), equal-weighted
   like the real basket; 1,000 distinct draws, fixed seed.
4. Per draw: drawn names are removed from their groups and from the market control
   (the real basket stays excluded too, so group composition matches the real test
   apart from the drawn names). The pipeline is then identical: orthogonalize the
   placebo basket on the controls within the analysis window and compute every
   group's AI beta.

Because the orthogonalized factor is uncorrelated with the controls, a group's AI beta
equals AI'y / AI'AI (Frisch-Waugh-Lovell). tests/test_placebo.py checks this against
the full regression.

Run:  python -m aibarra.placebo
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import statsmodels.api as sm

from aibarra.clean import PROCESSED
from aibarra.model import Data, controls, run
from aibarra.portfolios import RESULTS
from aibarra.spec import basket_exclusions, load_spec

MATCH_VARS = ["beta_MKT_ex", "beta_HML", "beta_MOM", "resid_vol"]


# ---------------------------------------------------------------- pool and matching
def build_pool(spec, members, returns, caps, first_day, real_excl, add_back=()):
    p = spec["placebo"]["pool"]
    m = members.set_index("yahoo_ticker")
    bad = (m["industry_group"].isin(p["exclude_industry_groups"])
           | m["sub_industry"].isin(p["exclude_sub_industries"])
           | m.index.isin(p["exclude_tickers"]))
    all_basket = set().union(*(basket_exclusions(spec, k) for k in ["H", "S", "C"]))
    ok = m.index[~bad & ~m.index.isin(all_basket | set(real_excl))]
    ok = ok.union(pd.Index(list(add_back)))
    full = returns.columns[returns.notna().all()]          # full history: needed for matching
    ok = ok.intersection(full)
    return caps.loc[first_day, ok].nlargest(p["size"]).index.tolist()


def style_loadings(returns, X_pre, rf_pre, tickers) -> pd.DataFrame:
    Xc = sm.add_constant(X_pre)
    rows = {}
    for t in tickers:
        fit = sm.OLS(returns.loc[X_pre.index, t] - rf_pre, Xc).fit()
        rows[t] = {"beta_MKT_ex": fit.params["MKT_ex"], "beta_HML": fit.params["HML"],
                   "beta_MOM": fit.params["MOM"], "resid_vol": fit.resid.std() * np.sqrt(252)}
    return pd.DataFrame(rows).T[MATCH_VARS]


def nearest(pool_load: pd.DataFrame, basket_load: pd.DataFrame, k: int) -> dict:
    """Mahalanobis distance using the pool's covariance of the matching variables."""
    VI = np.linalg.inv(np.cov(pool_load.values.T))
    out = {}
    for name, v in basket_load.iterrows():
        d = pool_load.values - v.values
        dist = np.sqrt(np.einsum("ij,jk,ik->i", d, VI, d))
        order = np.argsort(dist)[:k]
        out[name] = pd.Series(dist[order], index=pool_load.index[order])
    return out


def count_distinct(cands: dict, stop_at: int | None = None) -> int:
    """Distinct no-repeat baskets the candidate sets allow, counted up to `stop_at`."""
    import itertools
    lists = [list(s.index) for s in cands.values()]
    seen = set()
    for p in itertools.product(*lists):
        if len(set(p)) == len(p):
            seen.add(frozenset(p))
            if stop_at and len(seen) >= stop_at:
                break
    return len(seen)


def choose_candidates(pool_load, basket_load, k_min: int, n_draws: int):
    """Smallest k >= k_min whose candidate sets yield at least n_draws distinct baskets."""
    k = k_min
    while True:
        cands = nearest(pool_load, basket_load, k)
        if count_distinct(cands, stop_at=n_draws) >= n_draws:
            return cands, k
        k += 1
        if k > len(pool_load):
            raise RuntimeError("pool too small for the requested number of draws")


def draw_baskets(cands: dict, n: int, seed: int) -> list[tuple]:
    rng = np.random.default_rng(seed)
    lists = [list(s.index) for s in cands.values()]
    seen, draws, tries = set(), [], 0
    while len(draws) < n:
        tries += 1
        if tries > 100 * n:
            raise RuntimeError("could not find enough distinct draws")
        pick = tuple(l[rng.integers(len(l))] for l in lists)
        key = frozenset(pick)
        if len(key) < len(pick) or key in seen:
            continue
        seen.add(key)
        draws.append(pick)
    return draws


# ---------------------------------------------------------------- per-draw pipeline
def remove_names(series_ret, series_cap, r_names, c_names):
    """Cap-weighted return after removing names: (W r - sum w_i r_i) / (W - sum w_i)."""
    num = series_ret * series_cap - (r_names * c_names).sum(axis=1)
    den = series_cap - c_names.sum(axis=1)
    return num / den


def placebo_weights(pick, weighting: str, pre_returns: pd.DataFrame) -> np.ndarray:
    """Weights for a placebo basket, mirroring the real basket's rule: equal, or inverse
    volatility estimated on the pre-period (as for the real basket)."""
    if weighting == "eq":
        return np.full(len(pick), 1 / len(pick))
    w = 1 / pre_returns[list(pick)].std().values
    return w / w.sum()


def placebo_betas(data, spec, k, days, draws, membership, returns, caps, weighting="eq"):
    pre = data.factors.index[:-spec["data"]["analysis_days"]]
    pre_r = returns.loc[pre]
    f = data.factors.loc[days]
    rf = f["RF"].values
    X0 = controls(f, k, spec)
    groups = data.groups[k].loc[days]
    gcaps = data.group_caps[k].loc[days]
    mkt_cap = gcaps[[c for c in gcaps.columns if c.startswith("IG:")]].sum(axis=1)
    mkt_ret = f[f"MKT_ex_{k}"]
    Y0 = groups.sub(f["RF"], axis=0)
    r_d, c_d = returns.loc[days], caps.loc[days]

    out = np.empty((len(draws), groups.shape[1]))
    for i, pick in enumerate(draws):
        pick = list(pick)
        X = X0.copy()
        X["MKT_ex"] = remove_names(mkt_ret, mkt_cap, r_d[pick], c_d[pick]) - f["RF"]
        Xc = np.column_stack([np.ones(len(X)), X.values])
        b = r_d[pick].values @ placebo_weights(pick, weighting, pre_r) - rf
        ai = b - Xc @ np.linalg.lstsq(Xc, b, rcond=None)[0]
        Y = Y0.copy()
        for g in groups.columns:
            inside = [t for t in pick if t in membership[g]]
            if inside:
                Y[g] = remove_names(groups[g], gcaps[g], r_d[inside], c_d[inside]) - f["RF"]
        out[i] = ai @ Y.values / (ai @ ai)
    return pd.DataFrame(out, columns=groups.columns)


def clean_mask(draws, membership, groups) -> pd.DataFrame:
    """True where a draw has no names inside the group. A placebo basket co-moves with its
    own industry peers, just as the real basket does with the flagged groups, so each
    group's placebo distribution uses only draws from outside it."""
    return pd.DataFrame({g: [not (set(d) & membership[g]) for d in draws] for g in groups})


MIN_CLEAN_DRAWS = 100   # below this a group's placebo decision is reported as insufficient


def summarize(actual: pd.DataFrame, betas: pd.DataFrame, band, clean: pd.DataFrame) -> pd.DataFrame:
    a = actual.set_index("group")
    rows = []
    for g in a.index:
        dist_all = betas[g].values
        dist = dist_all[clean[g].values]
        beta = a.loc[g, "beta_AI"]
        enough = len(dist) >= MIN_CLEAN_DRAWS
        pct = 100 * (dist < beta).mean() if len(dist) else np.nan
        q = (lambda p: np.percentile(dist, p)) if len(dist) else (lambda p: np.nan)
        rows.append({"group": g, "beta_AI": beta, "placebo_pct": pct,
                     "placebo_p05": q(5), "placebo_p50": q(50), "placebo_p95": q(95), "n_clean_draws": int(len(dist)),
                     "placebo_pct_all_draws": 100 * (dist_all < beta).mean(),
                     "sufficient_draws": bool(enough),
                     "outside_band": bool(enough and (pct < band[0] or pct > band[1]))})
    return pd.DataFrame(rows)


def run_placebo(spec, data, k, label="", add_back=()):
    members = pd.read_parquet(PROCESSED / "members.parquet")
    returns = pd.read_parquet(PROCESSED / "returns.parquet")
    caps = pd.read_parquet(PROCESSED / "caps.parquet")
    n_an = spec["data"]["analysis_days"]
    days, pre = data.factors.index[-n_an:], data.factors.index[:-n_an]
    real_excl = basket_exclusions(spec, k)
    P = spec["placebo"]

    pool = build_pool(spec, members, returns, caps, days[0], real_excl, add_back)
    X_pre = controls(data.factors.loc[pre], k, spec)
    rf_pre = data.factors.loc[pre, "RF"]
    basket = spec["factors"][k]["tickers"]
    pool_load = style_loadings(returns, X_pre, rf_pre, pool)
    basket_load = style_loadings(returns, X_pre, rf_pre, basket)
    cands, k_used = choose_candidates(pool_load, basket_load,
                                      P["matching"]["neighbors_per_name"], P["draws"])
    draws = draw_baskets(cands, P["draws"], P["seed"])

    from aibarra.portfolios import group_definitions
    membership = {g: set(t) for g, t in group_definitions(members, spec).items()}
    from aibarra.model import basket_weighting
    weighting = basket_weighting(spec, k)
    betas = placebo_betas(data, spec, k, days, draws, membership, returns, caps, weighting)

    actual = run(data, spec, k, days)
    clean = clean_mask(draws, membership, betas.columns)
    summary = summarize(actual, betas, spec["significance"]["placebo_band"], clean)

    placebo_load = pd.DataFrame([pool_load.loc[list(d)].mean() for d in draws])
    quality = {
        "factor": k, "pool": label or "headline", "pool_size": len(pool), "draws": len(draws),
        "neighbors_per_name": k_used, "basket_weighting": weighting,
        "distinct_baskets_available_capped_100k": count_distinct(cands, stop_at=100_000),
        "unique_stocks_in_draws": len({t for d in draws for t in d}),
        "candidates": {n: {t: round(float(d), 3) for t, d in s.items()} for n, s in cands.items()},
        "real_basket_loadings": basket_load.mean().round(3).to_dict(),
        "placebo_basket_loadings_mean": placebo_load.mean().round(3).to_dict(),
        "mean_distance_per_name": {n: round(float(s.mean()), 3) for n, s in cands.items()},
        "mean_distance": round(float(np.mean([s.mean() for s in cands.values()])), 3),
        "name_loadings": basket_load.round(3).to_dict(orient="index"),
    }
    return summary, betas, draws, quality


def growth_matched_spec(spec: dict) -> dict:
    """Spec copy for the growth-matched robustness placebo (config `placebo.growth_matched`):
    re-admit the tech groups to the pool, minus AI data-center buildout names."""
    import copy
    s = copy.deepcopy(spec)
    g = spec["placebo"]["growth_matched"]
    pool = s["placebo"]["pool"]
    pool["exclude_industry_groups"] = [x for x in pool["exclude_industry_groups"] if x not in g["readmit_industry_groups"]]
    pool["exclude_tickers"] = sorted(set(pool["exclude_tickers"]) | set(g["still_exclude_tickers"]))
    return s


def run_growth_matched():
    spec = load_spec()
    data = Data.load()
    gspec = growth_matched_spec(spec)
    for k in spec["reported_factors"]:
        summary, betas, draws, quality = run_placebo(gspec, data, k, "growth_matched")
        sfx = f"{k}_growth_matched"
        summary.to_csv(RESULTS / f"day13_placebo_{sfx}.csv", index=False)
        pd.DataFrame(draws, columns=spec["factors"][k]["tickers"]).to_csv(RESULTS / f"placebo_draws_{sfx}.csv", index_label="draw")
        betas.to_parquet(PROCESSED / f"placebo_betas_{sfx}.parquet")
        (RESULTS / f"day13_placebo_quality_{sfx}.json").write_text(json.dumps(quality, indent=2))
        print(f"{k}: k={quality['neighbors_per_name']}, {quality['unique_stocks_in_draws']} unique stocks, "
              f"mean distance {quality['mean_distance']}")
        print("   real basket   ", quality["real_basket_loadings"])
        print("   placebo mean  ", quality["placebo_basket_loadings_mean"])
        print("   candidates    ", sorted({t for c in quality["candidates"].values() for t in c}))


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "growth":
        return run_growth_matched()
    spec = load_spec()
    data = Data.load()
    for k in spec["reported_factors"]:
        for label, add_back in [("", ()), ("with_aapl_tsla", tuple(spec["placebo"]["robustness_pool_add_back"]))]:
            summary, betas, draws, quality = run_placebo(spec, data, k, label, add_back)
            sfx = f"{k}" + (f"_{label}" if label else "")
            summary.to_csv(RESULTS / f"day6_placebo_{sfx}.csv", index=False)
            pd.DataFrame(draws, columns=spec["factors"][k]["tickers"]).to_csv(
                RESULTS / f"placebo_draws_{sfx}.csv", index_label="draw")
            betas.to_parquet(PROCESSED / f"placebo_betas_{sfx}.parquet")
            (RESULTS / f"day6_placebo_quality_{sfx}.json").write_text(json.dumps(quality, indent=2))
            ig = summary[summary["group"].str.startswith("IG:")].sort_values("beta_AI", ascending=False)
            print(f"\n=== {sfx}: pool {quality['pool_size']}, k={quality['neighbors_per_name']}, "
                  f"{quality['unique_stocks_in_draws']} unique stocks, mean match distance {quality['mean_distance']} ===")
            print("real basket loadings:   ", quality["real_basket_loadings"])
            print("placebo basket loadings:", quality["placebo_basket_loadings_mean"])
            show = ig.assign(group=ig["group"].str[3:])
            print(show.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
