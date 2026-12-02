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


def main():
    frozen = json.loads((RESULTS / "FROZEN.json").read_text())["sha256"]["site_data.json"]
    src = RESULTS / "site_data.json"
    actual = hashlib.sha256(src.read_bytes()).hexdigest()
    if actual != frozen:
        raise SystemExit("results/site_data.json does not match results/FROZEN.json; refusing to build")
    SITE_DATA.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, SITE_DATA)
    print(f"copied frozen site data ({src.stat().st_size / 1e6:.2f} MB, sha256 {actual[:12]}) -> {SITE_DATA}")


if __name__ == "__main__":
    main()
