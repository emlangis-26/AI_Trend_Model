# AI Capex Factor Exposure Across S&P 500 Industry Groups

Which parts of the S&P 500 move with the AI capex complex (hyperscalers and their chip suppliers) once market, style and interest-rate effects are removed? And is that exposure AI-specific, or just generic mega-cap growth and momentum beta?

This project builds an orthogonalized AI factor, tests each GICS industry group's loading against a style-matched placebo, and corrects for multiple testing. Results are published as a static site.

**Site:** https://emlangis-26.github.io/AI_Trend_Model/ · **Methods notebook:** [notebooks/methods.ipynb](notebooks/methods.ipynb)

**Model type:** a time-series factor model with Barra-style touches (GICS groupings, style controls, orthogonalized factor). It is not a full cross-sectional Barra model.

## Locked specification

Locked on 2026-12-02, before any returns data was pulled. The machine-readable version is [config/spec.yaml](config/spec.yaml); the pipeline reads it and [tests/test_spec.py](tests/test_spec.py) checks it is internally consistent. Any later change is recorded in the change log below.

### Factors
| Factor | Names | Role |
|---|---|---|
| H: Hyperscalers | MSFT, GOOGL, META, AMZN | Headline |
| S: Semis | NVDA, AVGO, AMD, MU | Comparison / second factor |
| C: Combined AI capex complex | All 8 | Third reported view |

H, S and C are reported side by side, each through the full pipeline (placebo, FDR, rolling windows, robustness); the headline sentence uses H. All names are current S&P 500 members. Baskets are equal-weighted by default; cap-weighted is a robustness check, using Alphabet's combined market cap across both share classes. Both Alphabet lines (GOOGL, GOOG) are excluded from every group, the market control and the placebo pool.

### Headline specification
| Choice | Locked value |
|---|---|
| Factor | H, equal-weighted |
| Window | Full analysis period: last 252 trading days ending at the last published Fama-French date |
| Grouping | 22 GICS industry groups (25 minus 3 flagged for H) |
| Market control | Cap-weighted S&P 500 excess return excluding the basket |
| Other controls | Fama-French SMB, HML, RMW, CMA, MOM; daily change in the 10-year Treasury yield |
| Factor construction | Basket excess return orthogonalized to all controls, within each window |
| Standard errors | Newey-West, 5 lags |

### Significance rule
A group counts as significant only if **both** hold:
1. It survives Benjamini-Hochberg FDR at q = 0.10 on two-sided Newey-West p-values, within its family.
2. Its AI beta falls outside the 5th–95th percentile band of its style-matched placebo distribution.

### FDR families
One family = one factor × one window × that factor's unflagged industry groups. Flagged groups share industry co-movement with basket names; they appear on every chart with a marker but are outside the family.

| Factor | Flagged groups | Family size |
|---|---|---|
| H | Software & Services; Media & Entertainment; Consumer Discretionary Distribution & Retail | 22 |
| S | Semiconductors & Semiconductor Equipment | 24 |
| C | Union of the above | 21 |

C uses inverse-volatility weights (Step 4 rule: semis carry 73% of its equal-weight variance); its placebo baskets are weighted the same way.

Rolling-window estimates overlap and are shown descriptively, not tested. 60-day results are descriptive only.

### Placebo
1,000 baskets drawn from the 150 largest non-AI current members, matched on prior-year loadings on the market, value and momentum plus residual volatility (8 nearest neighbors per basket name, Mahalanobis distance). Drawn names are removed from their groups and from the market control in every draw. Seed: 20261202. A robustness run adds Apple and Tesla back into the pool.

### Headline sentences (written before results)
- **If results:** "Against a style-matched placebo, X of 22 industry groups show AI loadings that survive FDR correction; Y hold when dropping the largest AI days and earnings days."
- **If null:** "No industry group's AI loading stands out from style-matched placebo baskets after FDR correction: over this period, co-movement with the AI capex complex is explained by market, style and rate exposure."

