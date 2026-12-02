/* "What it shows" notes under each chart, per AI basket. Numbers are from the frozen
   results (results/site_data.json) at the industry-group level unless a note says sector. */
"use strict";

const NOTES = {
  ranked: {
    H: "Two groups pass both tests: Autos (+0.47, 92% Tesla) and Tech Hardware (+0.13, 65% Apple). Most other positive loadings, in consumer and financial groups, sit inside the gray placebo range, so random non-AI baskets produce them too.",
    S: "Four groups pass. Tech Hardware moves with the chip makers (+0.11); Insurance (−0.15), Banks (−0.12) and Commercial & Professional Services (−0.07) move against them. Semiconductors itself is flagged: its loading is partly shared industry movement.",
    C: "Five groups pass, and all five also pass the stricter Benjamini-Yekutieli correction: Tech Hardware (+0.20), and four defensive groups moving against AI, namely Staples Retail (−0.33), Pharma & Biotech (−0.32), Insurance (−0.30) and Commercial & Professional Services (−0.16).",
  },
  placebo: {
    H: "Semiconductors' −0.27 looks striking but sits at the 33rd placebo percentile: semis load negatively on almost any non-semis basket, likely because they are a large part of the market control. Autos and Tech Hardware sit above every placebo basket.",
    S: "Insurance sits below 999 of the 1,000 placebo baskets and Banks below 998. Tech Hardware sits above all of them.",
    C: "Staples Retail, Pharma & Biotech and Insurance sit below every placebo basket. Staples Retail's distribution uses 160 clean draws, fewer than most groups, so its tails are less precise.",
  },
  scenario: {
    H: "At the sector level, on the hyperscalers' 10 biggest down days Consumer Discretionary fell 1.4% on average while Information Technology rose 1.0%: money moved from the spenders to the rest of tech. Four of the 20 days were hyperscaler earnings reactions.",
    S: "At the sector level, on the chip makers' 10 biggest down days Communication Services rose 1.5% and Health Care 0.6% on average, a rotation out of semis. On their biggest up days, Financials fell 0.5%.",
    C: "At the sector level, on the combined basket's 10 biggest down days Health Care rose 1.0% on average, and still 1.0% after removing factor effects. On its biggest up days, Information Technology rose 1.2%. Eight of the 20 days were earnings reactions for a basket company.",
  },
  hs: {
    any: "The two factors are almost uncorrelated this year (−0.03 after controls, versus 0.26 the year before), so groups spread out rather than lining up on a diagonal. Tech Hardware is the only group significant in both. Switch to the joint model: Semiconductors' hyperscaler beta moves from −0.27 to +0.08 once both baskets leave the market control.",
  },
  rolling: {
    H: "Autos and Tech Hardware keep a positive loading in 98% and 100% of 126-day windows, but only 43% and 31% of those windows are significant on their own (t above 2), consistent with a full-year result that leans on a handful of large days.",
    S: "Insurance is negative in every 126-day window and Tech Hardware positive in 99%. Banks is less steady, with the same sign in 82% of windows.",
    C: "All five significant groups keep the same sign in every 126-day window.",
  },
  stability: {
    any: "Bold rows are significant. A row that keeps its color across all four columns has a loading that doesn't depend on the window length; a row that fades toward gray or changes color does.",
  },
  rates: {
    H: "Across industry groups the correlation is −0.07: AI exposure and rate sensitivity are essentially unrelated.",
    S: "Across industry groups the correlation is −0.22: groups more exposed to the chip makers tend to be slightly more hurt by rising yields, but the relationship is weak.",
    C: "Across industry groups the correlation is −0.17: a weak tendency for AI-exposed groups to be more hurt by rising yields.",
  },
};

function noteFor(slot, view) {
  const n = NOTES[slot];
  return n ? n[view] || n.any || "" : "";
}
