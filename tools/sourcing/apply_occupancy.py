#!/usr/bin/env python
"""Apply judged PET / SPECT occupancy picks, quote-gated: ``drug_occupancy`` nodes.

Third of the four steps (see ``tools/fetch/fetch_occupancy.py``): an LLM answered per drug
``[{index, qid, target, measure, value, value_max?, unit, dose?, dose_unit?, regimen?,
species?, species_index?, species_qid?}]`` into ``tools/generated_cache/drug_occupancy_judged.json``
(``[]`` = judged, nothing usable), and this applier is the **sole writer** of
``tools/generated_cache/drug_occupancy.json``. Every pick is re-gated, never trusted from
the judged file (``drug_effect_gate.gate_picks``):

1. the drug is in the dataset and a fresh ``fetch_occupancy.build()`` offers it (so a
   non-human paper, never offered, can never be filed);
2. ``index`` + ``qid`` resolve to the candidate it was judged on (``pipeline.judged``);
3. ``occupancy.node_error`` accepts the pick against the line: closed measure / unit /
   regimen vocabularies, ``target`` is a modeled receptor or target, every figure is a
   number written in the line, the line states the measure and writes the units;
4. the line is verbatim on the page it cites (``PageGate``).

A pick carrying a ``species`` marker (a :data:`lib.species.SPECIES` key: the figure's
PET / SPECT data come from that species, not humans) additionally names its attestation
as ``species_index`` + ``species_qid``: those resolve to a second offered candidate
whose line is verbatim on its page and names the species (re-checked by
``occupancy.node_error``); that line becomes the node's ``species_sources``, cited at
its own claim site (``occupancy[<key>]/species``).

One node per (drug, ``occupancy.node_key``): a second accepted line stating the same
figures adds a source. Example pick, on "The total daily dose required to provide 50%
SERT occupancy was 24.8 mg SEP-227162 and 14.4 mg ODV."::

    {"index": 3, "qid": "1f0c9a2e", "target": "sert", "measure": "ed50",
     "value": 14.4, "unit": "mg", "regimen": "repeated"}

filed under desvenlafaxine (the "ODV" of the line), never under venlafaxine. The applier
writes no ``llm`` stamp, so ``tools/sourcing/recheck_quotes.py build --kinds
drug_occupancy --unjudged`` + judge + apply must follow.

Usage (repo root)::

    python tools/sourcing/apply_occupancy.py --dry-run
    python tools/sourcing/apply_occupancy.py

Built with the help of Claude Code.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent           # repo root
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))

import drug_effect_gate as G                                    # noqa: E402
import fetch_occupancy                                          # noqa: E402
from apply_receptor_effects import current_kinds                # noqa: E402
from data_generators import occupancy as O                      # noqa: E402
from pipeline.judged import resolve, text_of                    # noqa: E402

JUDGED_PATH = ROOT / "tools" / "generated_cache" / "drug_occupancy_judged.json"


def checker(targets: set[str]):
    """Gate 3 for one pick, against the modeled ``targets``. A pick whose ``species``
    marker was resolved by :func:`gate` carries its attestation as ``_species_sources``;
    it becomes the node's ``species_sources`` and ``node_error`` re-checks that those
    quotes name the species."""
    def check(p: dict, line: str, cand: dict | None = None) -> tuple[str, dict, str | None]:
        fields = {k: p.get(k) for k in O.FIELDS}
        attest = p.get("_species_sources") or []
        if attest:
            fields["species_sources"] = attest
        try:
            key = O.node_key(fields)
        except (KeyError, TypeError, ValueError):
            key = f"{p.get('target')}:{p.get('measure')}"
        why = O.node_error(fields, line, targets,
                           tuple(s.get("quote") for s in attest))
        return key, fields, why
    return check


def _resolve_species(p: dict, entry: dict, pages) -> tuple[list | None, str | None]:
    """The pick's species attestation: ``species_index`` + ``species_qid`` resolve to an
    offered candidate whose line is verbatim on its page (that the line names the
    species is re-checked by ``occupancy.node_error`` against the attached quote)."""
    index, qid = p.get("species_index"), p.get("species_qid")
    if index is None or qid is None:
        return None, "a species pick needs species_index + species_qid"
    cand, why = resolve(entry["candidates"], {"index": index, "qid": qid})
    if why:
        return None, f"species attestation: {why}"
    line = text_of(cand)
    if not pages.on_page(cand["corpus"], cand["page"], line):
        return None, (f"species attestation quote not found on {cand['corpus']} "
                      f"page {cand['page']}")
    return [{"corpus": cand["corpus"], "page": cand["page"], "quote": line,
             "provenance": "verified"}], None


def gate(judged: dict, offered: dict, drug_ids: set[str], pages,
         targets: set[str] | None = None) -> tuple[dict[str, list[dict]], list[str]]:
    """Gate every pick. Returns ``({drug: [{target, measure, value, ..., sources}]},
    rejections)``. A pick carrying a ``species`` marker is first resolved against the
    offered candidates for its attestation (``species_index`` + ``species_qid``); an
    unresolvable one is rejected here, before the shared gate."""
    targets = set(current_kinds()) if targets is None else targets
    enriched, rejected = {}, []
    for did, picks in judged.items():
        if did.startswith("_") or did not in offered:
            enriched[did] = picks
            continue
        keeps = []
        for p in picks or []:
            p = dict(p)
            if p.get("species") is not None:
                srcs, why = _resolve_species(p, offered[did], pages)
                if why:
                    rejected.append(f"{did}[{p.get('index')}]: {why}")
                    continue
                p["_species_sources"] = srcs
            keeps.append(p)
        enriched[did] = keeps
    out, rej = G.gate_picks(enriched, offered, drug_ids, pages, checker(targets))
    return out, rejected + rej


def main() -> int:
    return G.run(__doc__, JUDGED_PATH, fetch_occupancy.build, gate, O.CACHE, "occupancy")


if __name__ == "__main__":
    raise SystemExit(main())