Full plan, robustness checks and timeline: [plan.md](plan.md).

## Setup
```bash
conda create -n ai-barra python=3.11 -y
conda activate ai-barra
pip install -r requirements-lock.txt     # exact versions; requirements.txt has ranges
pytest
```

### Preview the site
```bash
python -m aibarra.site_build            # copies the frozen results/site_data.json into site/data (refuses if it changed)
python -m http.server 8000 -d site      # then open http://localhost:8000
```
The page state lives in the URL, e.g. `#view=S&grouping=sector&window=60`.

### Publishing
`.github/workflows/pages.yml` deploys the `site/` folder to GitHub Pages on every push to `main` that touches it. One-time setup: make the repository public (free accounts serve Pages only from public repos), then in Settings > Pages set **Source** to **GitHub Actions**.

## Data policy
| Data | Source | In repo? |
|---|---|---|
| Earnings release dates and timing (H names) | SEC EDGAR 8-K Item 2.02 filings | Yes: [data/reference/earnings_dates.csv](data/reference/earnings_dates.csv) |
| Fama-French daily factors | Ken French data library | Yes (data/external) |
| 10-year Treasury yield | FRED | Yes (data/external) |
| S&P 500 constituents + GICS | Wikipedia S&P 500 list | Yes, dated snapshot (data/reference) |
| Daily prices, shares outstanding | Yahoo Finance via yfinance | **No.** Yahoo's terms restrict redistribution; the pull script recreates it locally in data/raw |

## Repository layout
```
config/spec.yaml        locked specification
src/aibarra/            pipeline package
tests/                  unit tests
data/reference/         small hand-checked reference files (committed)
data/external/          Fama-French, FRED (committed)
data/raw/               Yahoo pulls (git-ignored)
data/processed/         intermediate tables (git-ignored)
results/                exported results JSON for the site
notebooks/              methods notebook
site/                   static website
```

