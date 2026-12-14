/* "What it shows" notes under each chart, per AI basket. Numbers are from the frozen
   results (results/site_data.json, results/decoupling.json) at the industry-group level
   unless a note says sector. */
"use strict";

const NOTES = {
  ranked: {
    H: "Two groups pass both tests: Autos (+0.47, 92% Tesla) and Tech Hardware (+0.13, 65% Apple). Most other positive loadings, in consumer and financial groups, sit inside the gray placebo range, so random non-AI baskets produce them too.",
    S: "Four groups pass. Tech Hardware moves with the chip makers (+0.11); Insurance (−0.15), Banks (−0.12) and Commercial & Professional Services (−0.07) move against them. Semiconductors itself is flagged: its loading is partly shared industry movement.",
    C: "Five groups pass, and all five also pass the stricter Benjamini-Yekutieli correction: Tech Hardware (+0.20), and four groups moving against the factor: defensive Staples Retail (−0.33) and Pharma & Biotech (−0.32), financial Insurance (−0.30), and business-services Commercial & Professional Services (−0.16).",
  },
  robust: {
    H: "Without the five biggest AI-factor days, Autos falls from +0.47 to +0.24 and Tech Hardware from +0.13 to +0.08, and neither still passes. Without earnings days both still pass. So these links show up mainly on a handful of large AI days, not on ordinary days.",
    S: "All four links also hold on ordinary days: they still pass with either set of days removed. Insurance barely moves (−0.15, −0.15, −0.14); Banks weakens the most without the biggest days (−0.12 to −0.08).",
    C: "Four of five links also hold on ordinary days. Commercial & Professional Services misses narrowly without earnings days (q 0.102, just above the 0.10 cutoff). The other four stay within 0.07 of their all-days betas.",
  },
  scenario: {
    H: "On the hyperscalers' 10 biggest down days, Consumer Discretionary fell 1.4% on average while Information Technology rose 1.0%, consistent with investors rotating from the spenders into the rest of tech. Four of the 20 days were hyperscaler earnings reactions.",
    S: "On the chip makers' 10 biggest down days, Communication Services rose 1.5% and Health Care 0.6% on average, consistent with a rotation out of semis. On their biggest up days, Financials fell 0.5%.",
    C: "On the combined basket's 10 biggest down days, Health Care rose 1.0% on average, and still 1.0% after removing factor effects. On its biggest up days, Information Technology rose 1.2%. Eight of the 20 days were earnings reactions for a basket company.",
  },
  decoupling: {
    any: "The two baskets moved almost in lockstep in spring 2025 (correlation 0.91 at the end of May) but drifted apart through the analysis year, ending near 0.10 in September 2026. Once market, style and rate effects are removed from each, the two AI factors are uncorrelated (−0.03), which is why the hyperscaler and semis results differ so much.",
  },
  hs: {
    any: "Most groups load on neither factor, so they cluster near the center. Tech Hardware is the only group significant against both. Switch to the joint model: Semiconductors' hyperscaler beta moves from −0.27 to +0.08 once both baskets leave the market control.",
  },
  rolling: {
    H: "Autos and Tech Hardware keep a positive loading in 98% and 100% of 126-day windows, but only 43% and 31% of those windows are significant on their own (t above 2), consistent with a full-year result that leans on a handful of large days.",
    S: "Insurance is negative in every 126-day window and Tech Hardware positive in 99%. Banks is less steady, with the same sign in 82% of windows.",
    C: "All five significant groups keep the same sign in every 126-day window.",
  },
};

function noteFor(slot, view) {
  const n = NOTES[slot];
  return n ? n[view] || n.any || "" : "";
}
