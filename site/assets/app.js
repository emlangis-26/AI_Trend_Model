/* Who moves with AI? Static site: loads the frozen results and wires the controls.
   Step 9: state, data loading, controls and data-driven previews per chart slot.
   Steps 10-11 replace each preview with its chart (same render(slot, state) entry points). */
"use strict";

const DATA_URL = "data/site_data.json";
// Sub-industry drill-downs are in the data but not shown: untested and too small to support findings.
const PREFIX = { sector: "SEC:", industry_group: "IG:" };
const DEFAULT_STATE = { view: "H", grouping: "industry_group", window: "126", scen: "raw", hs: "separate", rg: "" };
const DECOUPLING_URL = "data/decoupling.json";
let DECOUPLING = null;
const REPO_URL = "https://github.com/emlangis-26/AI_Trend_Model";
const VALID = { view: ["H", "S", "C"], grouping: ["sector", "industry_group"], window: ["60", "126", "252"],
                scen: ["raw", "net"], hs: ["separate", "joint"] };

let DATA = null;
const state = { ...DEFAULT_STATE };

/* ---------------------------------------------------------------- helpers */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (x, d = 2) => {
  if (x == null || Number.isNaN(x)) return "–";
  const r = Number(x.toFixed(d));                     // round first so −0.001 prints as 0.00, not −0.00
  return r === 0 ? (0).toFixed(d) : (r > 0 ? "+" : "−") + Math.abs(r).toFixed(d);
};
const fmtQ = (q) => (q == null ? "–" : q < 0.001 ? "<0.001" : q.toFixed(3));
const signClass = (x) => (x > 0 ? "pos" : x < 0 ? "neg" : "");

function label(group) {
  return group.split(/:(.*)/s)[1];
}
function rowsFor(view, grouping) {
  return DATA.full[view].filter((r) => r.level === grouping);
}
// one display name per basket, used everywhere on the page
const VIEW_NAMES = { H: "Hyperscalers", S: "Semis", C: "Combined" };
function viewName(v) { return VIEW_NAMES[v] || DATA.meta.views[v].name; }

/* ---------------------------------------------------------------- state <-> URL */
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  for (const k of Object.keys(VALID)) {
    const v = p.get(k);
    if (v && VALID[k].includes(v)) state[k] = v;
  }
  const rg = p.get("rg");
  if (rg && /^((IG|SEC):[^|]+)(\|(IG|SEC):[^|]+){0,2}$|^none$/.test(rg)) state.rg = rg;
}
function writeHash() {
  const p = new URLSearchParams(state);
  history.replaceState(null, "", "#" + p.toString());
}

/* ---------------------------------------------------------------- controls */
function syncControls() {
  for (const b of $$(".control button")) {
    b.setAttribute("aria-checked", String(state[b.dataset.control] === b.dataset.value));
    b.tabIndex = state[b.dataset.control] === b.dataset.value ? 0 : -1;
  }
}
function bindControls() {
  for (const b of $$(".control button")) {
    b.addEventListener("click", () => setState(b.dataset.control, b.dataset.value));
    b.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
      const group = $$(`.control button[data-control="${b.dataset.control}"]`);
      const i = group.indexOf(b) + (e.key === "ArrowRight" ? 1 : -1);
      const next = group[(i + group.length) % group.length];
      setState(next.dataset.control, next.dataset.value);
      next.focus();
    });
  }
  for (const card of $$(".card[data-responds]")) {
    const chips = card.dataset.responds.split(" ").map((c) => `<span>${esc({ view: "Measure against", grouping: "Break the market into", window: "window" }[c])}</span>`).join("");
    $("header", card).insertAdjacentHTML("beforeend", `<p class="responds">Responds to:${chips}</p>`);
  }
}
function setState(key, value) {
  if (state[key] === value) return;
  state[key] = value;
  if (key === "grouping") state.rg = "";             // rolling picks belong to one grouping level
  syncControls();
  writeHash();
  renderAll();
}

