#!/usr/bin/env python
"""Merge the GtoPdb interaction proposals (corpus #11 ``gtopdb_ki``) into
``tools/data/drugs_data.jsonl``.

Reads ``tools/generated_cache/gtopdb_ki.json`` (written by
``tools/fetch/fetch_gtopdb_ki.py``) and fills the two gaps PDSP structurally leaves,
under the same guarantees as every other applier here:

* **confirm-only** - only bindings the drug already has are touched; a target GtoPdb
  knows and we do not model is never added.
* **PDSP first** - a Ki is written only onto a binding that has none. An existing
  measured affinity (PDSP #5 or the Wikipedia fallback #9) is never overwritten.
* **direction only where there is none** - an ``affinity_only`` binding (a measured
  Ki, no known direction) gains the curated ``action``; a binding that already states
  one keeps it, so a Stahl-sourced direction always wins. Where the two disagree the
  conflict is reported, not silently resolved.
* **the stated direction cited where nothing else cites it** - when GtoPdb states the
  very direction we already state and the binding carries no source at all, its row is
  recorded as that claim's citation. A Ki only ever backed the *affinity*, so such a
  binding otherwise read NOSOURCE beside a corpus spelling it out. Never an overwrite:
  a binding that already cites something is left untouched.
* **re-gated** - each quote is re-confirmed verbatim on
  ``data_sources/gtopdb/pages_ki/<slug>.md`` through ``lib.quote_match.normalize_for_match``,
  so a stale cache cannot smuggle an unsourced claim through.
* **idempotent, sole writer** - its own prior writes (recognised by the
  ``provisional_action`` / ``confirmed_action`` markers, see ``strip_previous``) are
  rebuilt from scratch each run, leaving a hand-authored ``gtopdb_ki`` citation
  untouched.

Both markers exist purely for that rollback: ``generate_data.py`` emits neither, so
such a binding behaves like any other in the panel and the 3D animation (its
``sources`` already name the corpus, which is what a reader weighs it by).

Run from the repo root, then regenerate + check::

    python tools/fetch/fetch_gtopdb_ki.py
    python tools/sourcing/apply_gtopdb_ki.py
    python tools/generate_data.py && python tools/check_data.py

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent    # tools/ (script lives in tools/sourcing/)
REPO = TOOLS.parent
PAGES = REPO / "data_sources" / "gtopdb" / "pages_ki"
CACHE = TOOLS / "generated_cache" / "gtopdb_ki.json"

sys.path.insert(0, str(TOOLS))
from pipeline.gate import PageGate                # noqa: E402  (the one applier quote gate)
from lib import drugs_io                                   # noqa: E402

CORPUS = "gtopdb_ki"

# Two directions that differ in *precision*, not in what the drug does to the target:
# an inverse agonist is an antagonist with constitutive-activity detail, a partial
# agonist is an agonist with efficacy detail, a channel blocker of an ionotropic
# receptor is an antagonist. Reported separately from a real disagreement.
COMPATIBLE = [
    {"antagonist", "inverse_agonist"},
    {"antagonist", "blocker"},
    {"agonist", "partial_agonist"},
    {"releaser", "reuptake_inhibitor"},
    {"modulator", "blocker"},
]


def _drop_our_source(binding: dict) -> None:
    """Remove the single ``gtopdb_ki`` source this script last appended."""
    sources = binding.get("sources", [])
    for i in range(len(sources) - 1, -1, -1):
        if sources[i].get("corpus") == CORPUS:
            sources.pop(i)
            break
    if not sources:
        binding.pop("sources", None)


def strip_previous(binding: dict) -> None:
    """Undo this script's own prior write, so a re-run rebuilds rather than stacks.

    Only *our* write. The corpus alone cannot identify it: a binding that already
    states its direction may cite ``gtopdb_ki`` by hand (furosemide's GABA-A alpha6
    NAM does), so dropping every ``gtopdb_ki`` source would silently delete a
    hand-authored one on each run. Two flags are the reliable markers, set on exactly
    the bindings we wrote to: ``provisional_action`` (the direction itself came from
    here) and ``confirmed_action`` (the direction was already ours and GtoPdb's row
    was appended as its citation).
    """
    if (binding.get("ki") or {}).get("source", {}).get("corpus") == CORPUS:
        binding.pop("ki")
    if binding.pop("provisional_action", None):
        # The action came from us, so it goes back to being affinity-only, and the
        # source appended alongside it goes with it (the last one we added).
        binding.pop("action", None)
        binding["affinity_only"] = True
        _drop_our_source(binding)
    elif binding.pop("confirmed_action", None):
        # The action is the author's; only the citation was ours.
        _drop_our_source(binding)


def _restore_order(binding: dict, order: list[str]) -> None:
    """Put ``binding``'s keys back in ``order`` (keys it gained last), in place.

    ``strip_previous`` pops and the merge re-adds keys, which moves each to the
    end; without this a re-run that changes nothing still rewrites every touched
    line (the same bug ``drugs_io._in_prior_order`` fixes at the record level)."""
    keys = [k for k in order if k in binding] + [k for k in binding if k not in order]
    if keys != list(binding.keys()):
        items = {k: binding[k] for k in keys}
        binding.clear()
        binding.update(items)


def apply_entry(binding: dict, entry: dict | None, owner: str, gate: PageGate,
                tally: Counter, refinements: list, conflicts: list) -> None:
    """Merge one GtoPdb proposal into one binding, keeping its on-disk key order.

    The strip/rebuild pops and re-adds keys, so the wrapper restores the order
    ``binding`` had on entry; a re-run that changes nothing writes the same bytes."""
    order = list(binding.keys())
    _apply_entry(binding, entry, owner, gate, tally, refinements, conflicts)
    _restore_order(binding, order)


def _apply_entry(binding: dict, entry: dict | None, owner: str, gate: PageGate,
                 tally: Counter, refinements: list, conflicts: list) -> None:
    """Merge one GtoPdb proposal into one binding (a drug's or a metabolite's).

    The four guarantees of the module docstring, applied identically to either owner:
    the gate, Ki only where none, a direction only onto an affinity-only binding, and
    the row as the citation of a direction we already state uncited."""
    strip_previous(binding)
    if not entry:
        return
    src = entry["source"]
    # The hallucination backstop: the quote must really be on the cited page. A missing
    # page fails (the caller refuses to run at all without the page tree), so a stale
    # cache can never wave a claim through.
    if not gate.on_page(CORPUS, src["page"], src["quote"]):
        tally["gate_fail"] += 1
        return
    source = {k: v for k, v in src.items() if v is not None}

    if entry.get("ki") and not binding.get("ki"):
        ki = dict(entry["ki"])
        param = ki.pop("param", None)
        ki["source"] = {**source,
                        # The affinity is a pKi/pKd converted to nM; keep the
                        # original parameter visible so a reader knows which.
                        **({"note": f"GtoPdb {param}"} if param else {}),
                        "value_nm": ki["median"]}
        binding["ki"] = ki
        tally["ki"] += 1
    elif entry.get("ki"):
        tally["kept_ki"] += 1

    action = entry.get("action")
    if action and binding.get("affinity_only"):
        binding.pop("affinity_only")
        binding["action"] = action
        binding["provisional_action"] = True
        binding.setdefault("sources", []).append(source)
        tally["action"] += 1
    elif action and action == binding.get("action") and not binding.get("sources"):
        # GtoPdb states the very direction we already state, and nothing else
        # sourced it. That row IS the citation for the direction (a Ki, where
        # there is one, only ever backed the *affinity*), so record it rather
        # than leaving the claim reading NOSOURCE next to a corpus that spells
        # it out. Never overwrites: a binding that already cites something
        # keeps its own source, and a disagreement still falls through below.
        binding["confirmed_action"] = True
        binding["sources"] = [source]
        tally["confirm"] += 1
    elif action and binding.get("action") and action != binding["action"]:
        tally["kept_action"] += 1
        line = f"{owner} {binding['target']}: ours {binding['action']!r} vs GtoPdb {action!r}"
        (refinements if {action, binding["action"]} in COMPATIBLE else conflicts).append(line)


def apply_all(drugs: list[dict], proposals: dict, metab_proposals: dict,
              gate: PageGate, metabolites: list[dict] = ()) -> tuple[Counter, list, list]:
    """Merge every proposal in place: each drug's own bindings, then each store
    ``metabolites`` record's (keyed by metabolite name; a metabolite linked to a
    modeled drug reuses that drug's bindings and carries none of its own). Confirm-only
    for both: only a binding already listed is ever touched."""
    tally: Counter = Counter()
    refinements: list[str] = []
    conflicts: list[str] = []
    for drug in drugs:
        per_target = proposals.get(drug["id"], {})
        for binding in drug.get("bindings", []):
            apply_entry(binding, per_target.get(binding.get("target")), drug["id"],
                        gate, tally, refinements, conflicts)
    # One pass per molecule: a metabolite two drugs make is one store record.
    for m in metabolites:
        per_target = metab_proposals.get(m["name"], {})
        for binding in m.get("bindings", []):
            before = tally["ki"] + tally["action"] + tally["confirm"]
            apply_entry(binding, per_target.get(binding.get("target")),
                        f"metabolite:{m['id']}", gate, tally,
                        refinements, conflicts)
            tally["metabolite"] += tally["ki"] + tally["action"] + tally["confirm"] - before
    return tally, refinements, conflicts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="report, write nothing")
    args = ap.parse_args()

    if not CACHE.exists():
        raise SystemExit(f"error: {CACHE} missing; run tools/fetch/fetch_gtopdb_ki.py first")
    if not PAGES.exists():
        raise SystemExit(f"error: {PAGES} missing (author-side corpus); "
                         f"run tools/fetch/fetch_gtopdb_ki.py first")

    cache = json.loads(CACHE.read_text("utf-8"))
    drugs = drugs_io.load_drugs()
    metabolites = drugs_io.load_metabolites()
    tally, refinements, conflicts = apply_all(drugs, cache["drugs"],
                                              cache.get("metabolites", {}),
                                              PageGate({CORPUS: PAGES}),
                                              metabolites)
    n_ki, kept_ki, n_action, n_confirm, n_gate_fail = (
        tally["ki"], tally["kept_ki"], tally["action"], tally["confirm"], tally["gate_fail"])

    print(f"affinity: {n_ki} binding(s) given a Ki, {kept_ki} left alone (already measured)")
    print(f"direction: {n_action} affinity-only binding(s) given a provisional action, "
          f"{n_confirm} stated direction(s) given GtoPdb's row as their citation")
    print(f"metabolites: {tally['metabolite']} of those writes on an active metabolite's binding")
    if n_gate_fail:
        print(f"gate: {n_gate_fail} proposal(s) dropped, quote not verbatim on its page")
    if refinements:
        print(f"\n{len(refinements)} compatible refinement(s) (same effect, finer wording):")
        for c in refinements:
            print(f"  {c}")
    if conflicts:
        print(f"\n{len(conflicts)} genuine direction conflict(s) left as-is (ours wins):")
        for c in conflicts:
            print(f"  {c}")
    if args.dry_run:
        print("\n(dry run: nothing written)")
        return 0
    drugs_io.save_drugs(drugs)
    drugs_io.save_metabolites(metabolites)
    print(f"\nwrote {drugs_io.DRUGS_PATH.relative_to(REPO)} + "
          f"{drugs_io.METABOLITES_PATH.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
