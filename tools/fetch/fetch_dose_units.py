#!/usr/bin/env python
"""The dose units a drug's French products offer: corpus #27 (``bdpm_compo``), kind ``drug_dose_units``.

What can a patient actually take one of? A 37.5 mg venlafaxine capsule, half of a scored
25 mg cyamemazine tablet, one 1 mg drop of Tercian. The taper planner (``public/taper.html``)
builds every reachable daily amount out of these, so each is a sourced node.

Joins three things already on disk, all from ANSM's public drug database (Licence Ouverte):

* ``CIS_bdpm.txt``: each product's pharmaceutical form ("comprimé pelliculé sécable"),
  route and marketing status;
* ``CIS_COMPO_bdpm.txt``: its composition, one line per substance with the strength and
  what it is per ("37,5 mg" per "une gélule", "4,0000 g" per "100 ml");
* the product's RCP (``fetch_bdpm_rcp.copies``: the local download or justelesRCP's
  re-scrape, freshest wins), for the two facts the tables lack: the size of one drop
  ("5 gouttes correspondent à 5 mg de cyamémazine") and whether a score line really
  splits a tablet into equal doses.

Only marketed, single-active, oral products (``bdpm_units.is_oral``) of a roster drug count;
a liquid other than a drop solution is skipped (its dose is a measured volume, not a unit).
One node per (unit, release, amount, parts) aggregated over the products offering it, each
cited by its composition line and, when the RCP supplied the drop size or the split, by
that sentence. Every quote is a code read (``extraction: "code"``): a table cell copied,
or an RCP sentence whose number a strict pattern read and a plausibility guard checked
(``bdpm_units.DROPS_PER_ML``), so no judge.

Writes ``data_sources/bdpm/pages_compo/<cis>.md`` (header, form line, composition lines,
then the RCP sentences the pass read) and ``tools/generated_cache/bdpm_dose_units.json``.

Usage (repo root)::

    python tools/fetch/fetch_dose_units.py
    python tools/fetch/fetch_dose_units.py --only venlafaxine,cyamemazine

Stdlib only, offline; author-side (``data_sources/`` is gitignored). Built with the help
of Claude Code.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent  # repo root
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
from lib.page_file import page_path  # noqa: E402 (refuses a path-like page)
from lib import drugs_io, cache_io  # noqa: E402
from lib.corpora import bdpm, bdpm_units as U  # noqa: E402
import fetch_bdpm_rcp  # noqa: E402 (copies / freshest / load_manifest: the RCP on disk)

PAGES_DIR = bdpm.BASE_DIR / "pages_compo"
CACHE_PATH = ROOT / "tools" / "generated_cache" / "bdpm_dose_units.json"
CORPUS = "bdpm_compo"
# Cite at most this many products per node (princeps-first order): a 37.5 mg tablet
# sold by thirty generics needs one quote to be true, not thirty.
MAX_CITED = 3
# RCP lines worth keeping on the page: the drop size and the score line's verdict.
# A page with no RCP behind it is dated by the composition table it was read from.
TABLES_DATE = fetch_bdpm_rcp._mtime_date(bdpm.BASE_DIR / bdpm.COMPO_FILE)
_RELEVANT = re.compile(r"goutte|sécab|cassure|doses?\s+égales|divis", re.IGNORECASE)


def form_quote(product: dict) -> str:
    return f"Forme pharmaceutique: {product['form']}"


def rcp_lines(cis: str, manifest: dict) -> tuple[list[str], dict | None]:
    """The RCP's relevant lines and the copy they came from (None: no RCP on disk)."""
    copy = fetch_bdpm_rcp.freshest(fetch_bdpm_rcp.copies(cis, fetch_bdpm_rcp.JUSTELESRCP, manifest))
    if copy is None:
        return [], None
    return [ln for ln in bdpm.html_lines(copy["html"]) if _RELEVANT.search(ln)], copy


def page_text(product: dict, lines: list[dict], rcp: list[str], copy: dict | None) -> str:
    head = [f"# {product['denomination']}", f"cis: {product['cis']}",
            f"source: {bdpm.RCP_URL.format(cis=product['cis'])}",
            f"fetched: {copy['fetched'] if copy else TABLES_DATE}",
            f"copied_from: {copy['copied_from'] if copy else 'BDPM tables only'}",
            "licence: Licence Ouverte / Open Licence (Etalab)", "",
            form_quote(product), *(U.compo_quote(ln) for ln in lines)]
    return "\n".join(head + ([ "", "## RCP", *rcp] if rcp else []) + [""])


