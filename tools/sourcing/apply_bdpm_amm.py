#!/usr/bin/env python
"""Apply BDPM first French approvals (corpus #28 ``bdpm_amm``), quote-gated.

Second half of ``tools/fetch/fetch_bdpm_amm.py``, which wrote, per drug, the earliest
AMM date among its single-active French products into
``tools/generated_cache/bdpm_amm.json``. No model sits in between (the row is
code-copied from the products table, ``extraction: "code"``), so no
``recheck_quotes.py`` run follows.

Fallback, and an upper bound, never a point value: the BDPM table knows France alone
and only lists currently registered products, so its year says the molecule held a
French AMM BY that date, not that its first French approval was that year
(``first_approval = {year, country: "fr", agency: "ansm", national: true,
or_earlier: true}``, worded "<year> or earlier"). It is written onto a drug that has no
first approval at all, or whose one is already this corpus's (a refresh); a bound never
displaces another source's claim, so a drug with an approval from anywhere else is left
untouched. ``apply_drugsfda.py`` and ``apply_drug_history.py`` keep such a bound unless
their own pick is dated strictly earlier (``history.earliest_wins``), so the appliers
agree whatever order they run in.

Gates, re-derived from the cache and the stored page, never trusted: the record is
``found``, the year sits in the quote, the quote is verbatim on its page.

    python tools/sourcing/apply_bdpm_amm.py --dry-run
    python tools/sourcing/apply_bdpm_amm.py

Built with the help of Mistral Vibe.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
from lib import drugs_io  # noqa: E402
from pipeline.gate import PageGate  # noqa: E402 (the applier's page gate)
import fetch_bdpm_amm as amm  # noqa: E402

CORPUS = "bdpm_amm"


def owned(drug: dict) -> bool:
    """Whether the drug's first approval is empty or this corpus's own."""
    if not drug.get("first_approval"):
        return True
    return any(s.get("corpus") == CORPUS for s in drug.get("first_approval_sources") or [])


def gate(rec: dict, pages: PageGate) -> tuple[dict | None, str]:
    """``({first_approval, first_approval_sources}, "")`` or ``(None, why)``."""
    if rec.get("status") != "found":
        return None, rec.get("status") or "no record"
    quote, year = rec["quote"], rec["year"]
    if str(year) not in quote:
        return None, f"year {year} not in the quote"
    if not pages.on_page(CORPUS, rec["cis"], quote):
        return None, f"quote not on {CORPUS}/{rec['cis']}"
    return {"first_approval": {"year": year, "country": "fr", "agency": "ansm",
                               "national": True, "or_earlier": True},
            "first_approval_sources": [{"corpus": CORPUS, "page": rec["cis"],
                                        "quote": quote, "provenance": "verified",
                                        "extraction": "code"}]}, ""


def apply(cache: dict, drugs: list[dict], pages: PageGate):
    """Mutate ``drugs``; return (filled ids, cleared ids, skipped-as-foreign lines).

    Fill-only: a bound never displaces another source's claim, so a drug whose approval
    comes from anywhere else is left untouched (listed in the third return).
    """
    filled, cleared, skipped = [], [], []
    for drug in drugs:
        rec = cache.get(drug["id"]) or {}
        if not owned(drug):
            skipped.append(f"{drug['id']}: keeps its {drug['first_approval']['year']} "
                           f"{drug['first_approval'].get('country') or ''} approval")
            continue
        got, _ = gate(rec, pages)
        had = bool(drug.get("first_approval"))
        if got is None:
            if had:
                drug.pop("first_approval")
                drug.pop("first_approval_sources", None)
                cleared.append(drug["id"])
            continue
        drug.update(got)
        filled.append(drug["id"])
    return filled, cleared, skipped


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if not amm.PAGES_DIR.is_dir():
        print("[error] data_sources/bdpm/pages_amm absent: run fetch_bdpm_amm.py first.",
              file=sys.stderr)
        return 1
    cache = json.loads(amm.CACHE_PATH.read_text("utf-8"))
    drugs = drugs_io.load_drugs()
    before = sum(1 for d in drugs if d.get("first_approval"))
    filled, cleared, skipped = apply(cache, drugs, PageGate({CORPUS: amm.PAGES_DIR}))
    after = sum(1 for d in drugs if d.get("first_approval"))
    tag = "[dry-run] " if args.dry_run else ""
    print(f"{tag}first approvals {before} -> {after}: {len(filled)} from BDPM AMM "
          f"(upper bounds), {len(cleared)} cleared, {len(skipped)} left untouched "
          f"(a bound never displaces another source's claim)")
    if not args.dry_run:
        drugs_io.save_drugs(drugs)
        print(f"wrote {drugs_io.DRUGS_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
