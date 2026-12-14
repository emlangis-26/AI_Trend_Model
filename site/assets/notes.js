/* "What it shows" notes under each chart, per AI basket. Numbers are from the frozen
   results (results/site_data.json, results/decoupling.json) at the industry-group level
   unless a note says sector. The rolling-chart note is computed from the data for the
   selected window. */
"use strict";

const NOTES = {
  ranked: {
    H: "Two groups pass both tests: Autos (+0.47, 92% Tesla) and Tech Hardware (+0.13, 65% Apple). Most other positive loadings, in consumer and financial groups, sit inside the gray placebo range, so random non-AI baskets produce them too.",
    S: "Four groups pass. Tech Hardware moves with the chip makers (+0.11); Insurance (−0.15), Banks (−0.12) and Commercial & Professional Services (−0.07) move against them. Semiconductors itself is flagged: its loading is partly shared industry movement.",
    C: "Five groups pass, and all five also pass the stricter Benjamini-Yekutieli correction: Tech Hardware (+0.20), and four groups moving against the factor: defensive Staples Retail (−0.33) and Pharma & Biotech (−0.32), financial Insurance (−0.30), and business-services Commercial & Professional Services (−0.16).",
  },
  robust: {
    H: "Without the five biggest AI-factor days, Autos falls from +0.47 to +0.24 and Tech Hardware from +0.13 to +0.08, and neither still passes; those five days carry 19% of the factor's variance. Without earnings days both still pass. So these links show up mainly on a handful of large AI days, not on ordinary days. Five days can't separate AI news spreading from coincidence: on one, the reaction to Alphabet's July 2026 earnings, Tesla also fell 14.5% on its own report.",
    S: "All four links also hold on ordinary days: they still pass with either set of days removed. Insurance barely moves (−0.15, −0.15, −0.14); Banks weakens the most without the biggest days (−0.12 to −0.08).",
    C: "Four of five links also hold on ordinary days. Commercial & Professional Services misses narrowly without earnings days (q 0.102, just above the 0.10 cutoff). The other four stay within 0.07 of their all-days betas.",
  },
  scenario: {
    H: "On the hyperscalers' 10 biggest down days, Consumer Discretionary fell 1.4% on average while Information Technology rose 1.0%, consistent with investors rotating from the spenders into the rest of tech. Four of the 20 days were hyperscaler earnings reactions.",
    S: "On the chip makers' 10 biggest down days, Communication Services rose 1.5% and Health Care 0.6% on average, consistent with a rotation out of semis. On their biggest up days, Financials fell 0.5%.",
    C: "On the combined basket's 10 biggest down days, Health Care rose 1.0% on average, and still 1.0% after removing factor effects. On its biggest up days, Information Technology rose 1.2%. Eight of the 20 days were earnings reactions for a basket company.",
  },
  decoupling: {
    any: "The correlation swung widely: 0.91 in May 2025, about 0.2 by the start of the analysis year, back up to 0.69 at the end of 2025, then about 0.1 from July 2026 on. Over the analysis year as a whole it was 0.33, and once market, style and rate effects are removed from each basket, the two AI factors are uncorrelated (−0.03). That is why the hyperscaler and semis results differ so much.",
  },
  hs: {
    any: "Most groups load on neither factor, so they cluster near the center. Tech Hardware is the only group significant against both. Switch to the joint model: Semiconductors' hyperscaler beta moves from −0.27 to +0.08 once both baskets leave the market control. Together with its 33rd-percentile placebo rank, that makes the −0.27 likely a market-control effect rather than AI.",
  },
  rolling: rollingNote,
};

/* Computed for the selected basket and window: for each significant group, the share of
   windows with the same sign as the full-period beta, and the share with |t| above 2. */
function rollingNote(view, st) {
  const w = st.window;
  const series = DATA.rolling.series[view][w];
  const sig = DATA.full[view].filter((r) => r.significant);
  if (!sig.length) return "";
  const pct = (x) => `${Math.round(x * 100)}%`;
  const parts = sig.map((r) => {
    const b = series[r.group].beta, se = series[r.group].se;
    const same = b.filter((x) => Math.sign(x) === Math.sign(r.beta)).length / b.length;
    const strong = b.filter((x, i) => Math.abs(x / se[i]) > 2).length / b.length;
    return `${shortLabel(r.group)} ${pct(same)} / ${pct(strong)}`;
  });
  const tail = view === "H" ? " Signs stay steady far more often than windows are individually significant, which fits a full-year result that leans on a handful of large days." : "";
  const early = w === "252" ? " The 252-day windows ending early in the analysis year mostly cover the prior year." : "";
  return `In ${w}-day windows, share with the same sign as the full year / share individually significant (|t| above 2): ${parts.join("; ")}.${tail}${early}`;
}

function noteFor(slot, view, st) {
  const n = NOTES[slot];
  if (typeof n === "function") return n(view, st);
  return n ? n[view] || n.any || "" : "";
}