## Change log
| Date | Change |
|---|---|
| 2026-12-02 | Spec v4 locked. Earnings dates collected from EDGAR for 2024-09 to 2026-11 (36 releases, all after the close). |
| 2026-12-02 | Step 2 data pulled. Last Fama-French date is 2026-09-30, which fixes the windows below. Industry groups derived from sub-industries in `src/aibarra/gics.py` (Wikipedia lists sector and sub-industry only). |
| 2026-12-02 | Step 3 cleaning. Cap weights use the split-adjusted close (not dividend-adjusted) × Yahoo's listed-class shares, matching S&P's per-line weighting. Unit tests 1–2 pass: rebuilt S&P 500 market beta 0.992, correlation with SPY 0.996. |
| 2026-12-02 | Step 4. Clarified: groups exclude only the tested factor's basket (built per factor), so they sum exactly to that factor's market control. Weighting decided: H and S equal-weight; C inverse-volatility (semis 73% of its variance). H and S separate (residual correlation −0.03); no fallback to C. |
| 2026-12-02 | Step 5. Full-period regressions with Newey-West errors (`src/aibarra/model.py`, results/day5_full_period.csv). Unit tests 3 (FWL equality) and 4 (identity: cap-weighted average group beta +0.009 for H, −0.002 for S) pass. Methods notebook started (notebooks/methods.ipynb). Preliminary, before placebo: 8 of 22 H groups pass BH-FDR. |
| 2026-12-02 | Step 6 placebo (`src/aibarra/placebo.py`). Changes **before** any placebo result: added CEG, VST, PWR to pool exclusions (AI power-demand names classified as Electric Utilities / Construction & Engineering, missed by the sub-industry rule); neighbors per name raised from 8 until 1,000 distinct baskets exist (H: 11, S: 8), because the hyperscalers share nearest neighbors. Change **after** the first placebo run: each group's placebo distribution uses only draws with no names in that group (a placebo basket co-moves with its own industry peers, mirroring the flag rule). This changed one decision (S: Consumer Staples Retail no longer passes); all-draw percentiles are kept in the output. Known limitation: placebos do not match the baskets' growth tilt (HML −0.69 vs −0.08 for H). |
| 2026-12-02 | Step 7. Locked rule applied (`src/aibarra/significance.py`, results/day7_headline.json). **Headline: 2 of 22 groups for H** (Autos, 92% Tesla; Tech Hardware, 65% Apple); 1 with Benjamini-Yekutieli. S: 4 of 24 (Tech Hardware +; Banks, Insurance, Commercial & Professional Services −). Rolling 60/126/252-day windows for H, S and joint H+S (`src/aibarra/rolling.py`, vectorized Newey-West in `src/aibarra/fast.py`, checked against statsmodels; results/rolling.parquet). Joint model: semis' H beta is +0.08 vs −0.27 alone, consistent with the placebo reading that the negative loading was a market-control effect. |
| 2026-12-02 | Combined basket C reported as a third view alongside H and S, through the full pipeline, per the project's original design (the v2 plan included a combined AI + semis basket). Placebo baskets mirror the real basket's weighting rule (inverse volatility for C). C: 5 of 21 groups significant, all 5 also under Benjamini-Yekutieli. Headline sentence still uses H. |
| 2026-12-02 | Step 8. Survival rule fixed before results (same sign + BH-FDR in family under the altered spec; placebo band held). Earnings exclusion uses each view's own basket; semis earnings dates added from EDGAR (72 releases, all after the close). Results (`src/aibarra/robustness.py`): H 0 of 2 survive dropping the 5 largest AI-factor days (Autos beta 0.47 → 0.24; one of those days is the Alphabet earnings reaction on which Tesla fell 14.5%); S 4 of 4 survive top-day and earnings exclusion; C 4 of 5. Scenario view and site export (`src/aibarra/export.py`, results/site_data.json). **Analysis frozen** (results/FROZEN.json; tests/test_export.py checks hashes). |
| 2026-12-02 | Step 9. Static site skeleton (site/index.html, assets/style.css, assets/app.js): hero with headline and per-view tiles, one control row (AI basket, grouping, rolling window) synced to the URL, seven chart cards plus robustness, method and caveats. Each card renders a data-driven table preview from the frozen data; Steps 10–11 replace them with charts. `python -m aibarra.site_build` copies the data only if it matches the freeze. Headless-Chrome tests load the page for all three views. |
| 2026-12-02 | Step 10. Charts 1–4 in Plotly (site/assets/charts.js): ranked AI beta with 95% intervals over the placebo 5th–95th band (bold + solid = significant, faded = not, hatched = flagged; single-stock groups labeled); placebo histogram with a group picker; scenario heatmap of the 10 largest up and down AI-factor days with raw/net toggle, earnings days marked (E) and average columns; hyperscaler-vs-semis scatter with separate/joint toggle. Each chart keeps its data table under "Show data table". Colors come from the reference palette per theme; chart-local choices are kept in the URL. |
| 2026-12-02 | Step 11. Charts 5–7: rolling AI beta (up to three groups with 95% bands, unified hover, collision-free end labels; defaults to the view's significant groups); window-stability heatmap (median beta across all 60/126/252-day windows next to the full-period beta; hover gives the 10th–90th range and sign agreement); AI beta vs rate sensitivity (% return per 10 bp yield rise, partial; cross-group correlation shown). Scatter labels placed greedily to avoid overlaps; sector and drill-down levels are labeled "not tested" rather than "not significant". Site links now point to the GitHub repo. |
| 2026-12-02 | Step 12. Site text: a one-paragraph short answer, the pre-registered headline (labeled as such), six key findings, and a per-basket "What it shows" note under each chart (site/assets/notes.js), each saying which grouping level its figures come from. Every quoted number was checked against results/site_data.json; tests/test_site.py spot-checks the betas quoted in the text. |
| 2026-12-07 | Step 13. **Post-freeze robustness check: growth-matched placebo** (config `placebo.growth_matched`, `python -m aibarra.placebo growth`). The headline placebo can't match the AI baskets' growth tilt; this variant re-admits non-AI software and hardware stocks (excluding Oracle, Arista, Dell, Super Micro, HPE), with a 100-clean-draw minimum per decision. Design fixed before results. Placebo value loadings move closer (H −0.27 vs real −0.69; C −0.44 vs −1.05). Every significant group with enough draws stays outside the new range (H 2/2, S 4/4, C 4/5; C Tech Hardware has too few draws). Headline unchanged; recorded as an amendment in results/FROZEN.json, which keeps the original Step 8 freeze time. Also: methods notebook completed (results at a glance, growth-matched placebo, limitations, decision log, reproduction steps); site caveats rewritten by data/method/interpretation, glossary added, screen-reader labels on charts, no-JavaScript message, link-preview tags and favicon. |
| 2026-12-07 | Step 14. Exploratory buffer-step checks, listed in the spec before results and run after the freeze (`python -m aibarra.exploratory`; results/day14_lagged.csv, results/day14_updown.csv; descriptive only): significant links are same-day; semis moves show small, mixed-sign delayed effects in 9 of 25 groups; semis-view Tech Hardware moves with chip makers on down days (+0.24) but not up days (−0.02). Recorded as a second amendment in results/FROZEN.json. Chart 8 (earnings event study, "if time") not built: it needs each release classified as a capex raise or not, which wasn't collected. GitHub Pages deploy workflow added. |
| 2026-12-13 | Site: added a "How it works" section before the short answer (replacing "Method in brief"), defined the three baskets up front, and tied each short-answer claim to a basket. **Removed the sub-industry drill-downs from the site.** They are not tested for significance, several hold only two companies (e.g. power producers are NRG and AES; Constellation and Vistra are classified as electric utilities), and they overlap the industry groups, so they can't support findings. Their estimates remain in results/site_data.json and the results files; the frozen data is unchanged. |
| 2026-12-13 | Site chart lineup revised after a review of what each chart adds (Step 15). Removed: the placebo histogram (repeated chart 1's placebo band; one worked example moved into "How it works"), the window-length stability heatmap (60/126-day medians correlate 0.95–0.98 with the full-period betas, and its 252-day column mixed in the prior year), and the AI beta vs rate-sensitivity scatter (a null result, kept as Key Finding 6). Added: a before-and-after robustness chart (each significant group's beta on all days, without the five biggest AI-factor days, and without earnings days) and a rolling 63-day hyperscaler–semis basket correlation (`python -m aibarra.decoupling`, results/decoupling.json, recorded as a freeze amendment). The biggest-AI-days heatmap now shows sectors only, with the averages first. Six charts, each tied to a key finding. |
| 2026-12-13 | Key findings rewritten after review: five findings, leading with the robust pattern, each linked to its chart. Corrections: the combined basket correlates about equally with both halves (0.83 semis, 0.79 hyperscalers), not "mostly the chip makers'"; Tech Hardware holds on ordinary days only against semis and combined; Commercial & Professional Services labeled business services, not financial or defensive; the semiconductors result described as likely, not certainly, a market-control effect. The two hyperscaler findings merged. Robustness framed as big days vs ordinary days. |
| 2026-12-13 | Site layout and consistency pass. Key findings moved after the charts (first chart now about 1,200 px down instead of 2,000), with a pointer under the tiles. The pre-registered headline moved into the Robustness section, unchanged, with a sentence relating it to the ordinary-days check; that section now leads with the headline, then the full checks table. Robustness table reads "holds / doesn't hold", with the two ordinary-days rows labeled as such. Chart 3 notes say "consistent with a rotation" rather than asserting money moved. The rolling-window control moved into chart 6, the only chart it affects. The combined basket is called "Combined" everywhere. |
| 2026-12-13 | Second site review. Corrected chart 4's note: the basket correlation swung (0.91 May 2025, about 0.2 at the start of the analysis year, 0.69 at end-2025, about 0.1 from July 2026), rather than drifting steadily apart. Key findings shortened to one sentence each, since the detail is in the chart notes; the Tesla same-day earnings point moved into chart 2's note and the "likely market-control effect" reading into chart 5's. Chart 6's note is now computed for the selected window. "How it works" notes that the prior year is used too. Chart 5 retitled to differ from chart 4. Wide tables show a "scroll sideways" hint on narrow screens. The Robustness explanation names the hyperscaler basket. |
| 2026-12-13 | Third site review. Fixed chart tooltips, which showed raw numbers (e.g. "0.4706", "−0.16999999999999998%") because Plotly ignored the signed number format; every tooltip now uses the page's own formatting, and a new browser test hovers each chart to check. Placebo position in chart 1's tooltip reads "at the 33rd percentile" or "below every placebo basket" instead of "33th pct". Footer now notes all post-freeze additions. Methods notebook decision log gained the Step 15 row. Site loads Plotly's smaller cartesian bundle (about 0.45 MB instead of 1.3 MB transferred). |
| 2026-12-13 | Chart 5 (hyperscaler vs semis loadings) is hidden when Grouping is set to Sectors, since significance is only tested on industry groups. A link to it from the key findings switches the grouping to industry groups first. |

## Frozen result (end of Step 8)
> Against a style-matched placebo, 2 of 22 industry groups show AI loadings that survive FDR correction; 0 hold when dropping the largest AI days and earnings days.

| View | Significant | Survive top-5-day and earnings exclusion |
|---|---|---|
| H hyperscalers | 2 of 22 (Autos, Tech Hardware) | 0 |
| S semis | 4 of 24 (Tech Hardware +; Banks, Insurance, Commercial & Professional Services −) | 4 |
| C combined | 5 of 21 (Tech Hardware +; Staples Retail, Pharma & Biotech, Insurance, Commercial & Professional Services −) | 4 (all but Commercial & Professional Services) |

## Weighting and separation (Step 4)
Source: [results/day4_weighting.json](results/day4_weighting.json).

| Basket | Largest share of variance, analysis period | Weighting |
|---|---|---|
| H | META 30% | Equal (below 70%) |
| S | MU 37% | Equal (below 70%) |
| C | Semis combined 73% | Inverse volatility, weights fixed from the pre-period |

| H vs S | Pre-period | Analysis period |
|---|---|---|
| Raw correlation of excess returns | 0.70 | 0.33 |
| Residual correlation after controls | 0.26 | −0.03 |

VIFs in the joint model are all under 4 (S 3.8, H 2.7). The 63-day rolling correlation fell from 0.90 (mid-2025) to 0.10 (Sept 2026): the spenders and suppliers decoupled over the analysis year. Within H, pairwise correlations are also low (MSFT–GOOGL 0.15).

Group concentration: [results/day4_group_concentration.csv](results/day4_group_concentration.csv). Groups above 50% in one name are labeled single-stock dominated.

## Data quality notes (Step 3)
- 503 stocks; 4 enter mid-sample (spin-offs/listings) and VYLR has no data before the sample ends. No interior price gaps.
- Large moves checked: Moderna +177% on 2026-08-19 is real (volume 27× normal). Adjusted/raw price ratio jumps match special dividends.
- About 35 multi-class companies have Yahoo market caps covering all classes; weights use the listed class only. Waters' share count reflects its 2026 merger issuance, so it is overweighted before the deal.
- The rebuilt S&P 500 beat SPY by about 3 points over the sample (survivorship from using today's members); annualized tracking error 1.5%.
- The hyperscalers are 17.5% of the rebuilt index on the last day (both Alphabet lines included).

## Sample windows (fixed by the last Fama-French date)
| Period | Dates | Trading days |
|---|---|---|
| Analysis period (headline) | 2025-09-30 to 2026-09-30 | 252 |
| Pre-period (placebo matching, prior-year comparison, rolling warm-up) | 2024-09-26 to 2025-09-29 | 252 |

Prices are pulled from 2024-09-03 so the first pre-period return has a prior close.