def source(cis: str, quote: str) -> dict:
    return {"corpus": CORPUS, "page": cis, "quote": quote, "extraction": "code",
            "provenance": "verified"}


def unit_of(drug: dict, keys: set[str], product: dict, lines: list[dict],
            manifest: dict) -> tuple[dict, str] | tuple[None, str]:
    """One product's ``(unit, page text)`` or ``(None, why skipped)``."""
    ln = U.strength_line(lines)
    if ln is None:
        return None, "no readable strength"
    per = U.per_of(product["form"], ln["reference"])
    if per is None:
        return None, f"not a unit form ({product['form']!r} per {ln['reference']!r})"
    rcp, copy = rcp_lines(product["cis"], manifest) if per in ("drop", "tablet") else ([], None)
    cis, mg = product["cis"], U.amount_mg(ln["strength"])
    sources = [source(cis, U.compo_quote(ln))]
    if per == "drop":
        names = keys | {bdpm.molecule_key(x["name"])[0] for x in lines}
        found = U.drop_size(rcp, names, mg / U.volume_ml(ln["reference"]))
        if not found:
            return None, "drop size not stated (or implausible)"
        mg, sentence = found
        sources.append(source(cis, sentence))
        parts = 1
    else:
        parts, why = U.parts_of(product["form"], rcp) if per == "tablet" else (1, None)
        if why or parts > 1:
            sources.append(source(cis, why or form_quote(product)))
    unit = {"per": per, "release": U.release_of(product), "amount": mg, "unit": "mg",
            "parts": parts, "cis": cis, "name": product["denomination"], "sources": sources}
    return unit, page_text(product, lines, rcp, copy)


def merge(units: list[dict]) -> list[dict]:
    """Per-product units -> one node per (per, release, amount, parts)."""
    nodes: dict[tuple, dict] = {}
    for u in units:
        key = (u["per"], u["release"], u["amount"], u["parts"])
        node = nodes.setdefault(key, {"per": u["per"], "release": u["release"],
                                      "amount": u["amount"], "unit": u["unit"],
                                      "parts": u["parts"], "products": [], "sources": []})
        node["products"].append({"cis": u["cis"], "name": u["name"]})
        if len({s["page"] for s in node["sources"]}) < MAX_CITED:
            node["sources"] += u["sources"]
    return sorted(nodes.values(), key=lambda n: (n["per"], n["release"], n["amount"], n["parts"]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated drug ids")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",")} if args.only else None
    products = bdpm.load_products(bdpm.read_table(bdpm.BASE_DIR / bdpm.PRODUCTS_FILE))
    compo = bdpm.load_compo(bdpm.read_table(bdpm.BASE_DIR / bdpm.COMPO_FILE))
    titles, manifest = bdpm.fr_titles(), fetch_bdpm_rcp.load_manifest(fetch_bdpm_rcp.JUSTELESRCP)
    prior = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}
    out, skipped = dict(prior.get("drugs") or {}), dict(prior.get("skipped") or {})
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    for drug in drugs_io.load_drugs():
        did = drug["id"]
        if (only and did not in only) or drugs_io.is_combination(drug):
            continue
        keys = bdpm.drug_keys(drug, titles)
        found = [p for p in bdpm.products_for(drug, keys, products, compo)
                 if p["marketed"] and "active" in p["status"].lower() and U.is_oral(p)]
        order = {p["cis"]: i for i, (p, _) in enumerate(bdpm.rank(found, keys))}
        found.sort(key=lambda p: (order.get(p["cis"], len(order)), p["cis"]))
        units, why = [], {}
        for p in found:
            unit, text = unit_of(drug, keys, p, compo[p["cis"]], manifest)
            if unit is None:
                why[p["cis"]] = text
                continue
            page_path(PAGES_DIR, p["cis"]).write_text(text, encoding="utf-8")
            units.append(unit)
        out.pop(did, None)
        skipped.pop(did, None)
        if units:
            out[did] = merge(units)
        else:
            skipped[did] = (f"{len(found)} marketed oral product(s), none a unit: "
                            + "; ".join(sorted(set(why.values()))[:3])) if found else "no marketed oral product"
    cache_io.write(CACHE_PATH, {"drugs": dict(sorted(out.items())),
                                "skipped": dict(sorted(skipped.items()))})
    print(f"{len(out)} drug(s) with dose units, {len(skipped)} skipped -> {CACHE_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
