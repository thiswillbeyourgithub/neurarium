#!/usr/bin/env python
"""Apply confirmed expression-location sources into ``tools/generated_cache/location_sources.json``.

Merges the output of either expression-sourcing pipeline into the committed
``tools/generated_cache/location_sources.json`` (loaded by ``generate_data.py``'s
``_merge_external_location_sources`` into ``RECEPTOR_LOCATION_SOURCES`` /
``TARGET_LOCATION_SOURCES``). Both pipelines are **confirm-only** (they upgrade the
grade on regions the dataset already lists; they never add or drop a region), and both
re-confirm every quote against its cached page via ``lib.quote_match.normalize_for_match``
so a stale input can't smuggle an unsourced quote through. It is the location analogue
of ``apply_source_quotes.py`` / ``apply_category_sources.py``. Idempotent (dedup by
quote); each corpus/pass merges rather than clobbers, so both can write the same file.

``--corpus gtopdb`` (default): reads ``data_sources/gtopdb/worklist.json`` + a ``--judged``
file; a confirm-only LLM judge maps each receptor region to a candidate tissue quote by
**index** (no free text, no drift). Pages: ``data_sources/gtopdb/pages/<targetId>.md``.

``--corpus allen``: reads ``data_sources/allen/confirmed.json`` (written by
``tools/fetch/fetch_allen.py``, which aggregates the Allen microarray PACall boolean into a
deterministic present/absent per (gene, region) -> no judge needed). Pages:
``data_sources/allen/pages/<gene>.md``; every source is ``species: Human``.

Run from the repo root, then regenerate + check::

    python tools/sourcing/apply_location_sources.py --corpus gtopdb --judged data_sources/gtopdb/judged.json
    python tools/sourcing/apply_location_sources.py --corpus allen
    python tools/generate_data.py && python tools/check_data.py

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent   # tools/ (script lives in tools/sourcing/)
REPO = TOOLS.parent
GTOPDB = REPO / "data_sources" / "gtopdb"
WORKLIST = GTOPDB / "worklist.json"
ALLEN = REPO / "data_sources" / "allen"
ALLEN_CONFIRMED = ALLEN / "confirmed.json"
OUT = TOOLS / "generated_cache" / "location_sources.json"

sys.path.insert(0, str(TOOLS))
from pipeline.gate import PageGate, registry_pages  # noqa: E402  (the applier's page gate)
from lib import worklist_io  # noqa: E402 (the one judged / worklist reader)
from lib import cache_io  # noqa: E402


def load_worklist() -> dict[str, dict]:
    """Index the GtoPdb worklist by owner id (receptor_id)."""
    if not WORKLIST.exists():
        raise SystemExit(f"error: {WORKLIST} missing; run tools/fetch/fetch_gtopdb.py first")
    return {w["receptor_id"]: w for w in worklist_io.read(WORKLIST)}


# The gtopdb / allen_ahba page trees, through the registry's ``pages_dir``.
PAGE_GATE = PageGate(registry_pages())


def quote_refuted(corpus: str, page, quote: str) -> bool:
    """Whether ``quote`` is not on its stored page (see ``PageGate.refuted``)."""
    return PAGE_GATE.refuted(corpus, page, quote)


def owner_regions() -> tuple[dict[str, set], dict[str, set]]:
    """The regions each receptor / target currently claims (the confirm-only guard):
    (receptor_id -> {base}, target_id -> {base}) from the emitted data."""
    recs = [json.loads(l) for l in (REPO / "public/data/receptors.jsonl")
            .read_text("utf-8").splitlines() if l.strip()]
    rec = {r["id"]: set(r.get("locations") or []) for r in recs}
    meta = json.loads((REPO / "public/data/meta.json").read_text("utf-8"))
    tgt = {k: set(v.get("regions") or [])
           for k, v in meta["drug_targets"].items() if isinstance(v, dict)}
    return rec, tgt


def collect_gtopdb(judged_path: str, llm: str | None = None) -> tuple[list[tuple], list[str], int]:
    """Yield (owner_kind, owner, base, src) from the GtoPdb judged file (confirm-only
    judge maps each existing region to a candidate quote by index). ``llm`` names the
    model that ran the judge, stamped onto each source (Allen's path takes no llm: its
    PACall present/absent call is deterministic, not model-sourced)."""
    worklist = load_worklist()
    judged = worklist_io.read(judged_path)
    out, warnings, skipped = [], [], 0
    for entry in judged:
        rid = entry.get("receptor_id") or entry.get("target_id")
        w = worklist.get(rid)
        if w is None:
            warnings.append(f"unknown receptor {rid!r} in judged file (skipped)")
            continue
        cands, tid = w["candidates"], w["target_id"]
        for m in entry.get("matches", []):
            base, idx = m["base"], m["candidate"]
            if base not in w["regions"]:
                warnings.append(f"{rid}: base {base!r} not a listed region (skipped)"); skipped += 1; continue
            if not isinstance(idx, int) or not (0 <= idx < len(cands)):
                warnings.append(f"{rid}/{base}: candidate index {idx} out of range"); skipped += 1; continue
            quote = cands[idx]["quote"]
            if quote_refuted("gtopdb", tid, quote):
                warnings.append(f"{rid}/{base}: quote not found on page {tid} (skipped)"); skipped += 1; continue
            src = {"corpus": "gtopdb", "page": tid, "quote": quote, "provenance": "verified"}
            if cands[idx].get("species"):
                src["species"] = cands[idx]["species"]
            if llm:
                src["llm"] = llm
            out.append(("receptor", rid, base, src))
    return out, warnings, skipped


def collect_allen() -> tuple[list[tuple], list[str], int]:
    """Yield (owner_kind, owner, base, src) from the Allen confirm list (deterministic,
    no judge: fetch_allen already computed present regions). Re-confirm the quote on the
    cached gene page and guard base against the owner's current regions (confirm-only)."""
    if not ALLEN_CONFIRMED.exists():
        raise SystemExit(f"error: {ALLEN_CONFIRMED} missing; run tools/fetch/fetch_allen.py first")
    confirmed = json.loads(ALLEN_CONFIRMED.read_text("utf-8"))
    rec_regions, tgt_regions = owner_regions()
    out, warnings, skipped = [], [], 0
    for c in confirmed:
        kind, owner, base, gene, quote = (c["owner_kind"], c["owner"], c["base"],
                                          c["page"], c["quote"])
        claimed = (rec_regions if kind == "receptor" else tgt_regions).get(owner, set())
        if base not in claimed:
            warnings.append(f"{owner}/{base}: not a current region (skipped)"); skipped += 1; continue
        if quote_refuted("allen_ahba", gene, quote):
            warnings.append(f"{owner}/{base}: quote not on page {gene} (skipped)"); skipped += 1; continue
        out.append((kind, owner, base, {"corpus": "allen_ahba", "page": gene,
                                        "quote": quote, "provenance": "verified",
                                        "species": "Human"}))
    return out, warnings, skipped


