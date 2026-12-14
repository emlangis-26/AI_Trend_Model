"""Step 9: the static site serves the frozen data and renders every slot.

The browser test serves site/ locally and loads it in headless Chrome; it skips if
Chrome isn't installed.
"""
import functools
import hashlib
import http.server
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from aibarra.portfolios import RESULTS
from aibarra.spec import ROOT

SITE = ROOT / "site"
CHROME = next((p for p in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                           shutil.which("google-chrome") or "", shutil.which("chromium") or ""]
               if p and Path(p).exists()), None)
SLOTS = ["ranked", "robust", "scenario", "decoupling", "hs", "rolling", "robustness"]


@pytest.mark.parametrize("name", ["site_data.json", "decoupling.json"])
def test_site_data_is_the_frozen_file(name):
    frozen = json.loads((RESULTS / "FROZEN.json").read_text())["sha256"][name]
    assert hashlib.sha256((SITE / "data" / name).read_bytes()).hexdigest() == frozen


def test_layout_headline_in_robustness_findings_after_charts():
    html = (SITE / "index.html").read_text()
    rob = html.index('id="robustness"')
    assert html.index('data-bind="headline"') > rob                          # headline lives in Robustness
    assert html.index('id="chart-rolling"') < html.index('class="findings"') < rob   # findings follow the charts
    assert 'data-control="window"' not in html                               # window control moved into chart 6


HOVER_PROBE = """
(function wait() {
  if (document.body.dataset.ready !== "true") return setTimeout(wait, 200);
  setTimeout(() => {
    const out = [];
    document.querySelectorAll(".plot.js-plotly-plot").forEach((p) => {
      const slot = p.closest("[data-slot]").dataset.slot;
      const i = p.data.findIndex((t) => t.hoverinfo !== "skip" && t.x && t.x.filter((v) => v != null).length > 1);
      const pt = p.data[i].type === "heatmap" ? [0, 5] : Math.floor(p.data[i].x.length / 2);
      Plotly.Fx.hover(p, [{ curveNumber: i, pointNumber: pt }]);
      out.push(slot + "::" + [...p.querySelectorAll(".hoverlayer text")].map((e) => e.textContent).join(" | "));
    });
    const pre = document.createElement("pre"); pre.id = "hover-probe"; pre.textContent = out.join("\\n");
    document.body.appendChild(pre);
  }, 800);
})();
"""


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
def test_tooltips_show_formatted_numbers(tmp_path):
    """Hover every chart in a test copy of the site: tooltips must exist and show numbers
    with at most two decimals, never raw floats like 0.4706 or -0.16999999999999998."""
    site = tmp_path / "site"
    shutil.copytree(SITE, site)
    (site / "hover_probe.js").write_text(HOVER_PROBE)
    idx = site / "index.html"
    idx.write_text(idx.read_text().replace('<script src="assets/app.js" defer></script>',
                                           '<script src="assets/app.js" defer></script><script src="hover_probe.js" defer></script>'))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a, **k: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        d = dom(f"http://127.0.0.1:{httpd.server_address[1]}/#view=C")
    finally:
        httpd.shutdown()
    m = re.search(r'<pre id="hover-probe">(.*?)</pre>', d, re.S)
    assert m, "hover probe did not run"
    lines = dict(l.split("::", 1) for l in m.group(1).splitlines())
    assert set(lines) == set(CHARTED)
    for slot, text in lines.items():
        assert text.strip(), f"{slot}: empty tooltip"
        # betas and returns show 2 decimals and q-values 3; raw floats had 4 or more
        assert not re.search(r"\d\.\d{4,}", text), f"{slot}: unformatted number in tooltip: {text}"
        assert " pct" not in text, f"{slot}: old percentile wording: {text}"
        for num, suffix in re.findall(r"\b(\d+)(st|nd|rd|th)\b", text):
            n = int(num)
            right = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
            assert suffix == right, f"{slot}: wrong ordinal {num}{suffix}"


def test_removed_charts_are_gone():
    html = (SITE / "index.html").read_text()
    for slot in ["placebo", "stability", "rates"]:
        assert f'data-slot="{slot}"' not in html, slot


