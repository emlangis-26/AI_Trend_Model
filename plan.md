AI_BARRA_Model Plan
Data sources: 
- GIC industry and subindustry gropups/sector definitions
- Stock data for S&P 500 companies 
- BARRA model factors 

Methodology: 
- BARRA model: 
gic industry groups and gic sectors 
defined target set of ai companies 
- correlation on semis, all the way down to retail would be far less 
- at some point there's a cutoff once it is completely insignificant 
- 

- then see impact of including semiconductors into the ai basket
- when i widen the grouping, how does that impact correlation to downstream sectors 
30 day, 60 day, 90 day, 180 days, back tested over certain time periods 
increase basket size, have idfferent correlation charts, different time period ranges
customized over these ranges and how it computes this factor 
BARRA factor model 
how does this stock cross correlate to interetst rate sneistivitries, compared tp S&P 500, etc. 
2nd, 3rd order of impact of AI 
look at last 12 months 

---

# Project Plan (v4): AI Capex Factor Exposure Across Sectors

## 1. Objective
Measure how S&P 500 sectors and industry groups move with an "AI capex complex" factor (hyperscalers and their chip suppliers), net of market, style and rate effects. Test whether the exposure is AI-specific rather than generic mega-cap growth or momentum beta. Results go on a static HTML site with charts and plain-language notes.

**Headline claim the project is built to test:** "I built an AI factor, showed it isn't just tech/momentum beta (style-matched placebo), and here's which industry groups carry significant exposure after correcting for multiple testing."

**Model type:** time-series factor model with Barra-style touches (GICS groupings, style controls, orthogonalized factor). Not a full cross-sectional Barra model.

### What changed from v3
- **Universe is current S&P 500 members only.** Every company in the baskets, groups, market control and placebo pool is in the S&P 500 today. Point-in-time membership is dropped; survivorship bias is stated as a caveat.
- **Semis basket is S&P 500 only.** TSM and ASML ADRs are removed (not index members); MU is added. TSM ADR caveat removed.
- **Market control is the S&P 500 excluding the basket**, built from our own constituent data, replacing the Fama-French MKT factor. This fixes the accounting identity: group AI betas now net to about zero instead of about minus the basket's market weight.
- **Placebo redesigned.** Matched on prior-year style loadings (market beta, value, momentum, volatility), not market cap. Drawn names are removed from group portfolios and from the market control in every draw.
- **Data window extended to ~26 months** so 252-day rolling windows and the prior-year comparison are fully covered.
- **One significance rule locked:** BH-FDR on Newey-West p-values AND outside the placebo 5th–95th percentile band.
- **Mechanically affected groups treated the same for H and S.**
- **Null-result headline written in advance.**
- **Raw Yahoo price data is not committed to the public repo.**
- **SPY tracking test and identity test added.**
- Benjamini-Yekutieli added as a robustness check; 60-day results labeled descriptive; momentum overlap named in caveats.
- Timeline rebalanced: earnings dates in Step 1, methods notebook started in Step 5.
- Placebo robustness run with Apple and Tesla back in the pool, with match quality reported for both pools.
- Cap-weighted basket uses Alphabet's combined market cap across both share classes.

## 2. Working assumptions (revisit if wrong)
- Audience: quant hiring reviewers. They will read the repo and methods notebook, not just the charts.
- Goal: description, not prediction.
- Data: free sources only (no WRDS or Bloomberg).
- Impact metric: AI beta as headline; HAC t-statistic, added R-squared and placebo percentile as support.
- Site: static HTML, precomputed results in one JSON file, toggles switch between them.

## 3. Data
The sample ends at the last date in the Ken French daily file; no proxy fill for the lag. Pull ~26 months of prices so that, after the lag, there are 252 trading days of warm-up before the 12-month analysis period (needed for 252-day rolling windows and for the prior-year comparison).