def collect_papers(judged_path: str) -> tuple[list[tuple], list[str], int]:
    """Yield (owner_kind, owner, base, src) from a paper-location judged file
    ``[{owner, base, paper, sentence, qid, species?}]``: ``sentence`` indexes
    ``lib.corpora.papers.sentences(paper)`` and ``qid`` fingerprints it (a rebuilt page
    that shifts the list is refused). Confirm-only like every other corpus."""
    from lib.corpora import papers
    from pipeline.judged import qid as fingerprint
    rec_regions, tgt_regions = owner_regions()
    out, warnings, skipped = [], [], 0
    for e in worklist_io.read(judged_path):
        owner, base, paper, idx = e["owner"], e["base"], e["paper"], e["sentence"]
        kind = "receptor" if owner in rec_regions else "target"
        if base not in (rec_regions if kind == "receptor" else tgt_regions).get(owner, set()):
            warnings.append(f"{owner}/{base}: not a current region (skipped)"); skipped += 1; continue
        sents = papers.sentences(paper)
        if not (0 <= idx < len(sents)) or fingerprint(sents[idx][1]) != e["qid"]:
            warnings.append(f"{owner}/{base}: {paper} sentence {idx} changed (skipped)"); skipped += 1; continue
        quote = sents[idx][1]
        if quote_refuted("papers", paper, quote):
            warnings.append(f"{owner}/{base}: quote not on {paper} (skipped)"); skipped += 1; continue
        out.append((kind, owner, base, {"corpus": "papers", "page": paper, "quote": quote,
                                        "provenance": "verified",
                                        "species": e.get("species", "Human")}))
    return out, warnings, skipped


