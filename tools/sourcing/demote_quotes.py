#!/usr/bin/env python
"""Remove, by quote id, a source that a judge found does not back its claim.

The recheck pipeline (``recheck_quotes.py``) ends by flagging quotes that are verbatim
on their cited page but do not substantiate the claim they were attached to. A flag is
not an outcome: while the source is still stored, the node keeps its green ``verified``
pill and the reader is told a sentence backs a claim it does not. Either a better
sentence replaces it (a re-extraction pass, see ``--replace``) or the source has to go,
and the node falls back to the grade it deserves without it (usually ``llm``, sometimes
``NOSOURCE``). This applies that second half.

**It removes the source, never the claim.** A drug that loses its class quote is still
classified; it just no longer says a book said so. Deciding whether the claim itself is
wrong is a separate, human judgement, and this tool deliberately does not make it.

Sources live in two machine-writable places, and this walks both:

* ``tools/data/drugs_data.jsonl`` + ``metabolites_data.jsonl`` (bindings, NbN, class, brands, half-life, metabolites
  and their bindings / formed_by rows);
* ``tools/generated_cache/*.json`` (the applier-written caches: expression locations,
  classifications, the two enzyme caches, expression density, the projection sources).

Anything else is hand-authored Python (``tools/data_generators/quotes/*.py`` and the
registries in ``provenance.py``), which no script should be rewriting. Those ids are
**reported, not touched**, with their corpus/page/quote so the authoring site can be
found by grep. Nothing is silently skipped: a whole-quote verdict rejects the text
everywhere, so the run also reads the emitted citation sites (the same reader the
judging pass uses) and lists every site a demoted quote still stands on that no
machine-writable file addresses, for a hand edit; a site derived at emit time from a
parent the walk did reach (a projection facet, an enzyme row's ``/strength``) vanishes
on regeneration and is not listed (``citation_site.derived_parent``). A narrowed
verdict names its sites, and one of those that matched nothing is reported as
hand-authored when the emitted data knows it, as a spelling to check when it does not.

Matching is by the same content hash the emitted data uses (``quote_table.quote_id``
over corpus + page + quote + species), so an id from ``quote_recheck_flagged.json``,
from a verdicts file, or read off ``quotes.jsonl`` all resolve to the same sources. One
excerpt cited by several claims is removed from every one of them **unless the verdict
says which claim it failed**: a sentence can honestly back the binding and not the
class, so a target may carry ``"sites"``, the citation sites (see ``citation_site.py``)
the demotion applies at. The quote's other citations keep their source, and the quote
keeps its judging stamp. A site that matches nothing is reported rather than passing for
a run that changed nothing.

Projection sources carry one extra half. ``projection_sources.json`` is additive
(``apply_projection_sources.py`` merges, never clobbers), so a demoted source would be
re-applied by the pick still sitting in ``projection_judged.json`` - a rebuilt worklist
would bring it back to life, and the fixpoint test would go red. A run therefore also
prunes the picks whose stored text fingerprint matches a demoted quote, matched by
fingerprint rather than by resolving the index against the worklist: a rebuilt worklist
shifts indices, and a stale pick is exactly the one that must not return. The fetcher
dedups candidates by line text per pathway, so the fingerprint names one candidate. Two
limits follow from the cache's shape, both refused loudly rather than silently
over-removed: a pathway's transmitter / sign citations are derived by word test from its
flat source list at emit time, so a verdict naming one facet
(``projection:a->b/transmitter``) cannot be acted on (the site is dropped, and the target
with it when nothing else remains); and a pick cannot be rewritten, so a ``--replace``
proposal meeting a projection source demotes it instead.

Usage:
    python tools/sourcing/demote_quotes.py --flagged            # every flagged quote
    python tools/sourcing/demote_quotes.py --ids q_a,q_b [--dry-run]
    python tools/sourcing/demote_quotes.py --replace PROPOSALS.json
    python tools/sourcing/demote_quotes.py --ids q_a --sites drug:clozapine/categories

``--replace`` takes a re-extraction pass's proposals
(``{"proposals": {qid: {"found": true, "quote": "..."}}}``): a proposal with a
replacement rewrites the source's ``quote`` in place (re-gated against the cited page,
exactly like every other applier, so a paraphrase is rejected), and a proposal with
``found: false`` falls through to removal. Idempotent: a second run finds nothing.

Stdlib only; authoring helper, not served. Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(ROOT, "tools", "generated_cache")
DRUGS = os.path.join(ROOT, "tools", "data", "drugs_data.jsonl")
METABOLITES = os.path.join(ROOT, "tools", "data", "metabolites_data.jsonl")
DATA = os.path.join(ROOT, "public", "data")

sys.path.insert(0, os.path.join(ROOT, "tools"))
from data_generators.quote_table import quote_id  # noqa: E402
from lib.quote_match import emitted_page_dirs, normalize_for_match  # noqa: E402
from pipeline.gate import PageGate  # noqa: E402 (the applier's page gate)
from pipeline.judged import qid as text_fingerprint  # noqa: E402 (a pick's stored fingerprint)
import citation_site as CS  # noqa: E402
from lib.io_atomic import atomic_write_text  # noqa: E402
from lib import cache_io  # noqa: E402
from data_generators.drug_effect_kinds import KINDS as DRUG_EFFECT_KINDS  # noqa: E402

# The applier-written caches that can hold a quote-bearing source. The hand-authored
# registries are deliberately absent: see the module docstring.
CACHE_FILES = ("location_sources.json", "classification_sources.json",
               "drug_enzymes.json", "drug_enzymes_wikipedia.json",
               "expression_density.json", "enzyme_variability.json",
               "receptor_effects.json", "release_modulation.json",
               "receptor_demographics.json", "workup.json",
               "excretion.json", "bioavailability.json", "drug_occupancy.json",
               "projection_sources.json",
               *(k.cache.name for k in DRUG_EFFECT_KINDS))


def _is_source(obj) -> bool:
    """A dict carrying a verbatim ``quote`` string, i.e. a quote-bearing source."""
    return isinstance(obj, dict) and isinstance(obj.get("quote"), str) and "corpus" in obj


def _dedupe_sources(members: list) -> list:
    """``members`` with any repeated source collapsed onto its first occurrence.

    A re-extraction can propose the sentence a sibling citation already carries (two
    quotes cited from one node often failed for the same reason and are repaired the same
    way), and two identical citations on one node are one citation: the viewer would draw
    the same pill twice and the excerpt table, keyed by content hash, would fold them
    back together anyway.
    """
    seen, out = set(), []
    for m in members:
        if _is_source(m):
            key = quote_id(m)
            if key in seen:
                continue
            seen.add(key)
        out.append(m)
    return out


class Editor:
    """Walks a loaded JSON tree, rewriting or dropping the sources named by id."""

    def __init__(self, targets: dict[str, dict], pages: dict[str, str]):
        # qid -> {} to remove, {"quote": "..."} to rewrite in place, either of them
        # optionally narrowed by "sites" to some of the quote's citations (see
        # citation_site.py): one sentence can back the binding and not the class.
        self.targets = targets
        # The shared page reader (normalized text, cached, None when absent).
        self.gate = PageGate({c: os.path.join(ROOT, d) for c, d in pages.items()})
        self.removed: list[str] = []
        self.replaced: list[str] = []
        self.rejected: list[str] = []
        self.refused: list[str] = []
        self.seen: set[str] = set()
        # qid -> the citation sites the walk reached, so a whole-quote demotion can
        # report the emitted citations it could not reach (see main()).
        self.reached: dict[str, set[str]] = collections.defaultdict(set)
        # Every site a narrowed target actually reached, so one that reached nothing can
        # be reported instead of passing for a silent no-op.
        self.hit_sites: set[str] = set()
        # Quotes a site filter spared at least one citation of: they keep their node, so
        # they must also keep their judging stamp.
        self.partial: set[str] = set()

    def _apply_one(self, src, root=None, path=()):
        """``True`` when this source should be dropped from the list holding it."""
        qid = quote_id(src)
        if qid not in self.targets:
            return False
        self.seen.add(qid)
        # Every site the walk reaches is recorded, narrowed or not: a whole-quote
        # verdict rejects the text everywhere, so main() can compare these against
        # the emitted citation sites and report the ones no machine-writable file
        # addresses (hand-authored Python, or derived at emit time) instead of
        # leaving a green pill standing on a rejected sentence.
        here = CS.resolve(root, list(path))
        if here:
            self.reached[qid].add(here)
        target = self.targets[qid] or {}
        wanted = target.get("sites")
        if wanted:
            if here not in wanted:
                # A citation the verdict did not name keeps its source: that is the whole
                # point of judging per claim rather than per sentence.
                self.partial.add(qid)
                return False
            self.hit_sites.add(here)
        new = target.get("quote")
        if new is not None and root == "projection_sources.json":
            # A projection pick names its candidate by index into the worklist, so there
            # is no way to rewrite the quote a pick re-applies: the replacement is
            # refused, the source demoted instead, and the pick prune in main() keeps
            # the old text from coming back. A new pick pass replaces it properly.
            self.refused.append(f"{qid}: a replacement cannot rewrite a projection "
                                f"pick, demoted instead")
            new = None
        # A re-extraction that answers with the sentence it was asked to replace has
        # found nothing: writing it back would leave the rejected quote in place while
        # reporting a repair, so it falls through to removal like any other miss.
        if new is not None and new.strip() == (src.get("quote") or "").strip():
            new = None
        if not new:
            self.removed.append(qid)
            return True
        # A replacement is only worth as much as the gate behind it, so it goes through
        # the same verbatim check check_data.py will run on it later. A proposal that
        # does not match the page is not written at all, and the source is removed
        # instead: that is the honest fallback, not a silently-kept bad quote.
        text = self.gate.text(src["corpus"], src.get("page"))
        if text is not None and normalize_for_match(new) not in text:
            self.rejected.append(qid)
            self.removed.append(qid)
            return True
        src["quote"] = new
        self.replaced.append(qid)
        return False

    def walk(self, node, root=None, path=()):
        """Rewrite ``node`` in place, returning it (a list may lose members).

        ``root`` + ``path`` are carried purely so a source can be addressed by its
        citation site; a caller that does not need per-claim targeting can ignore both.
        """
        if isinstance(node, list):
            out = []
            for i, v in enumerate(node):
                if _is_source(v) and self._apply_one(v, root, path):
                    continue
                out.append(self.walk(v, root, tuple(path) + (CS.member_label(v, i),)))
            return _dedupe_sources(out)
        if isinstance(node, dict):
            for k, v in list(node.items()):
                node[k] = self.walk(v, root, tuple(path) + (k,))
                # An emptied `sources` list is not the same as no sources: the key is
                # dropped so the node reads as unsourced rather than as sourced-by-none.
                if isinstance(node[k], list) and not node[k] and k.endswith("sources"):
                    del node[k]
            return node
        return node


def _targets(args) -> tuple[dict[str, dict], dict[str, str]]:
    """``(qid -> {} (remove) or {"quote": ...} (replace), qid -> quote text)``, from the CLI.

    The texts come from the flagged rows (which carry the quote) and are merged with
    ``quotes.jsonl`` by the caller: the projection pick prune matches picks by their
    text fingerprint, and a quote no longer emitted is only reachable through its row.
    """
    out: dict[str, dict] = {}
    texts: dict[str, str] = {}
    if args.flagged:
        path = os.path.join(CACHE, "quote_recheck_flagged.json")
        with open(path, encoding="utf-8") as fh:
            for row in json.load(fh):
                # A split verdict flags only the sites it rejected (recheck_quotes.py).
                out[row["qid"]] = {"sites": list(row["sites"])} if row.get("sites") else {}
                if row.get("quote"):
                    texts[row["qid"]] = row["quote"]
    sites = [x.strip() for x in (args.sites or "").split(",") if x.strip()]
    for qid in (args.ids or "").split(","):
        if qid.strip():
            out[qid.strip()] = {"sites": sites} if sites else {}
    if args.replace:
        # A re-extraction pass answers one file per batch, so a directory is accepted
        # and merged rather than made someone's `jq` problem.
        paths = ([os.path.join(args.replace, n)
                  for n in sorted(os.listdir(args.replace)) if n.endswith(".json")]
                 if os.path.isdir(args.replace) else [args.replace])
        if not paths:
            sys.exit(f"{args.replace}: no proposal files in there")
        raw = {}
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                one = json.load(fh)
            for qid, p in (one.get("proposals", one) or {}).items():
                if qid in raw and raw[qid] != p:
                    sys.exit(f"{qid}: two batches proposed different things for it")
                raw[qid] = p
        for qid, p in raw.items():
            entry = {"quote": p["quote"]} if p.get("found") and p.get("quote") else {}
            if p.get("sites"):
                entry["sites"] = list(p["sites"])
            out[qid] = entry
    return out, texts


def _strip_inexpressible_sites(targets: dict[str, dict]) -> list[tuple[str, str]]:
    """Drop projection facet sites a demotion cannot act on, returning ``(qid, site)``.

    A pathway's transmitter / sign citations are derived by word test from its flat
    source list at emit time, so no authoring file addresses them: removing the source
    removes every facet at once, which would strip the facets the verdict kept. The
    site is dropped rather than widened into a whole-quote demotion, and a target left
    with no site at all is dropped with it (widening it would over-remove everywhere).
    """
    refused = []
    for qid, target in list(targets.items()):
        sites = (target or {}).get("sites") or []
        dropped = [s for s in sites if CS.is_projection_facet(s)]
        if not dropped:
            continue
        keep = [s for s in sites if not CS.is_projection_facet(s)]
        refused.extend((qid, s) for s in dropped)
        if keep:
            target["sites"] = keep
        else:
            del targets[qid]
    return refused


def prune_projection_picks(path: str, targets: dict[str, dict],
                           texts: dict[str, str], ed: "Editor",
                           dry_run: bool = False) -> int:
    """Remove the projection picks that would re-apply a demoted quote; returns the count.

    ``projection_sources.json`` is additive, so a pick left in ``projection_judged.json``
    re-applies its candidate on the next run and a demoted source silently comes back.
    Picks are matched by their stored text fingerprint (``pipeline.judged.qid`` over the
    quote text) rather than by resolving the index against the worklist: a rebuilt
    worklist shifts indices, and a stale pick is exactly the one that must not come back
    to life. The fetcher dedups candidates by line text per pathway, so the fingerprint
    names one candidate; matched across pathways it can over-prune a pick whose candidate
    shares the text from another page, which is reported with the count rather than
    hidden. A target narrowed by ``sites`` keeps its picks on the pathways the verdict
    did not name; a whole-quote target loses them everywhere, the verdict having rejected
    the text rather than one citation of it. A replacement target prunes too: a pick
    cannot be rewritten, only re-picked.
    """
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        judged = json.load(fh)
    by_hash: dict[str, list[str]] = {}
    for qid, target in targets.items():
        text = texts.get(qid)
        if text:
            by_hash.setdefault(text_fingerprint(text), []).append(qid)
    if not by_hash:
        return 0
    pruned = 0
    for key in list(judged):
        attrs = judged[key]
        node_site = CS.site("projection", key)
        for attr in list(attrs):
            keep = []
            for pick in attrs[attr]:
                matched = (by_hash.get(pick.get("qid"))
                           if isinstance(pick, dict) else None)
                if not matched:
                    keep.append(pick)
                    continue
                drop = False
                for qid in matched:
                    ed.seen.add(qid)
                    wanted = (targets[qid] or {}).get("sites")
                    if not wanted or node_site in wanted:
                        drop = True
                if drop:
                    pruned += 1
                else:
                    keep.append(pick)
            if keep:
                attrs[attr] = keep
            else:
                del attrs[attr]
        if not attrs:
            del judged[key]
    if pruned and not dry_run:
        cache_io.write(path, judged)
    return pruned


def _emitted_citation_sites(qids: set[str]) -> dict[str, set[str]]:
    """``qid -> {site}`` as the judging pass names them out of the emitted data.

    Read through the one reader of the emitted side (``claim_walk.reconstruct_claims``,
    re-exported by ``recheck_quotes``), so a demotion reports the very sites a judge
    was shown rather than a second spelling of them. Lazy import: the tool stays
    usable where the emitted data is absent, and a test can mock the whole helper.
    """
    import recheck_quotes as R  # noqa: E402 (lazy: the emitted side, read on demand)
    quotes = {q["id"]: q for q in R._jsonl("quotes.jsonl")}
    claims, _ = R.reconstruct_claims(quotes)
    out = {}
    for qid in qids:
        sites = {text.split(" | ", 1)[0] for text in claims.get(qid, [])
                 if " | " in text}
        if sites:
            out[qid] = sites
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--flagged", action="store_true",
                    help="target every quote in quote_recheck_flagged.json")
    ap.add_argument("--ids", default="", help="comma-separated quote ids")
    ap.add_argument("--replace", help="a re-extraction pass's proposals JSON")
    ap.add_argument("--sites", default="",
                    help="with --ids, narrow to these comma-separated citation "
                         "sites (see citation_site.py); the quote's other "
                         "citations are left alone")
    ap.add_argument("--dry-run", action="store_true", help="report, write nothing")
    args = ap.parse_args()

    targets, texts = _targets(args)
    if not targets:
        sys.exit("nothing to do: pass --flagged, --ids or --replace")
    for qid, site_str in _strip_inexpressible_sites(targets):
        print(f"  [refused] {qid}: {site_str} names one facet of a projection, which no "
              f"authoring file addresses (its transmitter / sign citations are derived "
              f"by word test from the pathway's flat source list); demote the node-level "
              f"site or the whole quote instead")
    if not targets:
        sys.exit("nothing expressible left: every site named a projection facet")

    ed = Editor(targets, emitted_page_dirs())

    # The two authored JSONL files: the drugs, and the one-per-molecule metabolite
    # store (a metabolite's own half-life + bindings live there, not on a parent).
    for path in (DRUGS, METABOLITES):
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        rows = [ed.walk(r, os.path.basename(path), (r.get("id"),)) for r in rows]
        if not args.dry_run:
            atomic_write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n"
                                            for r in rows))

    for name in CACHE_FILES:
        path = os.path.join(CACHE, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        # A projection key whose list this run emptied goes with it: the cache keys
        # pathways rather than `*_sources` facets, so the walk's empty-key rule does not
        # reach it and a husk would linger in the committed file. Keys already empty
        # before the run are left alone (not this run's business).
        had = ({k for k, v in (data.get("projections") or {}).items() if v}
               if name == "projection_sources.json" else None)
        data = ed.walk(data, name, ())
        if had is not None:
            data["projections"] = {k: v for k, v in (data.get("projections") or {}).items()
                                   if v or k not in had}
        if not args.dry_run:
            cache_io.write(path, data)

    # Quote texts for the projection pick prune (a pick stores only the fingerprint of
    # its candidate's line), merged under the flagged rows' own copies: a quote no
    # longer emitted survives only in its flagged row.
    quotes = {}
    qpath = os.path.join(DATA, "quotes.jsonl")
    if os.path.exists(qpath):
        with open(qpath, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    q = json.loads(line)
                    quotes[q["id"]] = q
    for qid, q in quotes.items():
        if q.get("quote"):
            texts.setdefault(qid, q["quote"])
    pruned = prune_projection_picks(os.path.join(CACHE, "projection_judged.json"),
                                    targets, texts, ed, dry_run=args.dry_run)

    # A stamp on a quote nobody cites any more is dead weight, and a flag on one that
    # has been dealt with would be re-proposed by the next pass, so both are cleared.
    for name in ("quote_llm.json", "quote_recheck_flagged.json"):
        path = os.path.join(CACHE, name)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        # A quote a site filter only partly demoted still exists and still has judged
        # citations, so it keeps its stamp; the flag goes either way, since the verdict
        # it recorded has now been acted on.
        gone = set(ed.removed) - ed.partial
        done = ({q for q in ed.seen if not (targets[q] or {}).get("quote")} | gone
                if name == "quote_recheck_flagged.json" else gone)
        if isinstance(data, dict):
            data = {k: v for k, v in data.items() if k not in done}
        else:
            data = [r for r in data if r.get("qid") not in ed.seen]
        if not args.dry_run:
            cache_io.write(path, data)

    # A whole-quote verdict rejects the text everywhere, so every emitted citation of
    # it must go. One the walk did not reach lives in hand-authored Python, and staying
    # silent would leave a green pill standing on a rejected sentence: list those sites
    # for a hand edit. A site derived at emit time from a parent the walk DID reach (a
    # projection facet, an enzyme row's /strength) vanishes on regeneration, so it is
    # not a hand edit (citation_site.derived_parent). A narrowed verdict only rejects
    # the sites it names, so its other citations are correctly left alone, unreported.
    emitted = _emitted_citation_sites(set(targets))
    hand = {}
    for qid, target in targets.items():
        if (target or {}).get("sites"):
            continue
        reached = ed.reached.get(qid, set())
        left = sorted(s for s in emitted.get(qid, set())
                      if s not in reached and CS.derived_parent(s) not in reached)
        if left:
            hand[qid] = left

    # A site that reached no citation is the one failure mode this abstraction adds:
    # the two ends name a claim differently and the demotion quietly does nothing. Say
    # so, loudly, rather than reporting a successful run that changed nothing. A missed
    # site the emitted data knows is hand-authored (edit it by hand); one it does not
    # know is a spelling to check against citation_site.py.
    asked = {x for t in targets.values() for x in (t or {}).get("sites", [])}
    missed = sorted(asked - ed.hit_sites)
    known = {s for sites in emitted.values() for s in sites}
    unreachable = sorted(set(targets) - ed.seen - set(hand))
    print(f"removed {len(ed.removed)} source(s), replaced {len(ed.replaced)}"
          + (f", rejected {len(ed.rejected)} replacement(s) as not verbatim on the page"
             if ed.rejected else "")
          + (f", pruned {pruned} projection pick(s) so a rebuilt worklist cannot "
             f"re-apply them" if pruned else "")
          + (" (dry run, nothing written)" if args.dry_run else ""))
    for msg in ed.refused:
        print(f"  [refused] {msg}")
    for qid, sites in sorted(hand.items()):
        print(f"  [hand-edit] {qid}: still cited at {len(sites)} emitted site(s) no "
              f"machine-writable file addresses; edit them by hand:")
        for site in sites:
            print(f"    {site}")
    if missed:
        hand_sites = [s for s in missed if s in known]
        unknown = [s for s in missed if s not in known]
        if hand_sites:
            print(f"{len(hand_sites)} citation site(s) matched nothing because no "
                  f"machine-writable file addresses them; edit by hand:")
            for site in hand_sites:
                print(f"  {site}")
        if unknown:
            print(f"{len(unknown)} citation site(s) matched nothing (check the spelling "
                  f"against citation_site.py):")
            for site in unknown:
                print(f"  {site}")
    if unreachable:
        # Hand-authored, so reported with enough to grep for rather than rewritten.
        print(f"{len(unreachable)} quote(s) live in hand-authored Python; edit them "
              f"by hand (grep tools/data_generators/):")
        for qid in unreachable:
            q = quotes.get(qid)
            if not q:
                print(f"  {qid}  no longer emitted and in no machine-writable file")
                continue
            print(f"  {qid}  {q.get('corpus')} p.{q.get('page')}  "
                  f"{(q.get('quote') or '')[:70]!r}")


if __name__ == "__main__":
    main()
