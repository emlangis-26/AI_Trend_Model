/* Chart renderers (Plotly). Each takes (el, state) and draws into el.
   Uses helpers and DATA from app.js at call time. Colors come from CSS variables so
   light and dark mode each use their own validated palette steps. */
"use strict";

function theme() {
  const cs = getComputedStyle(document.documentElement);
  const v = (n) => cs.getPropertyValue(n).trim();
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  return {
    dark, text: v("--text-primary"), text2: v("--text-secondary"), grid: v("--grid"), border: v("--border"),
    surface: v("--surface-1"), pos: v("--pos"), neg: v("--neg"), band: v("--band"),
    s1: v("--series-1"), s2: v("--series-2"), s3: v("--series-3"),
    neutral: dark ? "#383838" : "#efefef", font: v("--font"),
  };
}

function baseLayout(t, extra = {}) {
  return {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: t.font, size: 12, color: t.text },
    margin: { l: 10, r: 16, t: 10, b: 40 },
    hoverlabel: { bgcolor: t.surface, bordercolor: t.border, font: { color: t.text, family: t.font, size: 12 }, align: "left" },
    showlegend: true,
    legend: { orientation: "h", x: 0, y: 1.02, yanchor: "bottom", font: { size: 12, color: t.text2 } },
    ...extra,
  };
}
const AXIS = (t, extra = {}) => ({
  gridcolor: t.grid, zerolinecolor: t.text2, zerolinewidth: 1, linecolor: t.border,
  tickfont: { color: t.text2, size: 11 }, title: { font: { color: t.text2, size: 12 } }, automargin: true, ...extra,
});
const CONFIG = { displayModeBar: false, responsive: true };