def prune_unclaimed(buckets: dict, rec_regions: dict, tgt_regions: dict) -> list[str]:
    """Drop, in place, every cached (owner, base) the emitted data no longer claims.

    The cache only ever merges, so an owner later removed or split (the ``beta`` /
    ``muscarinic`` / ``nicotinic`` group targets once expanded into individual
    receptors) kept its sources forever, and their gene pages were since rewritten
    without those regions. Nothing emits them, so no gate saw them go stale. Returns
    one warning per dropped entry."""
    dropped = []
    for kind, claims in (("receptor", rec_regions), ("target", tgt_regions)):
        bucket = buckets[kind]
        for owner in sorted(bucket):
            for base in sorted(bucket[owner]):
                if base not in claims.get(owner, ()):
                    del bucket[owner][base]
                    dropped.append(f"{kind} {owner}/{base}: no longer claimed (pruned)")
            if not bucket[owner]:
                del bucket[owner]
    return dropped


def prune_refuted(buckets: dict, refuted=quote_refuted) -> list[str]:
    """Drop, in place, every cached source whose quote its stored page no longer holds.

    A fetcher rewrites its pages on every run (Allen's PACall lines carry the donor
    set and sample counts), and the merge above dedups by quote only, so a rerun
    once left the previous run's citations behind, each now failing check_data's
    quote gate. The page is the truth: a refuted citation is stale. Lenient on a
    clone (``refuted`` is False when the whole page tree is absent)."""
    dropped = []
    for kind, bucket in buckets.items():
        for owner in sorted(bucket):
            for base in sorted(bucket[owner]):
                keep = [s for s in bucket[owner][base]
                        if not refuted(s["corpus"], s["page"], s["quote"])]
                dropped += [f"{kind} {owner}/{base}: stale {s['corpus']} quote (pruned)"
                            for s in bucket[owner][base] if s not in keep]
                if keep:
                    bucket[owner][base] = keep
                else:
                    del bucket[owner][base]
            if not bucket[owner]:
                del bucket[owner]
    return dropped


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", choices=["gtopdb", "allen", "papers"], default="gtopdb",
                    help="which pipeline's output to merge (default gtopdb)")
    ap.add_argument("--judged",
                    help="gtopdb judge results JSON [{receptor_id, matches:[{base, candidate}]}]")
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would be written, change nothing")
    ap.add_argument("--llm", choices=["haiku", "mistral-5-flash", "sonnet", "opus"],
                    help="model that ran the gtopdb judge; stamped onto each quote node "
                         "(ignored for --corpus allen, whose PACall call is deterministic)")
    args = ap.parse_args()

    if args.corpus == "gtopdb":
        if not args.judged:
            ap.error("--judged is required with --corpus gtopdb")
        sources, warnings, skipped = collect_gtopdb(args.judged, args.llm)
    elif args.corpus == "papers":
        if not args.judged:
            ap.error("--judged is required with --corpus papers")
        sources, warnings, skipped = collect_papers(args.judged)
    else:
        sources, warnings, skipped = collect_allen()

    # Start from any existing file so each corpus/pass merges rather than clobbers.
    existing = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    buckets = {"receptor": existing.get("receptors", {}), "target": existing.get("targets", {})}

    n_applied = 0
    for kind, owner, base, src in sources:
        bucket = buckets[kind].setdefault(owner, {}).setdefault(base, [])
        if any(s.get("quote") == src["quote"] for s in bucket):  # dedup by quote
            continue
        bucket.append(src)
        n_applied += 1

    warnings += prune_unclaimed(buckets, *owner_regions())
    warnings += prune_refuted(buckets)
    payload = {}
    if buckets["receptor"]:
        payload["receptors"] = buckets["receptor"]
    if buckets["target"]:
        payload["targets"] = buckets["target"]

    for w_ in warnings:
        print(f"  [warn] {w_}", file=sys.stderr)
    n_rec = sum(len(b) for o in buckets["receptor"].values() for b in o.values())
    n_tgt = sum(len(b) for o in buckets["target"].values() for b in o.values())
    print(f"applied {n_applied} location source(s), skipped {skipped}; "
          f"{n_rec} receptor + {n_tgt} target location sources "
          f"({len(buckets['receptor'])} receptors, {len(buckets['target'])} targets)")
    if args.dry_run:
        print("(dry run: not written)")
        return 0
    cache_io.write(OUT, payload)
    print(f"wrote {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
