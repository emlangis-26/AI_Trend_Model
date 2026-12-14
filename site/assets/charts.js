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

/* Where a beta sits in its placebo distribution, in words: "below every placebo basket",
   "at the 33rd percentile", "above every placebo basket". */
function placeboRank(pct) {
  const n = Math.round(pct);
  if (n <= 0) return "below every placebo basket";
  if (n >= 100) return "above every placebo basket";
  const v = n % 100, suffix = v >= 11 && v <= 13 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th";
  return `at the ${n}${suffix} percentile`;
}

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
      r.placebo_p05 != null ? `${fmt(r.placebo_p05)} to ${fmt(r.placebo_p95)} (${placeboRank(r.placebo_pct)})` : "not run at this level",
      r.significant ? "Significant" : r.flagged ? "Flagged: shares industry with basket names, outside the test" : r.in_family === false ? "Not tested at this level" : "Not significant",
      r.single_stock_dominated ? `${r.top_name} is ${Math.round(r.top_weight * 100)}% of the group` : "",
      fmt(r.beta),
    ]),
    hovertemplate: "<b>%{customdata[0]}</b><br>AI beta %{customdata[7]} (95%: %{customdata[1]} to %{customdata[2]})<br>" +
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

/* ---------------------------------------------------------------- 3. scenario heatmap (sectors) */
function chartScenario(el, st) {
  const t = theme();
  const sc = DATA.scenario[st.view];
  const mode = st.scen;
  el.insertAdjacentHTML("beforeend", `<div class="chart-controls" role="radiogroup" aria-label="Return measure">
    <button type="button" role="radio" data-local="scen" data-value="raw" aria-checked="${mode === "raw"}">Raw return</button>
    <button type="button" role="radio" data-local="scen" data-value="net" aria-checked="${mode === "net"}">Net of standard factors</button></div>`);
  $$("[data-local=scen]", el).forEach((b) => b.addEventListener("click", () => setState("scen", b.dataset.value)));

  const groups = Object.keys(sc.groups).filter((g) => g.startsWith("SEC:"));     // sectors only, for readability
  const fmtDate = (d) => new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "2-digit", timeZone: "UTC" });
  // columns: 0-1 = averages, 2 = gap, 3-12 = up days, 13-22 = down days
  const avgUp = (g) => sc.groups[g][`avg_up_${mode}`], avgDn = (g) => sc.groups[g][`avg_down_${mode}`];
  const xAll = [0, 1, 2, ...sc.days.map((_, i) => i + 3)];
  const xtAll = ["<b>Avg up days</b>", "<b>Avg down days</b>", "", ...sc.days.map((d) => fmtDate(d.date) + (d.basket_earnings.length ? " (E)" : ""))];
  groups.sort((a, b) => (avgUp(a) - avgDn(a)) - (avgUp(b) - avgDn(b)));
  const z = groups.map((g) => [avgUp(g) * 100, avgDn(g) * 100, null, ...sc.groups[g][mode].map((v) => v * 100)]);
  const flat = z.flat().filter((v) => v != null).map(Math.abs).sort((a, b) => a - b);
  const zmax = Math.max(0.5, flat[Math.floor(flat.length * 0.95)]);
  const pctTxt = (v) => (v == null ? "" : fmt(v, 2) + "%");
  const custom = groups.map((g, gi) => [
    [label(g), "Average of the 10 up days", "", "", pctTxt(z[gi][0])], [label(g), "Average of the 10 down days", "", "", pctTxt(z[gi][1])],
    [label(g), "", "", "", ""],
    ...sc.days.map((d, di) => [label(g), d.date, "<br>AI factor that day: " + fmt(d.ai_factor * 100, 2) + "%",
      d.basket_earnings.length ? "Basket earnings: " + d.basket_earnings.join(", ") : "No basket earnings", pctTxt(z[gi][di + 3])])]);
  const div = plotDiv(el);
  Plotly.newPlot(div, [{
    type: "heatmap", x: xAll, y: groups, z, customdata: custom, xgap: 2, ygap: 2,
    zmid: 0, zmin: -zmax, zmax, colorscale: [[0, t.neg], [0.5, t.neutral], [1, t.pos]],
    colorbar: { title: { text: mode === "raw" ? "Return %" : "Net %", font: { color: t.text2, size: 11 } }, thickness: 10, len: 0.8,
                tickfont: { color: t.text2, size: 10 }, outlinewidth: 0 },
    hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>" + (mode === "raw" ? "Return" : "Return net of factors") +
      " %{customdata[4]}%{customdata[2]}<br>%{customdata[3]}<extra></extra>",
    hoverongaps: false, showscale: true, name: "",
  }], baseLayout(t, {
    showlegend: false, height: groups.length * 30 + 160, margin: { l: 10, r: 10, t: 30, b: 90 },
    xaxis: AXIS(t, { type: "linear", range: [-0.5, 22.5], tickmode: "array", tickvals: xAll, ticktext: xtAll, tickangle: -50,
                     gridcolor: "rgba(0,0,0,0)", zeroline: false, fixedrange: true, showline: false }),
    yaxis: AXIS(t, { tickmode: "array", tickvals: groups, ticktext: groups.map((g) => esc(label(g))), gridcolor: "rgba(0,0,0,0)", fixedrange: true, tickfont: { color: t.text, size: 12 } }),
    annotations: [
      { x: 0.5, y: 1.0, yref: "paper", yanchor: "bottom", text: "Averages", showarrow: false, font: { color: t.text2, size: 12 } },
      { x: 7.5, y: 1.0, yref: "paper", yanchor: "bottom", text: "10 largest AI-factor up days", showarrow: false, font: { color: t.text2, size: 12 } },
      { x: 17.5, y: 1.0, yref: "paper", yanchor: "bottom", text: "10 largest down days", showarrow: false, font: { color: t.text2, size: 12 } },
    ],
  }), CONFIG);
  const nE = sc.days.filter((d) => d.basket_earnings.length).length;
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Blue: sector rose; red: sector fell; gray: flat. The two left columns average the 10 up and 10 down days. (E) marks the ${nE} days that were earnings reaction days for a basket company. ${mode === "net" ? "Net: the return minus what the market, style and rate factors explain, using full-year betas." : "Raw returns can be checked against a price chart."}</p>`);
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
  const hover = "<b>%{customdata[0]}</b><br>Hyperscaler beta %{customdata[2]}<br>Semis beta %{customdata[3]}<br>%{customdata[1]}<extra></extra>";
  const cd = (p) => [label(p.g), !tested ? "Significance is tested at the industry-group level" :
    p.sigH && p.sigS ? "Significant in both views" : p.sigH ? "Significant in the hyperscaler view" : p.sigS ? "Significant in the semis view" : "Not significant in either view",
    fmt(p.x), fmt(p.y)];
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
  // window length is this chart's own control
  el.insertAdjacentHTML("beforeend", `<div class="chart-controls" role="radiogroup" aria-label="Rolling window">
    <span class="control-label">Window</span>${["60", "126", "252"].map((w) =>
      `<button type="button" role="radio" data-local="window" data-value="${w}" aria-checked="${st.window === w}">${w} days</button>`).join("")}</div>`);
  $$("[data-local=window]", el).forEach((b) => b.addEventListener("click", () => setState("window", b.dataset.value)));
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
      customdata: b.map((v, j) => [fmt(lo[j]), fmt(up[j]), fmt(v)]),
      hovertemplate: `${esc(shortLabel(g))}: %{customdata[2]} (%{customdata[0]} to %{customdata[1]})<extra></extra>` });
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

/* ---------------------------------------------------------------- 2. robustness: before and after */
function robustRows(view) {
  const sig = new Set(DATA.full[view].filter((r) => r.significant).map((r) => r.group));
  return DATA.robustness[view].filter((r) => sig.has(r.group)).sort((a, b) => a.beta_AI - b.beta_AI);
}
function chartRobust(el, st) {
  const t = theme();
  const rows = robustRows(st.view);
  if (!rows.length) { el.insertAdjacentHTML("beforeend", `<p class="chart-key">No significant groups for this basket.</p>`); return; }
  const y = rows.map((r) => r.group);
  const SERIES = [
    ["All days", "beta_AI", "q_bh", t.s1, "circle"],
    ["Without the 5 biggest AI-factor days", "drop_top5_abs_ai_days_beta", "drop_top5_abs_ai_days_q", t.s2, "diamond"],
    ["Without the basket's earnings days", "exclude_earnings_days_beta", "exclude_earnings_days_q", t.s3, "square"],
  ];
  const traces = [{   // thin connector showing each group's range across the three estimates
    type: "scatter", mode: "lines", hoverinfo: "skip", showlegend: false, line: { color: t.grid, width: 6 },
    x: rows.flatMap((r) => [Math.min(...SERIES.map((s) => r[s[1]])), Math.max(...SERIES.map((s) => r[s[1]])), null]),
    y: rows.flatMap((r) => [r.group, r.group, null]),
  }];
  for (const [name, bk, qk, color, sym] of SERIES) {
    traces.push({
      type: "scatter", mode: "markers", name, showlegend: false, x: rows.map((r) => r[bk]), y,
      marker: { color, size: 13, symbol: rows.map((r) => (r[qk] <= 0.1 ? sym : `${sym}-open`)), line: { color, width: 2 } },
      customdata: rows.map((r) => [label(r.group), fmtQ(r[qk]), r[qk] <= 0.1 ? "still passes FDR" : "no longer passes FDR", fmt(r[bk])]),
      hovertemplate: `<b>%{customdata[0]}</b><br>${name}: %{customdata[3]}<br>FDR q %{customdata[1]}, %{customdata[2]}<extra></extra>`,
    });
    traces.push({ type: "scatter", mode: "markers", name, x: [null], y: [y[0]], hoverinfo: "skip",
                  marker: { color, size: 11, symbol: sym } });     // legend entry with a filled marker
  }
  const div = plotDiv(el);
  Plotly.newPlot(div, traces, baseLayout(t, {
    height: rows.length * 56 + 120, margin: { l: 10, r: 20, t: 36, b: 44 },
    xaxis: AXIS(t, { title: { text: "AI beta" }, zeroline: true, range: (() => {      // always include zero
      const v = rows.flatMap((r) => SERIES.map((s) => r[s[1]]));
      const lo = Math.min(0, ...v), hi = Math.max(0, ...v), pad = (hi - lo) * 0.08;
      return [lo - pad, hi + pad];
    })() }),
    yaxis: AXIS(t, { tickmode: "array", tickvals: y, ticktext: rows.map((r) => esc(shortLabel(r.group))), gridcolor: "rgba(0,0,0,0)",
                     tickfont: { color: t.text, size: 12 } }),
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Filled marker: the group still passes the false-discovery-rate test with those days removed. Hollow: it no longer does. Only the basket's significant groups are shown.</p>`);
}

