#!/usr/bin/env python
"""Read the BDPM products table's AMM dates (corpus #28 ``bdpm_amm``) and find, per
drug, the earliest AMM date among its French products.

The ANSM products table (``CIS_bdpm.txt``, Licence Ouverte) carries, per product, the
date its AMM (autorisation de mise sur le marche) was granted. Per roster drug the pass
is pure code, no model and no judge (``extraction: "code"``), the French counterpart of
the Drugs@FDA fallback (#18):

1. every **single-active** product whose substance is the drug, joined exactly like
   #16 does (``bdpm.products_for``: the French INN, accent-folded, salt-stripped,
   stereo-aware; a combination product is another drug, a homeopathic line never
   joins);
2. each such product's AMM date, read off the table row (DD/MM/YYYY; a row without one
   gives nothing);
3. the **earliest** one.

What that earliest date CAN claim is an upper bound, not the first French approval: the
table only holds currently registered products, so the molecule may have been approved
in France earlier (Teralithe's row says 1992, Gardenal's 1989, for molecules used since
the 1950s). ``tools/sourcing/apply_bdpm_amm.py`` therefore publishes it as
``or_earlier: true`` ("<year> or earlier"), and only onto an empty approval.

The chosen product's page is written to ``data_sources/bdpm/pages_amm/<cis>.md``
(author-side, gitignored): a provenance header stamped ``fetched:`` with the table's
download date, then the row as one line, ``<denomination> | AMM <date>``. That line is
the quote. ``tools/generated_cache/bdpm_amm.json`` keeps the per-drug result (and why a
drug got none), read by ``tools/sourcing/apply_bdpm_amm.py``, the sole writer.

Usage (from the repo root)::

    python tools/fetch/fetch_bdpm_amm.py
    python tools/fetch/fetch_bdpm_amm.py --only venlafaxine,cyamemazine

Stdlib only, offline; author-side (``data_sources/`` is gitignored). Built with the
help of Mistral Vibe.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent  # repo root
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
from lib.page_file import page_path  # noqa: E402 (refuses a path-like page)
from lib import drugs_io, cache_io  # noqa: E402
from lib.corpora import bdpm  # noqa: E402
import fetch_bdpm_rcp  # noqa: E402 (_mtime_date: the table's download date)

PAGES_DIR = bdpm.BASE_DIR / "pages_amm"
CACHE_PATH = ROOT / "tools" / "generated_cache" / "bdpm_amm.json"
CORPUS = "bdpm_amm"
# A page is only as fresh as the table it was read from.
TABLES_DATE = fetch_bdpm_rcp._mtime_date(bdpm.BASE_DIR / bdpm.PRODUCTS_FILE)
_AMM_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


def amm_date(product: dict) -> tuple[int, str] | None:
    """The product's AMM date as ``(year, DD/MM/YYYY)``, or None when absent/unreadable."""
    m = _AMM_RE.match(product.get("amm") or "")
    return (int(m.group(3)), m.group(0)) if m else None


def quote_of(product: dict) -> str:
    """The page line a citation quotes: the row, denomination then AMM date."""
    return f"{product['denomination']} | AMM {product['amm']}"


def first_approval(drug: dict, products: list[dict]) -> dict:
    """The drug's earliest AMM among ``products``, or why it got none."""
    if drugs_io.is_combination(drug):
        return {"status": "combo"}
    dated = [(d, p) for p in products if (d := amm_date(p))]
    if not dated:
        return {"status": "none"}
    (year, _), product = min(dated, key=lambda dp: (dp[0][0], dp[1]["cis"]))
    return {"status": "found", "cis": product["cis"], "year": year,
            "date": product["amm"], "quote": quote_of(product)}


def page_text(product: dict) -> str:
    head = bdpm.page_header(product["denomination"], product["cis"], fetched=TABLES_DATE,
                            copied_from=f"BDPM products table ({bdpm.PRODUCTS_FILE})",
                            licence=bdpm.LICENCE)
    return "\n".join(head + ["", quote_of(product), ""])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated drug ids to scope the run to")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",") if d.strip()} if args.only else None

    products = bdpm.load_products(bdpm.read_table(bdpm.BASE_DIR / bdpm.PRODUCTS_FILE))
    compo = bdpm.load_compo(bdpm.read_table(bdpm.BASE_DIR / bdpm.COMPO_FILE))
    titles = bdpm.fr_titles()

    cache: dict[str, dict] = {}
    counts: dict[str, int] = {}
    drugs = [d for d in drugs_io.load_drugs() if not only or d["id"] in only]
    for i, drug in enumerate(drugs, 1):
        did = drug["id"]
        keys = bdpm.drug_keys(drug, titles)
        found = bdpm.products_for(drug, keys, products, compo)
        rec = first_approval(drug, found)
        cache[did] = rec
        counts[rec["status"]] = counts.get(rec["status"], 0) + 1
        if rec["status"] == "found":
            path = page_path(PAGES_DIR, rec["cis"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(page_text(products[rec["cis"]]), encoding="utf-8")
        print(f"[{i}/{len(drugs)}] {did}: {rec['status']}"
              + (f" {rec['date']} ({rec['cis']})" if rec["status"] == "found" else ""))
    cache_io.write(str(CACHE_PATH), cache)
    print("[ok] " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
          + f" -> {CACHE_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
