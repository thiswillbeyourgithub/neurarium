"""The applier loop shared by every drug-keyed pick pass: the drug-level effect kinds
(``data_generators.drug_effects``), excretion and occupancy.

A judged file ``{drug: [{index, qid, ...fields}]}`` is re-gated against the fetcher's
freshly built worklist (:func:`gate_picks`): the drug is a dataset drug and is offered;
``index`` + ``qid`` resolve to the candidate it was judged on; the kind's own ``check``
accepts the pick's fields against the candidate's sentence; the sentence is verbatim on
its page. One node per (drug, node key); a second accepted line adds a source, and a
field the first pick left out may be filled by a later one (never overwritten). Writes no
``llm`` stamp, so ``recheck_quotes.py`` must judge the new citations afterwards.

:func:`gate` / :func:`main` are the effect kinds' instance (``effect`` in the kind's
vocabulary and the line itself says it, ``DrugEffectKind.says``).

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable

from lib import cache_io, drugs_io, worklist_io
from pipeline.gate import PageGate, registry_pages
from pipeline.judged import resolve, text_of

# check(pick, line, candidate) -> (node key, node fields without sources, rejection
# reason or None). The candidate is there for a kind whose candidate carries more than
# its line (bioavailability's ``route_line``); a list-valued field (a second citation,
# ``route_sources``) is merged member by member across the node's picks.
Check = Callable[[dict, str, dict], "tuple[str, dict, str | None]"]


def gate_picks(judged: dict, offered: dict, drug_ids: set[str], pages, check: Check,
               src_fields: tuple[str, ...] = ()) -> tuple[dict[str, list[dict]], list[str]]:
    """Returns ``({drug: [{...fields, sources}]}, rejections)``. ``src_fields`` names pick
    fields copied onto the source itself (``species``)."""
    out: dict[str, list[dict]] = {}
    rejected: list[str] = []
    for did, picks in sorted(judged.items()):
        if did.startswith("_"):
            continue
        if did not in drug_ids:
            rejected.append(f"{did}: not a dataset drug")
            continue
        entry = offered.get(did)
        if not entry:
            rejected.append(f"{did}: the fetcher offers no candidate for this drug")
            continue
        nodes: dict[str, dict] = {}
        for p in picks or []:
            cand, why = resolve(entry["candidates"], p)
            if why:
                rejected.append(f"{did}[{p.get('index')}]: {why}")
                continue
            line = text_of(cand)
            key, fields, why = check(p, line, cand)
            what = f"{did}[{p.get('index')}] {key}"
            if why:
                rejected.append(f"{what}: {why}")
                continue
            if not pages.on_page(cand["corpus"], cand["page"], line):
                rejected.append(f"{what}: quote not found on {cand['corpus']} page {cand['page']}")
                continue
            src = {"corpus": cand["corpus"], "page": cand["page"], "quote": line,
                   "provenance": "verified"}
            src.update({k: p[k] for k in src_fields if p.get(k)})
            node = nodes.setdefault(key, {"sources": []})
            for k, v in fields.items():
                if isinstance(v, list):
                    have = node.setdefault(k, [])
                    have += [x for x in v if x not in have]
                elif v is not None:
                    node.setdefault(k, v)
            if src not in node["sources"]:
                node["sources"].append(src)
        if nodes:
            # Stable key order (fields in check order, then sources): what the generator reads.
            out[did] = [{**{k: v for k, v in n.items() if k != "sources"},
                         "sources": n["sources"]} for n in nodes.values()]
    return out, rejected


def undecided(judged: dict, offered: dict) -> list[str]:
    """The offered drugs the judged file holds no decision for (not even ``[]``)."""
    return sorted(set(offered) - set(judged))


def vanished_filed(cache: Path, out: dict[str, list]) -> dict[str, int]:
    """The drugs the existing cache holds rows for that the new output drops, with their
    row counts. ``run`` rewrites the cache from the judged file alone, so a drug that
    falls out of both the judged file and the fresh offering would lose its filed rows
    silently; the write is refused while any such drug exists (``--force`` overrides)."""
    if not cache.exists():
        return {}
    old = worklist_io.read(cache, required=False, default={}) or {}
    return {did: len(rows) for did, rows in old.get("drugs", {}).items()
            if rows and did not in out}


def run(doc: str, judged_path: Path, build, gate_fn, cache: Path, label: str) -> int:
    """The shared command line: gate the judged file against a fresh ``build()`` with
    ``gate_fn(judged, offered, drug_ids, pages)`` and write ``{"drugs": out}`` to ``cache``.
    The write is refused (exit 1) when a drug the cache files rows for is absent from the
    new output, whatever the reason; ``--force`` writes anyway and says so."""
    ap = argparse.ArgumentParser(description=doc,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="report without writing")
    ap.add_argument("--force", action="store_true",
                    help="write even when filed drugs vanish from the new output")
    ap.add_argument("--judged", type=Path, default=judged_path)
    args = ap.parse_args()
    judged = worklist_io.read(args.judged)
    offered = build()
    drug_ids = {d["id"] for d in drugs_io.load_drugs()}
    out, rejected = gate_fn(judged, offered, drug_ids, PageGate(registry_pages()))
    for r in rejected:
        print(f"[reject] {r}")
    pending = undecided(judged, offered)
    if pending:
        print(f"[warn] {len(pending)} offered drug(s) not judged: {', '.join(pending)}")
    dropped = vanished_filed(cache, out)
    for did, n in sorted(dropped.items()):
        print(f"[drop] {did}: {n} filed row(s) would be dropped "
              f"(absent from the new output)")
    if dropped and not args.force:
        print("[refuse] write refused: re-run with --force to drop them, "
              "or restore the drug's candidates")
        return 1
    n = sum(len(v) for v in out.values())
    print(f"[ok] {n} {label} node(s) over {len(out)} drug(s), {len(rejected)} rejected")
    if not args.dry_run:
        cache_io.write(cache, {"drugs": out})
        print(f"[ok] wrote {cache.name}")
    return 0


def gate(kind, judged: dict, offered: dict, drug_ids: set[str], pages
         ) -> tuple[dict[str, list[dict]], list[str]]:
    """A drug-level effect kind's gate. Returns ``({drug: [{effect, sources}]}, rejections)``."""
    def check(p, line, cand=None):
        effect = p.get("effect")
        if effect not in kind.effects:
            return str(effect), {}, f"not in the {kind.kind} vocabulary"
        if not kind.says(effect, line):
            return effect, {}, "the line does not say it"
        return effect, {"effect": effect}, None
    return gate_picks(judged, offered, drug_ids, pages, check, src_fields=("species",))


def main(kind, judged_path: Path, build, doc: str) -> int:
    return run(doc, judged_path, build,
               lambda j, o, d, p: gate(kind, j, o, d, p), kind.cache, kind.kind)