/* ---------------------------------------------------------------- header */
function renderHeader() {
  const m = DATA.meta;
  const [a0, a1] = m.analysis_period;
  $$('[data-bind="period"]').forEach((el) => (el.textContent = `Analysis period ${a0} to ${a1}`));
  $('[data-bind="headline"]').textContent = m.headline_sentence;
  $$('[data-bind="repo"]').forEach((el) => (el.href = REPO_URL));
  $("#tiles").innerHTML = ["H", "S", "C"].map((v) => {
    const s = DATA.robustness_summary[v];
    const robust = s.survive_drop_days_and_earnings.length;
    return `<div class="tile">
      <div class="tile-label">${esc(viewName(v))}</div>
      <div class="tile-tickers">${esc(m.views[v].tickers.join(" · "))}</div>
      <div class="tile-value">${m.views[v].significant} <small>of ${m.views[v].family_size} groups significant</small></div>
      <div class="tile-note">${robust} also hold on ordinary days (without the biggest AI days and earnings days)</div>
    </div>`;
  }).join("");
}

/* ---------------------------------------------------------------- slot previews (Step 9) */
const SLOTS = {
  ranked(el) {
    const rows = rowsFor(state.view, state.grouping).slice().sort((a, b) => b.beta - a.beta);
    el.innerHTML = note(`${rows.length} groups · ${viewName(state.view)}`) + table(
      ["Group", "AI beta", "95% interval", "q (FDR)", "Placebo 5–95%", ""],
      rows.map((r) => [
        esc(label(r.group)),
        num(fmt(r.beta), signClass(r.beta)),
        num(`${fmt(r.beta - 1.96 * r.se)} to ${fmt(r.beta + 1.96 * r.se)}`),
        num(fmtQ(r.q_bh)),
        num(r.placebo_p05 != null ? `${fmt(r.placebo_p05)} to ${fmt(r.placebo_p95)}` : "–"),
        tags(r),
      ]));
  },
  robust(el) {
    const rows = robustRows(state.view);
    const cell = (b, q) => num(`${fmt(b)}${q <= 0.1 ? " ✓" : ""}`, signClass(b));
    el.innerHTML = note("✓ = still passes the false-discovery-rate test (q ≤ 0.10)") + table(
      ["Group", "All days", "Without 5 biggest AI days", "Without earnings days"],
      rows.map((r) => [esc(label(r.group)), cell(r.beta_AI, r.q_bh),
        cell(r.drop_top5_abs_ai_days_beta, r.drop_top5_abs_ai_days_q), cell(r.exclude_earnings_days_beta, r.exclude_earnings_days_q)]));
  },
  decoupling(el) {
    const d = DECOUPLING;
    const pick = d.dates.map((x, i) => [x, d.corr[i]]).filter((_, i) => i % 21 === 0 || i === d.dates.length - 1);
    const r2 = (x) => fmt(x).replace("+", "");
    el.innerHTML = note(`63-day rolling correlation, sampled about monthly. Full prior year ${r2(d.pre_period_corr)}; analysis year ${r2(d.analysis_corr)}; analysis year after controls ${r2(d.analysis_residual_corr)}.`) + table(
      ["Window ending", "Correlation"], pick.map(([x, c]) => [esc(x), num(r2(c))]));
  },
  scenario(el) {
    const sc = DATA.scenario[state.view];
    const groups = Object.entries(sc.groups).filter(([g]) => g.startsWith("SEC:"));   // sectors only, for readability
    el.innerHTML = note(`${sc.days.length} days · ${sc.days.filter((d) => d.basket_earnings.length).length} are basket earnings reaction days`) + table(
      ["Group", "Avg on 10 up days", "net", "Avg on 10 down days", "net"],
      groups.map(([g, v]) => [esc(label(g)), num(pct(v.avg_up_raw), signClass(v.avg_up_raw)), num(pct(v.avg_up_net)), num(pct(v.avg_down_raw), signClass(v.avg_down_raw)), num(pct(v.avg_down_net))]));
  },
  hs(el) {
    const h = rowsFor("H", state.grouping), s = rowsFor("S", state.grouping);
    el.innerHTML = note(`${h.length} groups · joint model available for ${DATA.joint_h_s.length} groups`) + table(
      ["Group", "Hyperscaler beta", "Semis beta"],
      h.map((r) => { const t = s.find((x) => x.group === r.group); return [esc(label(r.group)), num(fmt(r.beta), signClass(r.beta)), num(fmt(t && t.beta), signClass(t && t.beta))]; }));
  },
  rolling(el) {
    const series = DATA.rolling.series[state.view][state.window];
    const pre = PREFIX[state.grouping];
    const n = DATA.rolling.dates.length;
    const groups = Object.keys(series).filter((g) => g.startsWith(pre));
    el.innerHTML = note(`${groups.length} series × ${n} window end dates (${DATA.rolling.dates[0]} to ${DATA.rolling.dates[n - 1]}), ${state.window}-day window`) + table(
      ["Group", "First window", "Latest window", "Share of windows positive"],
      groups.map((g) => { const b = series[g].beta; const pos = b.filter((x) => x > 0).length / b.length; return [esc(label(g)), num(fmt(b[0])), num(fmt(b[n - 1]), signClass(b[n - 1])), num(Math.round(pos * 100) + "%")]; }));
  },
  robustness(el) {
    const v = state.view;
    const sig = DATA.full[v].filter((r) => r.significant);
    const checks = sig.length ? Object.keys(sig[0].robustness) : [];
    const LABELS = {
      drop_top5_abs_ai_days: "Ordinary days: without the 5 biggest AI-factor days",
      exclude_earnings_days: "Ordinary days: without the basket's earnings days",
      cap_weighted_basket: "Cap-weighted basket",
      equal_weighted_basket: "Equal-weighted basket",
      ff_market: "Fama-French market instead of ex-basket market",
      joint_h_s: "Joint hyperscaler + semis model",
      placebo_growth_matched: "Growth-matched placebo (added after the freeze)",
      fdr_by: "Stricter FDR (Benjamini-Yekutieli)",
      placebo_aapl_tsla_pool: "Placebo pool with Apple and Tesla",
      raw_corr_sign_agrees: "Raw correlation has the same sign",
      significant_in_prior_year: "Also significant in the prior year",
    };
    const cell = (c, x) => (x == null ? (c === "placebo_growth_matched" ? "too few draws" : "–") : x ? "✓ holds" : "✗ doesn't hold");
    el.innerHTML = `<p>${esc(viewName(v))}: ${sig.length} significant group${sig.length === 1 ? "" : "s"}. A link holds under a check if it keeps its sign and still passes the false-discovery-rate test; for the placebo checks, if it stays outside the placebo range. The two "ordinary days" rows ask whether a link also shows up without the biggest AI days or earnings days; "doesn't hold" there means the link is concentrated in those days. "Too few draws": fewer than 100 placebo baskets without the group's own members, so no decision.</p>` +
      (sig.length ? table(["Check", ...sig.map((r) => esc(label(r.group)))],
        checks.map((c) => [esc(LABELS[c] || c.replace(/_/g, " ")), ...sig.map((r) => num(cell(c, r.robustness[c])))])) : "");
  },
};

