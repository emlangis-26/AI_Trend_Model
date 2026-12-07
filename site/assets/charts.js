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
  "Communication Services": "Comm. Services",
  "Consumer Discretionary": "Cons. Discretionary",
  "Information Technology": "Info Tech",
  "Utilities: independent power producers": "Power producers",
  "Utilities: regulated": "Regulated utilities",
};

/* Scatter label positions: beside the point, away from x = 0; for two points close
   together, the upper label goes above and the lower one below so they don't collide. */
function labelPositions(xs, ys, texts, plotW = 860, plotH = 330, allX = xs, allY = ys) {
  // Greedy: in pixel space (approximate plot size, scaled to ALL plotted points so spacing is
  // realistic), try right/left/above/below each point and take the first box that doesn't
  // overlap a label or any marker already placed.
  const x0 = Math.min(...allX), y1 = Math.max(...allY);
  const xr = Math.max(...allX) - x0 || 1, yr = y1 - Math.min(...allY) || 1;
  const toPx = (x) => ((x - x0) / xr) * plotW, toPy = (y) => ((y1 - y) / yr) * plotH;
  const px = xs.map(toPx), py = ys.map(toPy);
  const boxes = allX.map((x, i) => [toPx(x) - 6, toPy(allY[i]) - 6, toPx(x) + 6, toPy(allY[i]) + 6]);   // every marker
  const overlaps = (b) => boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1]);
  const pos = new Array(xs.length);
  const order = xs.map((_, i) => i).sort((a, b) => py[a] - py[b]);
  for (const i of order) {
    const w = (texts[i] || "").length * 6.2 + 6, h = 14, x = px[i], y = py[i];
    const cands = [
      [x < plotW * 0.7 ? "middle right" : "middle left", x < plotW * 0.7 ? [x + 8, y - h / 2, x + 8 + w, y + h / 2] : [x - 8 - w, y - h / 2, x - 8, y + h / 2]],
      [x < plotW * 0.7 ? "middle left" : "middle right", x < plotW * 0.7 ? [x - 8 - w, y - h / 2, x - 8, y + h / 2] : [x + 8, y - h / 2, x + 8 + w, y + h / 2]],
      ["top center", [x - w / 2, y - 8 - h, x + w / 2, y - 8]],
      ["bottom center", [x - w / 2, y + 8, x + w / 2, y + 8 + h]],
    ];
    const pick = cands.find(([, b]) => !overlaps(b)) || cands[0];
    pos[i] = pick[0];
    boxes.push(pick[1]);
  }
  return pos;
}

