"""Copy the frozen site data into the static site, refusing if it no longer matches the freeze.

Run:  python -m aibarra.site_build
"""
from __future__ import annotations

import hashlib
import json
import shutil

from aibarra.portfolios import RESULTS
from aibarra.spec import ROOT

SITE_DATA = ROOT / "site" / "data" / "site_data.json"
FILES = ["site_data.json", "decoupling.json"]      # results files the site reads


def main():
    frozen = json.loads((RESULTS / "FROZEN.json").read_text())["sha256"]
    SITE_DATA.parent.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        src = RESULTS / name
        actual = hashlib.sha256(src.read_bytes()).hexdigest()
        if actual != frozen.get(name):
            raise SystemExit(f"results/{name} does not match results/FROZEN.json; refusing to build")
        shutil.copyfile(src, SITE_DATA.parent / name)
        print(f"copied frozen {name} ({src.stat().st_size / 1e6:.2f} MB, sha256 {actual[:12]})")


if __name__ == "__main__":
    main()