function note(s) { return `<p class="preview-note">${esc(s)}</p>`; }
function num(s, cls = "") { return { html: esc(s), cls: `num ${cls}`.trim() }; }
function pct(x) { return x == null ? "–" : fmt(x * 100, 2) + "%"; }
function tags(r) {
  const t = [];
  if (r.significant) t.push('<span class="tag sig">significant</span>');
  if (r.flagged) t.push('<span class="tag">flagged</span>');
  if (r.single_stock_dominated) t.push(`<span class="tag">${esc(r.top_name)} ${Math.round(r.top_weight * 100)}%</span>`);
  return { html: t.join(""), cls: "" };
}
function table(head, rows) {
  const th = head.map((h, i) => `<th scope="col"${i ? ' class="num"' : ""}>${h}</th>`).join("");
  const tr = rows.map((cells) => "<tr>" + cells.map((c) => typeof c === "string"
    ? `<td>${c}</td>` : `<td class="${c.cls}">${c.html}</td>`).join("") + "</tr>").join("");
  return `<div class="table-wrap"><table class="data"><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table></div>`;
}

// Charts whose comparison isn't tested at the sector level are hidden for Sectors.
const HIDDEN_FOR_SECTORS = ["hs"];

function renderAll() {
  const plotly = typeof Plotly !== "undefined" && typeof CHARTS !== "undefined";
  for (const el of $$("[data-slot]")) {
    const slot = el.dataset.slot;
    try {
      if (plotly) $$(".plot", el).forEach((d) => Plotly.purge(d));
      el.innerHTML = "";
      const card = el.closest(".card");
      const hide = state.grouping === "sector" && HIDDEN_FOR_SECTORS.includes(slot);
      if (card) card.hidden = hide;
      if (hide) continue;
      const text = typeof noteFor === "function" ? noteFor(slot, state.view, state) : "";
      if (text) {
        // notes quote industry-group figures; only charts that follow the Grouping control can disagree
        const followsGrouping = ["ranked", "hs", "rolling"].includes(slot);
        const off = followsGrouping && state.grouping !== "industry_group"
          ? ` <span class="takeaway-level">These figures are at the industry-group level; set "Break the market into" to Industry groups to match.</span>`
          : "";
        el.insertAdjacentHTML("beforeend", `<div class="takeaway"><span class="takeaway-label">What it shows</span> ${esc(text)}${off}</div>`);
      }
      if (plotly && CHARTS[slot]) {
        CHARTS[slot](el, state);
        const plot = $(".plot", el);
        if (plot) {
          const title = $("h2", el.closest(".card"))?.textContent || "Chart";
          plot.setAttribute("role", "img");
          plot.setAttribute("aria-label", `${title} ${viewName(state.view)}. ${text || ""} Exact values are in the data table below the chart.`.trim());
        }
        // the same numbers as a table, for screen readers and anyone who wants exact values
        const tmp = document.createElement("div");
        SLOTS[slot](tmp);
        el.insertAdjacentHTML("beforeend", `<details class="table-view"><summary>Show data table</summary>${tmp.innerHTML}</details>`);
      } else {
        SLOTS[slot](el);
      }
    } catch (err) {
      el.innerHTML = `<p class="error">Could not render: ${esc(err.message)}</p>`;
      console.error(err);
    }
  }
  markScrollable();
  document.body.dataset.ready = "true";
}
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => DATA && renderAll());