| Item | Source | Handling |
|---|---|---|
| Current S&P 500 constituents + GICS sub-industry | Wikipedia S&P 500 list | Current members only; map sub-industry to 25 industry groups (`src/aibarra/gics.py`); snapshot the list with its download date. Step 2: 503 lines, snapshot 2026-12-02 |
| Daily adjusted prices, ~26 months | yfinance | Save raw pulls to local parquet (not committed). A stock enters portfolios on its first day with price data (covers recent IPOs and spin-offs); weights renormalize |
| Market caps for cap weights | yfinance shares outstanding | Weight = prior-day split-adjusted close (not dividend-adjusted) × current listed-class shares, matching S&P's per-line weighting; state the approximation |
| Fama-French daily factors (SMB, HML, RMW, CMA, MOM) + RF | Ken French data library (direct CSV) | Convert percent to decimals; end sample at last published date. FF MKT used only in the units test |
| 10-year Treasury yield (DGS10) | FRED | Forward-fill the level on bond holidays, then take daily change in percentage points |
| Earnings dates + timing (pre/post market) for H names | SEC EDGAR 8-K Item 2.02 filings (acceptance timestamp, converted from UTC to ET) | After-close reports map to the next trading day. Collected Step 1: 36 releases, all after the close |

**Share classes:** Alphabet has two S&P 500 lines (GOOGL, GOOG). GOOGL represents it in the basket; both are excluded from every group, the market control and the placebo pool. In the cap-weighted basket, Alphabet's weight uses the combined market cap of both classes (GOOGL alone would roughly halve it). This rule applies only to basket names: other dual-class members (e.g., Fox, News Corp) stay as separate lines in their groups, where cap weighting already handles them correctly.

**Unit tests**
1. The rebuilt cap-weighted S&P 500 has a full-period FF MKT beta near 1.0 (catches percent/decimal and date-alignment bugs).
2. The rebuilt S&P 500's daily returns correlate above 0.99 with SPY (tests the weighting code).
3. FWL equality (Section 6).
4. Identity check: cap-weighted average of group AI betas is near zero (Section 6).

## 4. AI factors
Hyperscalers (H) is the headline factor; Semis (S) is the comparison and second factor. All names are current S&P 500 members.

| Factor | Names | Role |
|---|---|---|
| H: Hyperscalers | MSFT, GOOGL, META, AMZN | Headline |
| S: Semis | NVDA, AVGO, AMD, MU | Comparison / second factor |
| C: Combined AI capex complex | All 8 | Third reported view, full pipeline (inverse-volatility weights per the Step 4 rule) |

TSMC and ASML are left out because they are not S&P 500 members. MU is included for its high-bandwidth memory exposure to AI data centers.

**Weighting**
- Default: equal-weight. Cap-weight shown as a comparison (Alphabet at combined GOOGL + GOOG market cap).
- On Step 4, compute each name's share of basket variance. If one name or one group (semis inside C) exceeds ~70%, switch that basket to inverse-volatility weights and say so.

**H vs S separation**
- Run H alone, S alone, then H + S jointly.
- Report the H–S residual correlation and VIFs. If the correlation exceeds ~0.7, the joint model can't separate them and is not reported (Step 4: −0.03, so it is reported).
- H, S and C are all reported side by side; the headline sentence uses H.

**Known issues**
- Each factor's basket names (all share classes) are excluded from that factor's group portfolios and market control. Groups are built separately for H, S and C, so they add up exactly to that factor's MKT_ex (clarified Step 4; e.g., NVDA stays in the semis group under H).
- The factor is framed as the "AI capex complex" (spenders + suppliers), not "AI model companies".

## 5. Groupings
- 11 GICS sectors and 25 GICS industry groups, cap-weighted, current S&P 500 members only, excluding the tested factor's basket names (built per factor).
- Groups where one name is over 50% of cap are labeled "single-stock dominated" on the site (results/day4_group_concentration.csv). Under H: Autos (Tesla 92%), Real Estate Mgmt & Dev (CBRE 78%), Household & Personal Products (P&G 65%), Tech Hardware (Apple 65%), Consumer Staples Retail (Walmart 58%).
- Sub-industry drill-down: utilities (independent power producers vs regulated), data-center REITs, software, IT services, semis equipment. *Computed but left off the site (2026-12-13): untested, several slices hold only two companies, and they overlap the industry groups.*
- Note on the site that exclusions change what some groups mean: Communication Services without Alphabet and Meta is mostly Netflix, Disney and telecom.

**Mechanically affected groups.** A group that holds the basket names' industry peers shares industry co-movement that the controls don't remove. Treated the same way for every factor:

| Factor | Flagged groups |
|---|---|
| H | Software & Services (MSFT), Media & Entertainment (GOOGL, META), Consumer Discretionary Distribution & Retail (AMZN) |
| S | Semiconductors & Semiconductor Equipment |
| C | Union of both |

Flagged groups are shown on every chart with a marker but left out of that factor's FDR family. The H headline family is therefore 22 groups; S is 24.