/* ---------------------------------------------------------------- 4. basket decoupling */
function chartDecoupling(el) {
  const t = theme();
  const d = DECOUPLING;
  const last = d.dates[d.dates.length - 1];
  const preMid = d.dates[Math.floor(d.dates.indexOf(d.analysis_start) / 2)] || d.dates[0];
  const anMid = d.dates[Math.floor((d.dates.indexOf(d.analysis_start) + d.dates.length) / 2)] || last;
  const div = plotDiv(el);
  Plotly.newPlot(div, [{
    type: "scatter", mode: "lines", x: d.dates, y: d.corr, name: "63-day correlation", line: { color: t.s1, width: 2 },
    customdata: d.corr.map((c) => fmt(c).replace("+", "")),
    hovertemplate: "Window ending %{x|%b %d, %Y}<br>Correlation %{customdata}<extra></extra>",
  }], baseLayout(t, {
    showlegend: false, height: 360, margin: { l: 10, r: 20, t: 40, b: 40 },
    xaxis: AXIS(t, { type: "date", range: [d.dates[0], last] }),
    yaxis: AXIS(t, { title: { text: "Correlation of daily returns" }, range: [-0.2, 1], zeroline: true }),
    shapes: [{ type: "rect", xref: "x", yref: "paper", x0: d.analysis_start, x1: last, y0: 0, y1: 1, fillcolor: t.band, line: { width: 0 }, layer: "below" }],
    annotations: [
      { x: preMid, y: 1, yref: "paper", yanchor: "bottom", showarrow: false, font: { size: 12, color: t.text2 },
        text: `Prior year: ${d.pre_period_corr.toFixed(2)} overall` },
      { x: anMid, y: 1, yref: "paper", yanchor: "bottom", showarrow: false, font: { size: 12, color: t.text2 },
        text: `Analysis year: ${fmt(d.analysis_corr).replace("+", "")} overall, ${fmt(d.analysis_residual_corr).replace("+", "")} after controls` },
    ],
  }), CONFIG);
  el.insertAdjacentHTML("beforeend", `<p class="chart-key">Each point is the correlation of the two baskets' daily excess returns over the ${d.window_days} trading days ending that date. Shaded: the analysis year. "After controls": the correlation of the two AI factors, once market, style and rate effects are removed from each basket.</p>`);
}

const CHARTS = { ranked: chartRanked, robust: chartRobust, scenario: chartScenario, decoupling: chartDecoupling,
                 hs: chartHS, rolling: chartRolling };