def test_findings_numbers_match_frozen_data():
    """Spot-check that the figures quoted in the page text match the frozen results."""
    s = json.loads((SITE / "data" / "site_data.json").read_text())
    ig = {v: {r["name"]: r for r in s["full"][v] if r["level"] == "industry_group"} for v in "HSC"}
    html = (SITE / "index.html").read_text() + (SITE / "assets" / "notes.js").read_text()
    checks = [
        (ig["H"]["Automobiles & Components"]["beta"], "+0.47"),
        (ig["H"]["Technology Hardware & Equipment"]["beta"], "+0.13"),
        (ig["S"]["Insurance"]["beta"], "−0.15"),
        (ig["S"]["Banks"]["beta"], "−0.12"),
        (ig["C"]["Consumer Staples Distribution & Retail"]["beta"], "−0.33"),
        (ig["C"]["Pharmaceuticals, Biotechnology & Life Sciences"]["beta"], "−0.32"),
        (ig["C"]["Insurance"]["beta"], "−0.30"),
        (ig["C"]["Technology Hardware & Equipment"]["beta"], "+0.20"),
    ]
    for value, text in checks:
        assert f"{value:+.2f}".replace("-", "−") == text, (value, text)
        assert text in html, text
    assert sum(r["significant"] for r in ig["H"].values() if r.get("significant")) == 2


def test_repo_link_is_real():
    html = (SITE / "index.html").read_text()
    assert 'href="https://github.com/"' not in html
    assert "github.com/emlangis-26/AI_Trend_Model" in html


def test_index_references_exist():
    html = (SITE / "index.html").read_text()
    for ref in re.findall(r'(?:href|src)="(assets/[^"]+)"', html):
        assert (SITE / ref).exists(), ref
    for slot in SLOTS:
        assert f'data-slot="{slot}"' in html


@pytest.fixture(scope="module")
def server():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    handler.log_message = lambda *a, **k: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/"
    httpd.shutdown()


def dom(url: str) -> str:
    out = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=10000",
                          "--dump-dom", url], capture_output=True, text=True, timeout=60)
    return out.stdout


CHARTED = ["ranked", "robust", "scenario", "decoupling", "hs", "rolling"]   # the six charts


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
@pytest.mark.parametrize("view,grouping,extra", [("H", "industry_group", ""), ("S", "sector", "&scen=net&hs=joint&window=60"),
                                                 ("C", "sector", "&pg=IG:Insurance&window=252"),
                                                 ("H", "industry_group", "&rg=IG:Banks|IG:Utilities"), ("S", "industry_group", "&rg=none")])
def test_charts_render_with_table_views(server, view, grouping, extra):
    d = dom(f"{server}#view={view}&grouping={grouping}&window=126{extra}")
    assert 'data-ready="true"' in d and "Could not" not in d
    expected = len(CHARTED) - (1 if grouping == "sector" else 0)      # chart 5 is hidden for Sectors
    assert d.count('class="plot js-plotly-plot"') == expected
    assert d.count('<details class="table-view">') == expected


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
def test_chart5_hidden_only_for_sectors(server):
    sec = dom(f"{server}#view=H&grouping=sector")
    ig = dom(f"{server}#view=H&grouping=industry_group")
    assert re.search(r'<section class="card" id="chart-hs"[^>]*\bhidden\b', sec)
    assert not re.search(r'<section class="card" id="chart-hs"[^>]*\bhidden\b', ig)


def test_no_drill_down_option():
    html = (SITE / "index.html").read_text()
    assert 'data-value="sub_industry"' not in html and "Drill-downs" not in html


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
def test_old_drill_down_link_falls_back_to_industry_groups(server):
    d = dom(f"{server}#view=C&grouping=sub_industry")
    assert 'data-ready="true"' in d and "Could not" not in d
    assert re.search(r'aria-checked="true"[^>]*>Industry groups<', d)
    assert "SUB:" not in d


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
@pytest.mark.parametrize("view,grouping", [("H", "industry_group"), ("S", "sector"), ("C", "industry_group")])
def test_page_loads_and_every_slot_renders(server, view, grouping):
    d = dom(f"{server}#view={view}&grouping={grouping}&window=126")
    assert 'data-ready="true"' in d
    assert "Could not" not in d
    assert "{Y}" not in d and "Loading results" not in d
    for slot in SLOTS:
        if grouping == "sector" and slot == "hs":
            continue                                   # hidden for Sectors: not tested at that level
        body = re.search(rf'data-slot="{slot}">(.*?)</table>', d, re.S)
        assert body and "<tr>" in body.group(1), slot