## 6. Methodology
**Locked headline specification (Step 1):** factor H, equal-weight, full 252-day window, 22 unflagged industry groups, market control = S&P 500 ex-basket, Newey-West standard errors. Everything else is labeled robustness or exploratory.

**Locked significance rule (Step 1):** a group is "significant" only if both hold:
1. It survives BH-FDR at q = 0.10 on two-sided Newey-West p-values within its family.
2. Its AI beta is outside the 5th–95th percentile band of its placebo distribution.

**Steps**
1. **Returns:** daily excess returns (minus RF) for baskets, groups and the market control, in decimals.
2. **Market control:** MKT_ex = cap-weighted excess return of current S&P 500 members excluding the basket (and both Alphabet share classes). Rebuilt for each factor (ex-H, ex-S, ex-C) and for each placebo draw.
3. **Orthogonalize the factor inside every window:**
   `r_basket = a + b · [MKT_ex, SMB, HML, RMW, CMA, MOM, Δ10y] + ε  →  AI = ε`
4. **Group regressions (same window):**
   `r_group = a + b · [controls] + β_AI · AI + e`
5. **FWL check:** by Frisch-Waugh-Lovell, β_AI, its t-stat and added R-squared are identical to using the raw basket return with the same controls. Orthogonalization is kept for a clean factor series (scenario view, plots) and interpretable control betas. A unit test asserts the equality.
6. **Standard errors:** Newey-West (HAC), lag 5 for daily data.
7. **Windows:** full 12-month period (headline) + rolling 60 / 126 / 252 days. No 30-day window. 60-day results are labeled descriptive: 9 parameters on 60 observations makes HAC errors unreliable.
8. **Outputs per group × window × factor:** AI beta, HAC t-stat, added R-squared, placebo percentile, raw correlation with basket, flag status.
9. **Two-sided ranking:** positive AI co-movement and negative AI co-movement, with the locked significance rule applied.

**Accounting identity behind negative betas.** The market control is the cap-weighted sum of the groups, and it has an AI loading of zero by construction. So the cap-weighted average of group AI betas is approximately zero (exact if weights were constant; approximate because weights move daily). Some groups must load negatively when others load positively. Negative betas therefore mean "moves against AI relative to the rest of the market," not "hurt by AI." Unit test 4 checks the average is near zero.

## 7. Placebo test
The placebo is what tests "isn't just tech/momentum beta"; orthogonalization alone does not.

**Pool.** The 150 largest current S&P 500 members by market cap, excluding:
- Basket names and both Alphabet share classes.
- Semiconductors & Semiconductor Equipment, Software & Services, and Technology Hardware & Equipment industry groups (this removes Apple).
- Tesla (AI and robotics narrative exposure).
- Data-center REITs, independent power producers, and electrical equipment names with data-center exposure.

**Apple and Tesla: headline vs robustness.** The headline placebo excludes them, because their AI narratives would make some placebo baskets partly AI baskets and understate AI-specificity. But they are among the closest style matches to the hyperscalers, and dropping them can make the placebo easier to beat. So a robustness run puts both back in the pool (the rest of the tech hardware group stays excluded). Report match quality for both versions; a group that is significant under both is robust to this choice.

**Matching on style, not size.** No non-AI company is as large as the hyperscalers, and large non-AI companies are mostly not growth or momentum stocks. Matching on prior-year style loadings tests the actual claim.
1. Using the 252 days before the analysis window, estimate each stock's loadings on MKT_ex, HML and MOM, plus its residual volatility.
2. For each basket name, find its 8 nearest pool stocks by Mahalanobis distance on those four numbers.
3. Each draw picks one stock from each basket name's candidate set (8⁴ = 4,096 possible baskets for H or S). Draw 1,000 distinct baskets.
4. Report how close the match is: average loadings and average Mahalanobis distance of the placebo baskets vs the real basket, for both the headline pool and the pool with Apple and Tesla.

**Running each draw.**
1. Remove the drawn names from their groups and rebuild MKT_ex without them. Group returns adjust with weight arithmetic: `(W_g · r_g − Σ w_i · r_i) / (W_g − Σ w_i)` over drawn names in that group.
2. Run the identical pipeline: orthogonalize, regress every group, same window and controls.
3. Report each group's AI beta as a percentile within its placebo distribution.

**Reading it:** a group at the 99th percentile for H but the 60th for style-matched placebos has an AI-specific loading. High in both means generic growth or momentum beta.