/* Tables wider than the screen scroll sideways; flag them so a hint shows above. */
function markScrollable() {
  for (const w of $$(".table-wrap")) w.classList.toggle("scrolls", w.clientWidth > 0 && w.scrollWidth > w.clientWidth + 2);
}
let resizeTimer;
addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(markScrollable, 150); });
document.addEventListener("toggle", markScrollable, true);    // data tables inside <details> measure only once open

/* ---------------------------------------------------------------- boot */
/* A link to a chart that's hidden for Sectors switches to industry groups, then scrolls to it. */
document.addEventListener("click", (e) => {
  const a = e.target.closest('a[href^="#chart-"]');
  const target = a && document.querySelector(a.getAttribute("href"));
  if (!target || !target.hidden) return;
  e.preventDefault();
  setState("grouping", "industry_group");
  requestAnimationFrame(() => target.scrollIntoView({ behavior: "smooth" }));
});

async function boot() {
  readHash();
  syncControls();
  bindControls();
  try {
    const [res, dres] = await Promise.all([fetch(DATA_URL), fetch(DECOUPLING_URL)]);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    if (!dres.ok) throw new Error(`HTTP ${dres.status} (decoupling)`);
    [DATA, DECOUPLING] = await Promise.all([res.json(), dres.json()]);
  } catch (err) {
    $('[data-bind="headline"]').innerHTML = `<span class="error">Could not load results (${esc(err.message)}).</span>`;
    return;
  }
  renderHeader();
  renderAll();
  writeHash();
}
boot();
