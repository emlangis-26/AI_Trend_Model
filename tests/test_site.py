"""Day 9: the static site serves the frozen data and renders every slot.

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
SLOTS = ["ranked", "placebo", "scenario", "hs", "rolling", "stability", "rates", "robustness"]


def test_site_data_is_the_frozen_file():
    frozen = json.loads((RESULTS / "FROZEN.json").read_text())["sha256"]["site_data.json"]
    assert hashlib.sha256((SITE / "data" / "site_data.json").read_bytes()).hexdigest() == frozen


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


CHARTED = ["ranked", "placebo", "scenario", "hs", "rolling", "stability", "rates"]   # all seven charts (Days 10-11)


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
@pytest.mark.parametrize("view,grouping,extra", [("H", "industry_group", ""), ("S", "sector", "&scen=net&hs=joint&window=60"),
                                                 ("C", "sub_industry", "&pg=IG:Insurance&window=252"),
                                                 ("H", "industry_group", "&rg=IG:Banks|IG:Utilities"), ("S", "industry_group", "&rg=none")])
def test_charts_render_with_table_views(server, view, grouping, extra):
    d = dom(f"{server}#view={view}&grouping={grouping}&window=126{extra}")
    assert 'data-ready="true"' in d and "Could not" not in d
    assert d.count('class="plot js-plotly-plot"') == len(CHARTED)
    assert d.count('<details class="table-view">') == len(CHARTED)


@pytest.mark.skipif(CHROME is None, reason="Chrome not installed")
@pytest.mark.parametrize("view,grouping", [("H", "industry_group"), ("S", "sector"), ("C", "sub_industry")])
def test_page_loads_and_every_slot_renders(server, view, grouping):
    d = dom(f"{server}#view={view}&grouping={grouping}&window=126")
    assert 'data-ready="true"' in d
    assert "Could not" not in d
    assert "{Y}" not in d and "Loading results" not in d
    for slot in SLOTS:
        body = re.search(rf'data-slot="{slot}">(.*?)</table>', d, re.S)
        assert body and "<tr>" in body.group(1), slot