**Step 6 implementation notes:** CEG, VST and PWR added to the pool exclusions (missed by the sub-industry rule). Neighbors per name start at 8 and rise until 1,000 distinct baskets exist (H needed 11: the hyperscalers share nearest neighbors, so H draws use only 14 distinct stocks). Each group's placebo distribution uses only draws with no names in that group (added after the first run; see README change log).

**Limitations to state:** S placebos match style, not industry, since nearly all large semis are AI-exposed. Placebos don't match the baskets' growth tilt (H: HML −0.69 vs −0.08 for placebos), because almost every strongly growth-tilted large cap is AI-related; "not just growth beta" rests mainly on orthogonalization to HML. Draws share names, so they aren't independent; percentiles are descriptive of the matched-basket distribution.

**Implementation:** precompute stock returns, weights and controls once per window; vectorize the group adjustments; solve with `np.linalg.lstsq` on stacked draws. Fix the random seed and save the draws.

## 8. Robustness checks
The headline result is reported as "X of 22 groups significant; Y survive each check."

| Check | What it tests | Priority |
|---|---|---|
| Placebo percentile | AI-specific vs generic growth/momentum beta | Core (part of headline rule) |
| Placebo pool with Apple and Tesla included | Sensitivity to the pool exclusion rule (closer style matches) | Core |
| Drop the 5 largest \|AI factor\| days | Result isn't driven by a few days | Core |
| Exclude each view's own basket earnings days (H, S, or all eight for C) | Result isn't driven by earnings reactions | Core |
| H vs S vs H + S | Capex spenders vs hardware suppliers | Core |
| Cap-weight vs equal-weight basket | Weighting choice | Core |
| Benjamini-Yekutieli instead of BH | Correlated two-sided tests | Core |
| FF MKT instead of MKT_ex | Sensitivity to the market-control choice | Core |
| Prior-year comparison | Regime change | Core |
| Raw correlation vs AI beta sign | Sign flips caused by controls | Core |
| Lagged factor (1–5 days) | Delayed effects; exploratory, no FDR claim | Buffer step |
| Up vs down AI-factor days | Asymmetry; small samples, descriptive | Buffer step |

**FDR families:** BH-FDR applies within each pre-declared family (one factor × one window × unflagged groups). Rolling-window estimates overlap and are shown descriptively, not tested.

**FDR in plain words (for the site).** With 22 tests at p < 0.05, one or two groups would look significant by chance. Benjamini-Hochberg sorts the p-values and requires the k-th smallest to beat (k / 22) × 0.10, so at most about 10% of reported findings are expected to be false. Code: `statsmodels.stats.multitest.multipletests(pvals, alpha=0.10, method="fdr_bh")`; robustness uses `method="fdr_by"`.

## 9. Website charts
Charts 1–4 carry the headline claim and are built first.

| # | Chart | Shows | Priority |
|---|---|---|---|
| 1 | Ranked two-sided bar of AI beta by industry group | Significant bars marked; placebo 5th–95th band behind each bar; flagged groups marked | Must |
| 2 | Placebo distribution | Histogram of placebo betas for selected groups, actual beta marked | Must |
| 3 | Scenario view: 10 largest up and 10 largest down AI-factor days | Heatmap, 11 sectors × the 20 dates (industry-group toggle); cells = sector return that day, raw and net of standard factors; bottom row = average across the 10 days | Must |
| 4 | H vs S loadings | Scatter, each group's H beta vs S beta | Must |
| 5 | Rolling AI beta | Lines for selected groups, window toggle 60 / 126 / 252 | Should |
| 6 | Industry groups × window heatmap | Stability of loadings across windows | Should |
| 7 | AI beta vs rate sensitivity | Scatter by group | Should |
| 8 | Earnings-day event study | One dot per H earnings event, capex raise vs other; descriptive only (~16 events, clustered) | If time |