/* Spread end-of-line labels so none sit closer than minGap (in y units). */
function spreadLabels(ys, minGap) {
  const order = ys.map((y, i) => [y, i]).sort((a, b) => a[0] - b[0]);
  const out = ys.slice();
  for (let k = 1; k < order.length; k++) {
    const prev = out[order[k - 1][1]], i = order[k][1];
    if (out[i] - prev < minGap) out[i] = prev + minGap;
  }
  return out;
}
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
  const tested = st.grouping === "industry_group", fewPoints = lo.length <= 12;
  const labelled = pts.filter((p) => fewPoints || p.sigH || p.sigS);
  const posOf = Object.fromEntries(labelPositions(labelled.map((p) => p.x), labelled.map((p) => p.y),
    labelled.map((p) => shortLabel(p.g)), 860, 360, pts.map((p) => p.x), pts.map((p) => p.y)).map((ps, i) => [labelled[i].g, ps]));
  const hover = "<b>%{customdata[0]}</b><br>Hyperscaler beta %{x:+.2f}<br>Semis beta %{y:+.2f}<br>%{customdata[1]}<extra></extra>";
  const cd = (p) => [label(p.g), !tested ? "Significance is tested at the industry-group level" :
    p.sigH && p.sigS ? "Significant in both views" : p.sigH ? "Significant in the hyperscaler view" : p.sigS ? "Significant in the semis view" : "Not significant in either view"];
  const div = plotDiv(el);
  Plotly.newPlot(div, [
    { type: "scatter", mode: fewPoints ? "markers+text" : "markers", x: lo.map((p) => p.x), y: lo.map((p) => p.y), customdata: lo.map(cd), hovertemplate: hover,
      text: lo.map((p) => esc(shortLabel(p.g))), textposition: lo.map((p) => posOf[p.g]),
      textfont: { size: 11, color: t.text2 }, cliponaxis: false,
      name: tested ? "Not significant in either view" : "Not tested at this level (tests run on industry groups)",
      marker: { size: 10, color: "rgba(0,0,0,0)", line: { color: t.text2, width: 1.5 } } },
    { type: "scatter", mode: "markers+text", x: hi.map((p) => p.x), y: hi.map((p) => p.y), customdata: hi.map(cd), hovertemplate: hover,
      text: hi.map((p) => esc(shortLabel(p.g))), textposition: hi.map((p) => posOf[p.g]),
      textfont: { size: 11, color: t.text }, cliponaxis: false,
      name: "Significant in the hyperscaler or semis view", marker: { size: 11, color: t.s1, line: { color: t.surface, width: 2 } } },
  ], baseLayout(t, {
    height: 440, margin: { l: 10, r: 20, t: 36, b: 50 },
    xaxis: AXIS(t, { title: { text: "Hyperscaler AI beta" }, zeroline: true }),
    yaxis: AXIS(t, { title: { text: "Semis AI beta" }, zeroline: true }),
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Top right: moves with both spenders and suppliers. Bottom left: moves against both. ${mode === "joint" ? "Joint model: both factors in one regression, with both baskets removed from the market control and the groups." : "Separate models: each factor estimated on its own."}</p>`);
}

/* ---------------------------------------------------------------- 5. rolling lines */
function rollingDefaults(st) {
  const rows = rowsFor(st.view, st.grouping);
  const sig = rows.filter((r) => r.significant).sort((a, b) => Math.abs(b.beta) - Math.abs(a.beta));
  const rest = rows.filter((r) => !r.significant && !r.flagged).sort((a, b) => Math.abs(b.beta) - Math.abs(a.beta));
  return [...sig, ...rest].slice(0, 3).map((r) => r.group);
}
function chartRolling(el, st) {
  const t = theme();
  const series = DATA.rolling.series[st.view][st.window];
  const pre = PREFIX[st.grouping];
  const all = Object.keys(series).filter((g) => g.startsWith(pre)).sort((a, b) => label(a).localeCompare(label(b)));
  let picked = (st.rg ? st.rg.split("|") : []).filter((g) => all.includes(g));
  if (!picked.length) picked = rollingDefaults(st);

  const sel = (i) => `<label>Line ${i + 1} <select data-rg="${i}"><option value="">(none)</option>${all.map((g) =>
    `<option value="${esc(g)}"${picked[i] === g ? " selected" : ""}>${esc(label(g))}</option>`).join("")}</select></label>`;
  el.insertAdjacentHTML("beforeend", `<div class="chart-controls">${[0, 1, 2].map(sel).join("")}</div>`);
  $$("select[data-rg]", el).forEach((s) => s.addEventListener("change", () => {
    const v = $$("select[data-rg]", el).map((x) => x.value).filter(Boolean);
    setState("rg", [...new Set(v)].join("|") || "none");
  }));
  if (st.rg === "none") picked = [];

  const dates = DATA.rolling.dates;
  const colors = [t.s1, t.s2, t.s3];
  const traces = [], annotations = [];
  picked.forEach((g, i) => {
    const b = series[g].beta, se = series[g].se;
    const up = b.map((v, j) => v + 1.96 * se[j]), lo = b.map((v, j) => v - 1.96 * se[j]);
    traces.push({ type: "scatter", mode: "lines", x: [...dates, ...dates.slice().reverse()], y: [...up, ...lo.slice().reverse()],
      fill: "toself", fillcolor: rgba(colors[i], 0.13), line: { width: 0 }, hoverinfo: "skip", showlegend: false });
    traces.push({ type: "scatter", mode: "lines", x: dates, y: b, name: label(g), line: { color: colors[i], width: 2 },
      customdata: b.map((_, j) => [fmt(lo[j]), fmt(up[j])]),
      hovertemplate: `${esc(shortLabel(g))}: %{y:+.2f} (%{customdata[0]} to %{customdata[1]})<extra></extra>` });
    annotations.push({ x: dates[dates.length - 1], y: b[b.length - 1], xanchor: "left", xshift: 6, text: esc(shortLabel(g)),
      showarrow: false, font: { size: 11, color: t.text } });
  });
  // keep end labels apart: minimum gap of 7% of the plotted range
  const allY = traces.filter((tr) => tr.fill).flatMap((tr) => tr.y);
  const gap = allY.length ? (Math.max(...allY) - Math.min(...allY)) * 0.07 : 0;
  spreadLabels(annotations.map((a) => a.y), gap).forEach((y, i) => (annotations[i].y = y));
  const div = plotDiv(el);
  Plotly.newPlot(div, traces, baseLayout(t, {
    height: 380, hovermode: "x unified", margin: { l: 10, r: 150, t: 36, b: 40 },
    xaxis: AXIS(t, { type: "date", range: [dates[0], dates[dates.length - 1]], showspikes: true, spikemode: "across", spikecolor: t.text2, spikethickness: 1, spikedash: "solid" }),
    yaxis: AXIS(t, { title: { text: `AI beta, ${st.window}-day window` }, zeroline: true }),
    annotations,
  }), CONFIG);
  const n = DATA.rolling.dates.length;
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Each point is the AI beta estimated over the ${st.window} trading days ending that date (${n} window end dates); shaded: 95% interval. Neighboring windows share most of their days, so the lines are smooth by construction and are not independent evidence. ${st.window === "60" ? "60-day estimates are descriptive only." : ""}</p>`);
}

/* ---------------------------------------------------------------- 6. stability across windows */
function median(a) { const s = a.slice().sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
function stabilityRows(st) {
  const S = DATA.rolling.series[st.view];
  return rowsFor(st.view, st.grouping).map((r) => {
    const w = {};
    for (const k of ["60", "126", "252"]) {
      const b = S[k][r.group].beta;
      w[k] = { med: median(b), agree: b.filter((v) => Math.sign(v) === Math.sign(r.beta)).length / b.length,
               p10: b.slice().sort((x, y) => x - y)[Math.floor(b.length * 0.1)], p90: b.slice().sort((x, y) => x - y)[Math.floor(b.length * 0.9)] };
    }
    return { r, w };
  }).sort((a, b) => a.r.beta - b.r.beta);
}
function chartStability(el, st) {
  const t = theme();
  const rows = stabilityRows(st);
  const cols = ["60", "126", "252", "full"];
  const colText = ["60-day windows (median)", "126-day windows (median)", "252-day windows (median)", "Full period"];
  const z = rows.map(({ r, w }) => [w["60"].med, w["126"].med, w["252"].med, r.beta]);
  const custom = rows.map(({ r, w }) => [...["60", "126", "252"].map((k) => [label(r.group),
    `${k}-day windows: median ${fmt(w[k].med)}, 10th–90th pct ${fmt(w[k].p10)} to ${fmt(w[k].p90)}`,
    `Same sign as full period in ${Math.round(w[k].agree * 100)}% of windows`]),
    [label(r.group), `Full period: ${fmt(r.beta)}`, r.significant ? "Significant" : r.flagged ? "Flagged" : "Not significant"]]);
  const zmax = Math.max(0.1, ...z.flat().map(Math.abs));
  const div = plotDiv(el);
  Plotly.newPlot(div, [{
    type: "heatmap", x: cols, y: rows.map(({ r }) => r.group), z, customdata: custom, xgap: 2, ygap: 2,
    zmid: 0, zmin: -zmax, zmax, colorscale: [[0, t.neg], [0.5, t.neutral], [1, t.pos]],
    colorbar: { title: { text: "AI beta", font: { color: t.text2, size: 11 } }, thickness: 10, len: 0.8, tickfont: { color: t.text2, size: 10 }, outlinewidth: 0 },
    hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{customdata[2]}<extra></extra>", name: "",
  }], baseLayout(t, {
    showlegend: false, height: Math.max(280, rows.length * 24 + 110), margin: { l: 10, r: 10, t: 10, b: 60 },
    xaxis: AXIS(t, { type: "category", tickmode: "array", tickvals: cols, ticktext: colText, side: "bottom", gridcolor: "rgba(0,0,0,0)", fixedrange: true }),
    yaxis: AXIS(t, { tickmode: "array", tickvals: rows.map(({ r }) => r.group),
      ticktext: rows.map(({ r }) => (r.significant ? `<b>${esc(groupLabel(r, 40))}</b>` : esc(groupLabel(r, 40)))),
      gridcolor: "rgba(0,0,0,0)", fixedrange: true, tickfont: { color: t.text, size: 11 } }),
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Each column is the median AI beta across all windows of that length ending in the analysis period; the last column is the full-period estimate. A row that keeps its color across columns is stable; one that fades or flips depends on the window. Bold: significant. Hover for the 10th–90th percentile range and how often each window length agrees in sign with the full period.</p>`);
}

/* ---------------------------------------------------------------- 7. AI beta vs rate sensitivity */
function pearson(x, y) {
  const n = x.length, mx = x.reduce((a, b) => a + b) / n, my = y.reduce((a, b) => a + b) / n;
  let sxy = 0, sx = 0, sy = 0;
  for (let i = 0; i < n; i++) { sxy += (x[i] - mx) * (y[i] - my); sx += (x[i] - mx) ** 2; sy += (y[i] - my) ** 2; }
  return sxy / Math.sqrt(sx * sy);
}
function chartRates(el, st) {
  const t = theme();
  const rows = rowsFor(st.view, st.grouping);
  const per10bp = (r) => r.rate_beta * 10;     // % return per 10 bp rise: beta per 1pp x 0.1 x 100
  const tested = st.grouping === "industry_group";
  const sig = rows.filter((r) => r.significant), rest = rows.filter((r) => !r.significant);
  const hover = "<b>%{customdata[0]}</b><br>Rate sensitivity %{x:+.2f}% per 10 bp rise<br>AI beta %{y:+.2f}<br>%{customdata[1]}<extra></extra>";
  const cd = (r) => [label(r.group), !tested ? "Significance is tested at the industry-group level" : r.significant ? "Significant" : r.flagged ? "Flagged" : "Not significant"];
  const fewPoints = rest.length <= 12;     // label every point when there are few (sectors, drill-downs)
  const labelled = rows.filter((r) => fewPoints || r.significant);
  const posOf = Object.fromEntries(labelPositions(labelled.map(per10bp), labelled.map((r) => r.beta),
    labelled.map((r) => shortLabel(r.group)), 860, 330, rows.map(per10bp), rows.map((r) => r.beta)).map((ps, i) => [labelled[i].group, ps]));
  const rho = pearson(rows.map(per10bp), rows.map((r) => r.beta));
  const div = plotDiv(el);
  Plotly.newPlot(div, [
    { type: "scatter", mode: fewPoints ? "markers+text" : "markers", x: rest.map(per10bp), y: rest.map((r) => r.beta), customdata: rest.map(cd), hovertemplate: hover,
      text: rest.map((r) => esc(shortLabel(r.group))), textposition: rest.map((r) => posOf[r.group]),
      textfont: { size: 11, color: t.text2 }, cliponaxis: false,
      name: tested ? "Not significant" : "Not tested at this level (tests run on industry groups)",
      marker: { size: 10, color: "rgba(0,0,0,0)", line: { color: t.text2, width: 1.5 } } },
    { type: "scatter", mode: "markers+text", x: sig.map(per10bp), y: sig.map((r) => r.beta), customdata: sig.map(cd), hovertemplate: hover,
      text: sig.map((r) => esc(shortLabel(r.group))), textposition: sig.map((r) => posOf[r.group]),
      textfont: { size: 11, color: t.text }, cliponaxis: false,
      name: "Significant", marker: { size: 11, color: t.s1, line: { color: t.surface, width: 2 } } },
  ], baseLayout(t, {
    height: 420, margin: { l: 10, r: 20, t: 36, b: 50 },
    xaxis: AXIS(t, { title: { text: "Rate sensitivity: % return per 10 bp rise in the 10-year yield" }, zeroline: true }),
    yaxis: AXIS(t, { title: { text: `AI beta (${viewName(st.view)})` }, zeroline: true }),
    annotations: [{ xref: "paper", yref: "paper", x: 1, y: 1, xanchor: "right", yanchor: "top", showarrow: false,
      text: `Correlation across groups: ${rho >= 0 ? "+" : "−"}${Math.abs(rho).toFixed(2)}`, font: { size: 12, color: t.text2 } }],
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Rate sensitivity is partial: the group's response to yield moves holding the market and style factors fixed. Both numbers come from the same regression. The AI factor has rate moves removed, so an AI beta is never a rate effect inside one group. This chart asks a different question: are the groups most exposed to AI also the most rate-sensitive? A strong correlation across groups would mean yes; a weak one means AI exposure and rate exposure are spread across different parts of the market.</p>`);
}

const CHARTS = { ranked: chartRanked, placebo: chartPlacebo, scenario: chartScenario, hs: chartHS,
                 rolling: chartRolling, stability: chartStability, rates: chartRates };
