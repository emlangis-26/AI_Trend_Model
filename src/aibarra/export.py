"""Step 8: scenario view and the frozen site data export.

Scenario view (chart 3): for each view, rank analysis-period days by the orthogonalized
AI factor (full window); take the 10 largest up and 10 largest down days. For each
group, report the raw return that day and the return net of standard factors:
(r - RF) - sum(control beta x that day's control), with control betas from the full
252-day regression (identical to a controls-only regression, since the AI factor is
orthogonal to the controls).

Export: results/site_data.json holds everything the static site reads. FROZEN.json
records hashes of the frozen outputs.

Run:  python -m aibarra.export
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from aibarra.clean import PROCESSED
from aibarra.model import Data, ai_factor, basket_weighting, controls
from aibarra.portfolios import RESULTS
from aibarra.spec import load_spec

VIEW_NAMES = {"H": "Hyperscalers", "S": "Semis", "C": "Combined AI capex complex"}
R = 4  # decimals kept in the JSON


def rnd(x, r=R):
    if isinstance(x, (float, np.floating)):
        return None if np.isnan(x) else round(float(x), r)
    return x


def level_label(g: str) -> tuple[str, str]:
    lvl, name = g.split(":", 1)
    return {"IG": "industry_group", "SEC": "sector", "SUB": "sub_industry"}[lvl], name


# ---------------------------------------------------------------- scenario view
def scenario(data, spec, k, days, d5_view: pd.DataFrame, n=10) -> dict:
    f = data.factors.loc[days]
    X = controls(f, k, spec)
    ai = ai_factor(data.baskets.loc[days, f"{k}_{basket_weighting(spec, k)}"] - f["RF"], X)
    picks = list(ai.nlargest(n).index) + list(ai.nsmallest(n).index)
    e = pd.read_parquet(PROCESSED / "earnings.parquet")
    e = e[e["ticker"].isin(spec["factors"][k]["tickers"])]
    out_days = [{"date": d.date().isoformat(), "ai_factor": rnd(ai[d]),
                 "direction": "up" if ai[d] > 0 else "down",
                 "basket_earnings": sorted(e.loc[e["reaction_date"] == d, "ticker"].tolist())}
                for d in picks]
    groups = data.groups[k].loc[picks]
    out_groups = {}
    for g in groups.columns:
        b = d5_view.loc[g]
        fitted = sum(b[f"b_{c}"] * X.loc[picks, c] for c in X.columns)
        raw = groups[g]
        net = raw - f.loc[picks, "RF"] - fitted
        out_groups[g] = {"raw": [rnd(v) for v in raw], "net": [rnd(v) for v in net],
                         "avg_up_raw": rnd(raw[:n].mean()), "avg_down_raw": rnd(raw[n:].mean()),
                         "avg_up_net": rnd(net[:n].mean()), "avg_down_net": rnd(net[n:].mean())}
    return {"days": out_days, "groups": out_groups}


# ---------------------------------------------------------------- full-period tables
def full_table(spec, k, d5_view, sig, conc, rob, placebo_q):
    rows = []
    sig = sig.set_index("group")
    c = conc[conc["factor"] == k].set_index("group")
    for g, r in d5_view.iterrows():
        lvl, name = level_label(g)
        row = {"group": g, "level": lvl, "name": name,
               "beta": rnd(r["beta_AI"]), "se": rnd(r["se_AI"]), "t": rnd(r["t_AI"], 3),
               "p": rnd(r["p_AI"], 5), "q_bh": rnd(r["q_bh"], 5), "q_by": rnd(r["q_by"], 5),
               "added_r2": rnd(r["added_r2"], 5), "raw_corr": rnd(r["raw_corr"], 3),
               "rate_beta": rnd(r["b_d10y"]), "flagged": bool(r["flagged"]),
               "in_family": bool(r["in_family"]),
               "top_name": c.loc[g, "top_name"] if g in c.index else None,
               "top_weight": rnd(c.loc[g, "top_weight"], 3) if g in c.index else None,
               "single_stock_dominated": bool(c.loc[g, "single_stock_dominated"]) if g in c.index else None}
        if g in sig.index:
            s = sig.loc[g]
            row.update({"placebo_p05": rnd(s["placebo_p05"]), "placebo_p50": rnd(s["placebo_p50"]),
                        "placebo_p95": rnd(s["placebo_p95"]), "placebo_pct": rnd(s["placebo_pct"], 1),
                        "n_clean_draws": int(s["n_clean_draws"]), "significant": bool(s["significant"]),
                        "significant_by": bool(s["significant_by"]),
                        "robustness": rob["per_group"].get(name)})
        rows.append(row)
    return rows


def robustness_table(k) -> list[dict]:
    t = pd.read_csv(RESULTS / f"day8_robustness_{k}.csv")
    return [{c: (rnd(v) if isinstance(v, (float, np.floating)) else (bool(v) if isinstance(v, (bool, np.bool_)) else v))
             for c, v in row.items()} for row in t.to_dict(orient="records")]


def rolling_block(spec) -> dict:
    roll = pd.read_parquet(RESULTS / "rolling.parquet")
    dates = sorted(roll["end"].unique())
    out = {"dates": [pd.Timestamp(d).date().isoformat() for d in dates], "series": {}}
    for (model, term, w), g in roll.groupby(["model", "term", "window"]):
        key = model if model != "HS" else f"HS_{term}"
        for grp, x in g.groupby("group"):
            x = x.set_index("end").reindex(dates)
            out["series"].setdefault(key, {}).setdefault(str(w), {})[grp] = {
                "beta": [rnd(v) for v in x["beta"]], "se": [rnd(v) for v in x["se"]]}
    return out


def placebo_block(spec, k) -> dict:
    from aibarra.placebo import clean_mask
    from aibarra.portfolios import group_definitions
    betas = pd.read_parquet(PROCESSED / f"placebo_betas_{k}.parquet")
    draws = pd.read_csv(RESULTS / f"placebo_draws_{k}.csv", index_col="draw")
    members = pd.read_parquet(PROCESSED / "members.parquet")
    membership = {g: set(t) for g, t in group_definitions(members, spec).items()}
    clean = clean_mask([tuple(r) for r in draws.values], membership, betas.columns)
    return {g: [rnd(v) for v in betas.loc[clean[g].values, g]] for g in betas.columns if g.startswith("IG:")}


def main():
    spec = load_spec()
    data = Data.load()
    n_an = spec["data"]["analysis_days"]
    days, pre = data.factors.index[-n_an:], data.factors.index[:-n_an]
    d5 = pd.read_csv(RESULTS / "day5_full_period.csv")
    conc = pd.read_csv(RESULTS / "day4_group_concentration.csv")
    rob = json.loads((RESULTS / "day8_summary.json").read_text())
    headline = json.loads((RESULTS / "day8_headline.json").read_text())
    joint = pd.read_csv(RESULTS / "day7_joint_full.csv")

    site = {
        "meta": {
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "spec_version": spec["spec_version"],
            "analysis_period": [days[0].date().isoformat(), days[-1].date().isoformat()],
            "pre_period": [pre[0].date().isoformat(), pre[-1].date().isoformat()],
            "headline_factor": spec["headline"]["factor"],
            "headline_sentence": headline["sentence"],
            "views": {k: {"name": VIEW_NAMES[k], "tickers": spec["factors"][k]["tickers"],
                          "weighting": basket_weighting(spec, k),
                          "family_size": headline[k]["family_size"],
                          "significant": headline[k]["significant"]}
                      for k in spec["reported_factors"]},
            "significance_rule": spec["significance"],
            "survival_rule": spec["robustness"]["survival_rule"],
        },
        "full": {}, "placebo": {}, "scenario": {}, "robustness": {}, "robustness_summary": {},
        "joint_h_s": [], "rolling": rolling_block(spec),
    }
    for k in spec["reported_factors"]:
        d5k = d5[d5["factor"] == k].set_index("group")
        sig = pd.read_csv(RESULTS / f"day7_significance_{k}.csv")
        site["full"][k] = full_table(spec, k, d5k, sig, conc, rob[k], None)
        site["placebo"][k] = placebo_block(spec, k)
        site["scenario"][k] = scenario(data, spec, k, days, d5k)
        site["robustness"][k] = robustness_table(k)
        site["robustness_summary"][k] = {kk: v for kk, v in rob[k].items() if kk != "per_group"}
    for g, x in joint.groupby("group"):
        x = x.set_index("term")
        site["joint_h_s"].append({"group": g, "beta_H": rnd(x.loc["AI_H", "beta"]), "t_H": rnd(x.loc["AI_H", "t"], 3),
                                  "beta_S": rnd(x.loc["AI_S", "beta"]), "t_S": rnd(x.loc["AI_S", "t"], 3)})

    path = RESULTS / "site_data.json"
    path.write_text(json.dumps(site, separators=(",", ":")))
    freeze()
    print(f"site_data.json: {path.stat().st_size / 1e6:.2f} MB")
    print("HEADLINE:", site["meta"]["headline_sentence"])
    for k in spec["reported_factors"]:
        sc = site["scenario"][k]["groups"]
        print(f"\nScenario {k}: sector averages on the 10 largest up / down AI days (raw, net of factors, %)")
        for g in [x for x in sc if x.startswith("SEC:")]:
            v = sc[g]
            print(f"  {g[4:28]:26s} up {v['avg_up_raw']*100:+.2f} / {v['avg_up_net']*100:+.2f}   "
                  f"down {v['avg_down_raw']*100:+.2f} / {v['avg_down_net']*100:+.2f}")


AMENDMENT = None   # set by a post-freeze run: a one-line description of what was added


def freeze():
    """Write the hash manifest. The original freeze time is kept; a post-freeze rerun must
    describe itself in AMENDMENT and is appended to the amendment history."""
    path = RESULTS / "FROZEN.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    files = sorted(p for p in RESULTS.iterdir() if p.suffix in {".json", ".csv", ".parquet"} and p.name != "FROZEN.json")
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    amendments = old.get("amendments", [])
    if old and hashes != old.get("sha256"):
        if not AMENDMENT:
            raise SystemExit("results changed after the freeze: set export.AMENDMENT to describe the change")
        changed = sorted(n for n in hashes if hashes[n] != old["sha256"].get(n))
        amendments.append({"utc": now, "description": AMENDMENT, "files_changed_or_added": changed})
    manifest = {"frozen_utc": old.get("frozen_utc", now),
                "note": "Analysis frozen at end of Step 8. The site is built only from site_data.json.",
                "amendments": amendments, "sha256": hashes}
    path.write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