function plotDiv(el, cls = "plot") {
  const d = document.createElement("div");
  d.className = cls;
  el.appendChild(d);
  return d;
}
function rgba(hex, a) {
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
const SHORT = {
  "Commercial & Professional Services": "Commercial & Prof. Services",
  "Technology Hardware & Equipment": "Tech Hardware",
  "Semiconductors & Semiconductor Equipment": "Semiconductors",
  "Consumer Staples Distribution & Retail": "Staples Retail",
  "Consumer Discretionary Distribution & Retail": "Discretionary Retail",
  "Pharmaceuticals, Biotechnology & Life Sciences": "Pharma & Biotech",
  "Real Estate Management & Development": "Real Estate Mgmt",
  "Health Care Equipment & Services": "Health Care Equipment",
  "Household & Personal Products": "Household Products",
  "Food, Beverage & Tobacco": "Food & Beverage",
  "Equity Real Estate Investment Trusts (REITs)": "REITs",
  "Automobiles & Components": "Autos",
  "Consumer Durables & Apparel": "Consumer Durables",
  "Telecommunication Services": "Telecom",
};
const shortLabel = (g) => SHORT[label(g)] || label(g);

function groupLabel(r, maxLen = 44) {
  let s = label(r.group);
  if (s.length > maxLen) s = s.slice(0, maxLen - 1) + "…";
  return s;
}

/* ---------------------------------------------------------------- 1. ranked bars */
function chartRanked(el, st) {
  const t = theme();
  const rows = rowsFor(st.view, st.grouping).slice().sort((a, b) => a.beta - b.beta);
  const y = rows.map((r) => r.group);
  const ticktext = rows.map((r) => {
    const name = esc(groupLabel(r));
    const dom = r.single_stock_dominated ? ` <span style="color:${t.text2}">· ${esc(r.top_name)} ${Math.round(r.top_weight * 100)}%</span>` : "";
    return (r.significant ? `<b>${name}</b>` : name) + dom;
  });
  const hasBand = rows.some((r) => r.placebo_p05 != null);
  const traces = [];
  if (hasBand) {
    traces.push({
      type: "bar", orientation: "h", y, base: rows.map((r) => r.placebo_p05),
      x: rows.map((r) => r.placebo_p95 - r.placebo_p05), width: 0.82,
      marker: { color: t.band, line: { width: 0 } }, name: "Placebo range (5th–95th percentile)", hoverinfo: "skip",
    });
  }
  traces.push({
    type: "bar", orientation: "h", y, x: rows.map((r) => r.beta), width: 0.46,
    marker: {
      color: rows.map((r) => (r.beta >= 0 ? t.pos : t.neg)),
      opacity: rows.map((r) => (r.significant ? 1 : 0.38)),
      line: { width: 0 },
      pattern: { shape: rows.map((r) => (r.flagged ? "/" : "")), fgcolor: t.surface, size: 6, solidity: 0.35 },
    },
    error_x: { type: "data", array: rows.map((r) => 1.96 * r.se), color: t.text2, thickness: 1, width: 0 },
    name: "AI beta with 95% interval", showlegend: false,
    customdata: rows.map((r) => [
      label(r.group), fmt(r.beta - 1.96 * r.se), fmt(r.beta + 1.96 * r.se), fmtQ(r.q_bh),
      r.placebo_p05 != null ? `${fmt(r.placebo_p05)} to ${fmt(r.placebo_p95)} (beta at ${r.placebo_pct.toFixed(0)}th pct)` : "not run at this level",
      r.significant ? "Significant" : r.flagged ? "Flagged: shares industry with basket names, outside the test" : r.in_family === false ? "Not tested at this level" : "Not significant",
      r.single_stock_dominated ? `${r.top_name} is ${Math.round(r.top_weight * 100)}% of the group` : "",
    ]),
    hovertemplate: "<b>%{customdata[0]}</b><br>AI beta %{x:+.2f} (95%: %{customdata[1]} to %{customdata[2]})<br>" +
      "FDR q: %{customdata[3]}<br>Placebo: %{customdata[4]}<br>%{customdata[5]}<br>%{customdata[6]}<extra></extra>",
  });
  // legend entries: one per sign, since the bar trace mixes both colors
  for (const [name, color] of [["Positive AI beta (95% interval)", t.pos], ["Negative AI beta", t.neg]]) {
    traces.push({ type: "bar", orientation: "h", x: [null], y: [y[0]], name, marker: { color }, hoverinfo: "skip" });
  }
  const div = plotDiv(el);
  Plotly.newPlot(div, traces, baseLayout(t, {
    barmode: "overlay", height: Math.max(320, rows.length * 27 + 90),
    margin: { l: 10, r: 20, t: 36, b: 44 },
    xaxis: AXIS(t, { title: { text: "AI beta: group excess return per unit of the AI factor" }, zeroline: true }),
    yaxis: AXIS(t, { tickmode: "array", tickvals: y, ticktext, gridcolor: "rgba(0,0,0,0)", tickfont: { color: t.text, size: 12 } }),
    bargap: 0.25,
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Bold name and solid bar: significant under the locked rule (passes FDR and sits outside the placebo range). Faded: not significant. Hatched: flagged, because the group holds the basket's industry peers. ${hasBand ? "" : "The placebo test runs at the industry-group level only."}</p>`);
}

/* ---------------------------------------------------------------- 2. placebo histogram */
function placeboDefault(view) {
  const rows = DATA.full[view].filter((r) => r.level === "industry_group" && !r.flagged);
  const sig = rows.filter((r) => r.significant).sort((a, b) => Math.abs(b.beta) - Math.abs(a.beta));
  return (sig[0] || rows.sort((a, b) => Math.abs(b.beta) - Math.abs(a.beta))[0]).group;
}
function chartPlacebo(el, st) {
  const t = theme();
  const groups = Object.keys(DATA.placebo[st.view]);
  const g = groups.includes(st.pg) ? st.pg : placeboDefault(st.view);
  const r = DATA.full[st.view].find((x) => x.group === g);
  const draws = DATA.placebo[st.view][g];

  const opts = groups.slice().sort((a, b) => label(a).localeCompare(label(b))).map((x) => {
    const rr = DATA.full[st.view].find((y) => y.group === x);
    return `<option value="${esc(x)}"${x === g ? " selected" : ""}>${esc(label(x))}${rr.significant ? " (significant)" : ""}</option>`;
  }).join("");
  el.insertAdjacentHTML("beforeend", `<div class="chart-controls"><label>Group <select data-local="pg">${opts}</select></label></div>`);
  $("select", el).addEventListener("change", (e) => setState("pg", e.target.value));

  const col = r.beta >= 0 ? t.pos : t.neg;
  const lo = Math.min(r.beta, ...draws), hi = Math.max(r.beta, ...draws), pad = (hi - lo) * 0.06;
  const div = plotDiv(el);
  Plotly.newPlot(div, [{
    type: "histogram", x: draws, nbinsx: 40, name: `${draws.length} placebo baskets`,
    marker: { color: rgba(t.text2.startsWith("#") ? t.text2 : "#888888", 0.55), line: { color: t.surface, width: 1 } },
    hovertemplate: "Placebo betas %{x}<br>%{y} baskets<extra></extra>",
  }, {
    type: "scatter", mode: "lines", x: [r.beta, r.beta], y: [0, 1], yaxis: "y2", name: "Actual AI beta",
    line: { color: col, width: 2.5 }, hovertemplate: `Actual AI beta ${fmt(r.beta)}<extra></extra>`,
  }], baseLayout(t, {
    height: 330, margin: { l: 10, r: 20, t: 36, b: 44 },
    xaxis: AXIS(t, { title: { text: "AI beta" }, range: [lo - pad, hi + pad] }),
    yaxis: AXIS(t, { title: { text: "Placebo baskets" } }),
    yaxis2: { overlaying: "y", range: [0, 1], visible: false },
    shapes: [{ type: "rect", xref: "x", yref: "paper", x0: r.placebo_p05, x1: r.placebo_p95, y0: 0, y1: 1,
               fillcolor: t.band, line: { width: 0 }, layer: "below" }],
    annotations: [{ x: r.beta, y: 1, yref: "paper", xanchor: r.beta > r.placebo_p50 ? "right" : "left", yanchor: "top",
                    text: `<b>${esc(label(g))}</b><br>actual ${fmt(r.beta)}, ${r.placebo_pct.toFixed(0)}th percentile`,
                    showarrow: false, xshift: r.beta > r.placebo_p50 ? -6 : 6, font: { size: 12, color: t.text }, align: r.beta > r.placebo_p50 ? "right" : "left" }],
    bargap: 0.04,
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Gray bars: the same group's beta on ${draws.length} non-AI baskets matched on market beta, momentum, value and volatility (draws containing the group's own members are left out). Shaded: the 5th–95th percentile range. ${r.significant ? "This group is significant." : r.flagged ? "This group is flagged and outside the test." : "This group is not significant."}</p>`);
}

/* ---------------------------------------------------------------- 3. scenario heatmap */
function chartScenario(el, st) {
  const t = theme();
  const sc = DATA.scenario[st.view];
  const mode = st.scen;
  el.insertAdjacentHTML("beforeend", `<div class="chart-controls" role="radiogroup" aria-label="Return measure">
    <button type="button" role="radio" data-local="scen" data-value="raw" aria-checked="${mode === "raw"}">Raw return</button>
    <button type="button" role="radio" data-local="scen" data-value="net" aria-checked="${mode === "net"}">Net of standard factors</button></div>`);
  $$("[data-local=scen]", el).forEach((b) => b.addEventListener("click", () => setState("scen", b.dataset.value)));

  const pre = PREFIX[st.grouping];
  const groups = Object.keys(sc.groups).filter((g) => g.startsWith(pre));
  const fmtDate = (d) => new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "2-digit", timeZone: "UTC" });
  // numeric columns: 0-19 = days, 20 = empty gap, 21-22 = averages
  const xt = sc.days.map((d) => fmtDate(d.date) + (d.basket_earnings.length ? " (E)" : ""));
  const avgUp = (g) => sc.groups[g][`avg_up_${mode}`], avgDn = (g) => sc.groups[g][`avg_down_${mode}`];
  const xAll = [...sc.days.map((_, i) => i), 20, 21, 22];
  const xtAll = [...xt, "", "<b>Avg up days</b>", "<b>Avg down days</b>"];
  // sort groups by their average-up minus average-down spread so the pattern reads top to bottom
  groups.sort((a, b) => (avgUp(a) - avgDn(a)) - (avgUp(b) - avgDn(b)));
  const z = groups.map((g) => [...sc.groups[g][mode].map((v) => v * 100), null, avgUp(g) * 100, avgDn(g) * 100]);
  const flat = z.flat().filter((v) => v != null).map(Math.abs).sort((a, b) => a - b);
  const zmax = Math.max(0.5, flat[Math.floor(flat.length * 0.95)]);
  const custom = groups.map((g) => [...sc.days.map((d) => [label(g), d.date, fmt(d.ai_factor * 100, 2) + "%",
    d.basket_earnings.length ? "Basket earnings: " + d.basket_earnings.join(", ") : "No basket earnings", d.direction]),
    [label(g), "", "", "", ""], [label(g), "Average of the 10 up days", "", "", "up"], [label(g), "Average of the 10 down days", "", "", "down"]]);
  const div = plotDiv(el);
  Plotly.newPlot(div, [{
    type: "heatmap", x: xAll, y: groups, z, customdata: custom, xgap: 2, ygap: 2,
    zmid: 0, zmin: -zmax, zmax, colorscale: [[0, t.neg], [0.5, t.neutral], [1, t.pos]],
    colorbar: { title: { text: mode === "raw" ? "Return %" : "Net %", font: { color: t.text2, size: 11 } }, thickness: 10, len: 0.8,
                tickfont: { color: t.text2, size: 10 }, outlinewidth: 0 },
    hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>" + (mode === "raw" ? "Return" : "Return net of factors") +
      " %{z:+.2f}%<br>AI factor that day: %{customdata[2]}<br>%{customdata[3]}<extra></extra>",
    hoverongaps: false, showscale: true, name: "",
  }], baseLayout(t, {
    showlegend: false, height: Math.max(300, groups.length * 24 + 140), margin: { l: 10, r: 10, t: 30, b: 90 },
    xaxis: AXIS(t, { type: "linear", range: [-0.5, 22.5], tickmode: "array", tickvals: xAll, ticktext: xtAll, tickangle: -50,
                     gridcolor: "rgba(0,0,0,0)", zeroline: false, fixedrange: true, showline: false }),
    yaxis: AXIS(t, { tickmode: "array", tickvals: groups, ticktext: groups.map((g) => esc(label(g).slice(0, 40))), gridcolor: "rgba(0,0,0,0)", fixedrange: true, tickfont: { color: t.text, size: 11 } }),
    annotations: [
      { x: 4.5, y: 1.0, yref: "paper", yanchor: "bottom", text: "10 largest AI-factor up days", showarrow: false, font: { color: t.text2, size: 12 } },
      { x: 14.5, y: 1.0, yref: "paper", yanchor: "bottom", text: "10 largest down days", showarrow: false, font: { color: t.text2, size: 12 } },
    ],
  }), CONFIG);
  const nE = sc.days.filter((d) => d.basket_earnings.length).length;
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Blue: group rose; red: group fell; gray: flat. (E) marks the ${nE} days that were earnings reaction days for a basket company. ${mode === "net" ? "Net: the return minus what the market, style and rate factors explain, using full-year betas." : "Raw returns can be checked against a price chart."} Groups are ordered by how much more they rose on up days than on down days.</p>`);
}

/* ---------------------------------------------------------------- 4. H vs S scatter */
function chartHS(el, st) {
  const t = theme();
  const mode = st.hs;
  el.insertAdjacentHTML("beforeend", `<div class="chart-controls" role="radiogroup" aria-label="Model">
    <button type="button" role="radio" data-local="hs" data-value="separate" aria-checked="${mode === "separate"}">Separate models</button>
    <button type="button" role="radio" data-local="hs" data-value="joint" aria-checked="${mode === "joint"}">Joint model (both factors together)</button></div>`);
  $$("[data-local=hs]", el).forEach((b) => b.addEventListener("click", () => setState("hs", b.dataset.value)));

  const pre = PREFIX[st.grouping];
  const H = Object.fromEntries(DATA.full.H.map((r) => [r.group, r]));
  const S = Object.fromEntries(DATA.full.S.map((r) => [r.group, r]));
  const J = Object.fromEntries(DATA.joint_h_s.map((r) => [r.group, r]));
  const pts = Object.keys(H).filter((g) => g.startsWith(pre)).map((g) => ({
    g, x: mode === "joint" ? J[g].beta_H : H[g].beta, y: mode === "joint" ? J[g].beta_S : S[g].beta,
    sigH: !!H[g].significant, sigS: !!S[g].significant,
  }));
  const hi = pts.filter((p) => p.sigH || p.sigS), lo = pts.filter((p) => !(p.sigH || p.sigS));
  const hover = "<b>%{customdata[0]}</b><br>Hyperscaler beta %{x:+.2f}<br>Semis beta %{y:+.2f}<br>%{customdata[1]}<extra></extra>";
  const cd = (p) => [label(p.g), p.sigH && p.sigS ? "Significant in both views" : p.sigH ? "Significant in the hyperscaler view" : p.sigS ? "Significant in the semis view" : "Not significant in either view"];
  const div = plotDiv(el);
  Plotly.newPlot(div, [
    { type: "scatter", mode: "markers", x: lo.map((p) => p.x), y: lo.map((p) => p.y), customdata: lo.map(cd), hovertemplate: hover,
      name: "Not significant in either view", marker: { size: 10, color: "rgba(0,0,0,0)", line: { color: t.text2, width: 1.5 } } },
    { type: "scatter", mode: "markers+text", x: hi.map((p) => p.x), y: hi.map((p) => p.y), customdata: hi.map(cd), hovertemplate: hover,
      text: hi.map((p) => esc(shortLabel(p.g))), textposition: hi.map((p) => (p.x > 0 ? "middle left" : "middle right")),
      textfont: { size: 11, color: t.text }, cliponaxis: false,
      name: "Significant in the hyperscaler or semis view", marker: { size: 11, color: t.s1, line: { color: t.surface, width: 2 } } },
  ], baseLayout(t, {
    height: 440, margin: { l: 10, r: 20, t: 36, b: 50 },
    xaxis: AXIS(t, { title: { text: "Hyperscaler AI beta" }, zeroline: true }),
    yaxis: AXIS(t, { title: { text: "Semis AI beta" }, zeroline: true }),
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Top right: moves with both spenders and suppliers. Bottom left: moves against both. ${mode === "joint" ? "Joint model: both factors in one regression, with both baskets removed from the market control and the groups." : "Separate models: each factor estimated on its own."}</p>`);
}

const CHARTS = { ranked: chartRanked, placebo: chartPlacebo, scenario: chartScenario, hs: chartHS };