**Scenario view method (chart 3).** Rank days by the orthogonalized H factor; take the 10 largest up and 10 largest down days. For each sector, show the raw return and the return net of standard factors: raw minus the sum of (factor beta × that day's factor move), with betas from the full 252-day window rather than the 20 days themselves. The raw value is what readers can check against a price chart; the net value shows what the standard factors don't explain. Mark which of the 20 days are H earnings days.

The prior-year comparison is a column in the robustness table, not a chart.

**Toggles:** factor (H / S / C / H + S) × window (full / 60 / 126 / 252) × grouping (sector / industry group). All precomputed to one JSON file; charts in Plotly or Chart.js. Every regression chart shows confidence intervals, not just point estimates.

## 10. Caveats to state on the site
- Exposures come from return regressions, not fundamentals; correlation is not causation.
- Universe is today's S&P 500 members applied to the whole window: survivorship bias, and current GICS codes applied backwards.
- Basket selection uses hindsight; the semis basket is limited to S&P 500 members (no TSMC or ASML).
- Cap weights use current listed-class shares × prior-day split-adjusted close. Companies whose share count changed a lot in the window are mis-weighted before the change (e.g., Waters before its 2026 merger share issuance).
- Survivorship: the rebuilt S&P 500 from today's members beat SPY by about 3 points over the 504-day sample.
- Sample ends at the last published Fama-French date.
- Negative betas are partly an accounting identity (Section 6), so they are labeled "negative AI co-movement," not "disrupted."
- Flagged groups share industry co-movement with basket names and are outside the FDR families.
- Some groups are effectively one stock (e.g., Autos is 92% Tesla); their loadings mostly reflect that company.
- Placebos are matched on style loadings, not size or industry.
- AI betas are conservative: variation shared with standard factors is credited to them. In particular, the Fama-French momentum factor holds many basket names, so orthogonalizing against it removes some real AI signal.
- Rolling estimates overlap and are not independent; 60-day estimates are descriptive.

## 11. Timeline (14 steps)
Analysis freezes at the end of Step 8; the site is built only from the frozen JSON. The methods notebook is written from Step 5 onward, a section per day.

| Step | Work | Checkpoint |
|---|---|---|
| 1 | Lock baskets, groupings, flags, headline spec, significance rule, FDR families and both headline sentences; set up repo; collect H earnings dates from IR | Spec written in README |
| 2 | Pull constituents snapshot, ~26 months of prices, shares, Fama-French, FRED | Raw data saved to local parquet |
| 3 | Clean data (gaps, ticker changes, share classes, units, Δ10y holidays); build excess returns, rebuilt S&P 500 and MKT_ex | Unit tests 1–2 pass |
| 4 | Build group portfolios and H / S / C baskets; variance-contribution check; H–S correlation and VIFs | Weighting decided |
| 5 | Full-period orthogonalization, group regressions with HAC SEs; FWL and identity tests; start methods notebook | First ranked results; unit tests 3–4 pass |
| 6 | Placebo: pool, style matching, per-draw exclusion, 1,000 draws for H (then S) | Placebo percentiles |
| 7 | BH-FDR + headline significance rule; rolling 60 / 126 / 252 windows for all factor × grouping combinations | Headline result + full results set |
| 8 | Core robustness checks, scenario-view days, prior-year comparison; export JSON | **Analysis frozen** |
| 9 | Site skeleton, layout, toggles wired to JSON | Page loads data |
| 10 | Charts 1–4 | Headline charts working |
| 11 | Charts 5–7 | All core charts working |
| 12 | Chart notes, key findings, final headline sentence | Draft text done |
| 13 | Finish methods notebook, caveats section, polish | **Site complete** |
| 14 | Buffer: lagged-factor and up/down checks, chart 8 if time, publish on GitHub Pages | Final |

**If behind:** cut chart 8, then the buffer-step checks, then chart 7. Never cut the placebo; it carries the headline claim.

## 12. Deliverables and stretch goals
**Deliverables**
- Public GitHub repo: pipeline code, data-pull script, unit tests (units, SPY tracking, FWL equality, identity), fixed random seed, saved placebo draws. Commits Fama-French and FRED data and derived results; does not commit raw Yahoo price data (redistribution terms). The pull script recreates it.
- Methods notebook: spec, placebo design, FDR families, significance rule, results tables.
- Historical scenario view: what each of the 11 GICS sectors did on the 10 largest up and 10 largest down AI-factor days (chart 3), with a short note on the pattern.
- Static site on GitHub Pages with one of the two pre-written headline sentences:
  - **If results:** "Against a style-matched placebo, X of 22 industry groups show AI loadings that survive FDR correction; Y hold when dropping the largest AI days and earnings days."
  - **If null:** "No industry group's AI loading stands out from style-matched placebo baskets after FDR correction: over this period, co-movement with the AI capex complex is explained by market, style and rate exposure."

**Stretch goals (only if ahead)**
- Price-based style exposures (beta, momentum, volatility, liquidity, size) and a daily cross-sectional regression, a first step toward true Barra.
- Text-based AI exposure from AI mentions in earnings calls, compared against return-based loadings.
