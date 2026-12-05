#!/usr/bin/env python
"""Build the ``receptor_effect`` worklist: candidate sentences per (owner, effect).

Fetch / candidate-extraction half of the usual four-step pipeline (see CLAUDE.md
"Drugs"), and it states **no verdict**: per receptor / non-receptor target it lists,
indexed, every sentence that names the owner AND hits an effect keyword
(:data:`EFFECT_KEYWORDS`), from

* Stahl's Essential Psychopharmacology (corpus #3 ``stahl_essential``, primary);
* the owner's own stored English Wikipedia article (corpus #9 ``wikipedia_pharm``,
  fallback; only articles already under ``data_sources/wikipedia/pages/``);
* the owner's GtoPdb function page (corpus #23 ``gtopdb_function``, written by
  ``fetch_gtopdb_function.py``): every statement line hitting a keyword, a row whose
  species GtoPdb states offered only when human (``fetch_gtopdb_function.offerable``),
  the species carried onto the candidate. Appended last, so adding the corpus never
  shifts an index the judged file already answers by;
* the abstracts the owner's Europe PMC effect search read (corpus #17 ``europepmc``,
  ``fetch_europepmc.py --effect-search``, only for an owner with no effect node yet):
  each sentence naming the owner and hitting a keyword. Appended after GtoPdb, then
  the hand-found papers :data:`EFFECT_PAPERS` routes to the owner, read the same way.

Each candidate carries the effect ids its keywords hit, so the LLM pass (answering by
index into ``tools/generated_cache/receptor_effects_judged.json``) and the applier
(``tools/sourcing/apply_receptor_effects.py``) can both check an effect was actually
offered for the sentence. Sentence splitting, owner aliases and the article lookup are
reused from ``fetch_classification_worklist`` (same corpora, same gotchas).

Usage (from the repo root)::

    python tools/fetch/fetch_receptor_effects.py
    python tools/fetch/fetch_receptor_effects.py --only h1,5ht2a

Stdlib only, offline; author-side (needs the gitignored ``data_sources/`` trees).

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import fetch_classification_worklist as cls  # noqa: E402 (sentences, stahl_sentences, aliases)
from lib.page_file import page_path, read_page  # noqa: E402 (refuses a path-like page)
from lib.corpora import wikipedia as wikistore  # noqa: E402 (slug_of)
import fetch_demographics as demog  # noqa: E402 (abstract_lines)
import fetch_europepmc as epmc  # noqa: E402 (EFFECT_SEARCH_LEDGER)
import fetch_gtopdb_function as gfunc  # noqa: E402 (RAW, offerable)
import fetch_papers  # noqa: E402 (PAPERS, corpus #25)
from lib.corpora import papers  # noqa: E402 (sentences)
from lib import target_aliases  # noqa: E402
from data_generators.receptor_effects import RECEPTOR_EFFECTS  # noqa: E402
from data_generators.unknown import effects_site  # noqa: E402
from lib import worklist_io  # noqa: E402
from lib.worklist_io import merge_scoped  # noqa: E402

OUT_PATH = ROOT / "tools" / "generated_cache" / "receptor_effects_worklist.json"

# effect -> the words a sentence must carry to be offered for it. Recall over precision:
# the LLM pass discards a weak hit, a sentence never offered can never be picked.
EFFECT_KEYWORDS: dict[str, re.Pattern[str]] = {k: re.compile(v, re.I) for k, v in {
    "sedation": r"sedat|somnolen|drows|sleepiness",
    "weight_gain": r"weight gain|gain weight|weight-gain|obesity",
    "appetite_increase": r"appetite|hyperphag|food intake|hunger",
    "orthostatic_hypotension": r"orthostatic|postural hypotension|hypotension",
    "dizziness": r"dizzi",
    "hallucinations": r"hallucinat|psychotomimetic|psychedelic",
    "prolactin_elevation": r"prolactin|galactorrh|amenorrh",
    "extrapyramidal_symptoms": r"extrapyramidal|\bEPS\b|parkinsonism|\bDIP\b|dystoni",
    "tardive_dyskinesia": r"tardive",
    "akathisia": r"akathisia",
    "anticholinergic_cognitive": (r"memory (?:impair|problem|disturb|loss|deficit)|"
                                  r"cognitive (?:impair|dysfunction|side effect|blunting|deficit)|"
                                  r"confusion|delirium"),
    "dry_mouth": r"dry mouth|xerostomia|hyposaliv",
    "hypersalivation": r"hypersaliv|sialorrh|drool|ptyalism|salivation",
    "constipation": r"constipat",
    "blurred_vision": r"blurred vision|blurr",
    "mydriasis": r"mydriasis|mydriatic|pupil(?:lary)? dilat|dilat\w* (?:of )?(?:the )?pupil",
    "miosis": r"\bmiosis|miotic|pupil(?:lary)? constrict|constrict\w* (?:of )?(?:the )?pupil|pinpoint pupil",
    "urinary_retention": r"urinary retention",
    "nausea": r"nausea|vomit|emesis",
    "sexual_dysfunction": r"sexual",
    "insomnia": r"insomnia",
    "anxiety": r"\banxiety|agitation|jitter",
    "euphoria": r"euphori|abuse|addict|reinforc",
    "dysphoria": r"dysphori",
    "respiratory_depression": r"respiratory depression|respiration",
    "seizures": r"seizure|convuls",
    "psychosis": r"psychosis|psychotic",
    # Abstracts abbreviate it once defined: a case-sensitive "DP" (judge drops a stray hit).
    "delusional_parasitosis": r"delusional parasitosis|delusional infestation|ekbom|(?-i:\bDP\b)",
    "cardiovascular": (r"tachycardia|heart rate|blood pressure|hypertension|"
                       r"positive(?:ly)? (?:inotropic, )?chronotrop"),
    "cardiac_valvulopathy": r"valvulopath|valvular|heart valve|fibros",
    "antiemetic": r"anti-?emetic|nausea|vomit|emesis",
    "anticonvulsant": r"anticonvuls|anti-?epilep|antiseizure|epilep|seizure",
    "anxiolytic": r"anxiolytic|anti-?anxiety|anxiety",
    "antidepressant": r"antidepress|depressi",
    "antipsychotic": r"antipsychotic|schizophreni|psychosis|psychotic",
    "antiparkinsonian": r"parkinson",
    "analgesia": r"analges|nocicept|\bpain",
    "antimigraine": r"migraine|triptan|cluster headache",
    "appetite_decrease": r"satiety|anorec|anorexi|appetite|weight loss|food intake|obesity",
    "pro_cognitive": r"cognit|memory|learning|attention",
    "sleep_promotion": r"sleep|hypnotic|insomnia",
    "circadian_shift": r"circadian|phase.shift|jet lag|sleep-wake",
    "wakefulness": r"wakeful|arousal|alertness|narcolep|vigilance|awake|(?-i:\bW\b)",
    # REM / slow-wave sleep: a direction word near the stage, either order ("REMS" and
    # "SWS" are Monti 2011's abbreviations).
    "rem_suppression": (r"(?:reduc|suppress|decreas|inhibit|abolish|delay)\w*[^.;]{0,60}"
                        r"\bREMS?\b|\bREMS?\b[^.;]{0,40}(?:suppress|reduc|decreas)"),
    "rem_increase": (r"(?:increas|enhanc|promot|facilitat)\w*[^.;]{0,60}\bREMS?\b|"
                     r"\bREMS?\b[^.;]{0,40}(?:increas|rebound)"),
    "sws_increase": (r"(?:increas|enhanc|promot)\w*[^.;]{0,60}(?:\bSWS\b|slow[- ]wave sleep|"
                     r"deep sleep|\bN3\b|NREM)"),
    "sws_decrease": (r"(?:reduc|decreas|suppress)\w*[^.;]{0,60}(?:\bSWS\b|slow[- ]wave sleep|"
                     r"deep sleep|\bN3\b|NREM)"),
    "hypothermia": r"hypotherm|body temperature|thermoreg",
    "bradycardia": r"bradycard|heart rate|chronotrop",
    "bronchodilation": r"bronchodilat|bronch|asthma|airway",
    "bronchoconstriction": r"bronchoconstrict|bronchospas",
    "gastric_acid_reduction": r"gastric acid|acid secretion|peptic|ulcer|heartburn|reflux",
    "gastric_acid_increase": r"gastric acid|acid secretion",
    "vasoconstriction": r"vasoconstrict|contraction of (?:\w+ ){0,4}(?:arter|vein)",
    "vasodilation": r"vasodilat|vasorelax",
    "bladder_relaxation": r"bladder relax|detrusor relax|overactive bladder",
    # A contraction counts only beside a gut word (GtoPdb rows read "Contraction. |
    # tissue: Esophageal smooth muscle."), so vascular contractions stay out.
    "gi_spasm": (r"cramp|spasm|colic|contraction.{0,80}(?:intestin|gut\b|colon|ileum|"
                 r"(?:o)?esophag|gastr|stomach)"),
    "antispasmodic": (r"antispasmod|spasmoly|(?:reduc|inhibit)\w* (?:[\w-]+ ){0,3}"
                      r"contractions"),
    "gi_motility": (r"gastric emptying|peristal|prokinetic|gut motility|"
                    r"gastrointestinal motility|colonic transit"),
    "muscle_weakness": r"weakness|paraly|myasthen|neuromuscular block",
    "exaggerated_startle": r"startle|hyperekplex",
    "night_blindness": r"night blind|nyctalop",
    "itch": r"\bitch|prurit",
    "antipruritic": r"\bitch|prurit",
    "ataxia": r"ataxi",
}.items()}
assert set(EFFECT_KEYWORDS) == set(RECEPTOR_EFFECTS), "keyword table out of sync"

# Family names prose uses for a subtype we model separately: Stahl writes "α1 antagonism",
# never "α1A". A quote about the α1 family is offered for each α1 subtype (each IS an α1
# receptor); the alias pattern keeps "α1" from matching "α1A". Local on purpose, like
# ``fetch_classification_worklist.PROSE_ALIASES``.
FAMILY_ALIASES: dict[str, list[str]] = {
    "alpha1a": ["α1"], "alpha1b": ["α1"], "alpha1d": ["α1"],
}
# Owners whose only aliases are a bare transmitter name ("glutamate"): every sentence
# about the transmitter would be offered as one about the receptor group.
SKIP_OWNERS = {"glutamate"}

# owner id -> hand-found Europe PMC papers (each in fetch_europepmc.PAPERS, with the claim
# it was added for) whose abstract states an effect of that owner, read whether or not the
# owner already has an effect node (unlike the effect-search ledger).
EFFECT_PAPERS: dict[str, tuple[str, ...]] = {
    "a2a": ("34308528",),
    "dat": ("17134847",),
    "m2": ("42090293",),
    "m3": ("42090293", "38570081"),
}
assert all(p in epmc.PAPERS for ps in EFFECT_PAPERS.values() for p in ps), \
    "EFFECT_PAPERS names a PMID missing from fetch_europepmc.PAPERS"


def effect_hits(line: str) -> list[str]:
    """The effect ids whose keywords ``line`` carries, in vocabulary order."""
    return [e for e, rx in EFFECT_KEYWORDS.items() if rx.search(line)]


def owners() -> dict[str, dict]:
    """``{id: {kind, name, wikipedia}}`` for every receptor and non-receptor target."""
    out: dict[str, dict] = {}
    for line in (ROOT / "public/data/receptors.jsonl").read_text("utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = {"kind": "receptor", "name": r["name"],
                            "wikipedia": r.get("wikipedia", "")}
    meta = json.loads((ROOT / "public/data/meta.json").read_text("utf-8"))
    for tid, t in meta["drug_targets"].items():
        if isinstance(t, dict) and tid not in out:
            out[tid] = {"kind": "target", "name": t["name"],
                        "wikipedia": t.get("wikipedia", "")}
    return out


def gtopdb_candidates(oid: str, hits, key: str) -> list[dict]:
    """The owner's offerable GtoPdb function lines hitting a cue (``[]`` without a page).

    The page is about the owner alone, so no alias match is needed (unlike the prose)."""
    raw = page_path(gfunc.RAW, oid, ".json")
    if not raw.exists():
        return []
    payload = json.loads(raw.read_text("utf-8"))
    out = []
    for item in payload.get("lines") or []:
        hit = hits(item["line"]) if gfunc.offerable(item) else None
        if hit:
            c = {"corpus": "gtopdb_function", "page": payload["target_id"],
                 "line": item["line"], key: hit}
            if item.get("species"):
                c["species"] = item["species"]
            out.append(c)
    return out


def europepmc_candidates(pmids, rx, hits, key: str) -> list[dict]:
    """The abstract sentences of the papers the owner's Europe PMC effect search read
    (``fetch_europepmc.py --effect-search``) that name the owner AND hit a cue. An
    abstract is about many things, so unlike the owner's own GtoPdb page its sentence
    must name the owner. Appended last, so the corpus never shifts an answered index."""
    out = []
    for pmid in pmids if rx else ():
        for line in demog.abstract_lines(pmid):
            hit = hits(line) if rx.search(target_aliases.fold(line)) else None
            if hit:
                out.append({"corpus": "europepmc", "page": pmid, "line": line, key: hit})
    return out


def paper_candidates(rx, hits, key: str) -> list[dict]:
    """The sentences of every full-text paper (corpus #25, ``fetch_papers.PAPERS``) that
    name the owner AND hit a cue, each with its PDF page (``pdf_page``, for the picker
    and the species reading). Appended after every other corpus, so a new paper never
    shifts an answered index."""
    out = []
    for paper in fetch_papers.PAPERS if rx else ():
        for pdf_page, line in papers.sentences(paper):
            hit = hits(line) if rx.search(target_aliases.fold(line)) else None
            if hit:
                out.append({"corpus": "papers", "page": paper, "pdf_page": pdf_page,
                            "line": line, key: hit})
    return out


def owner_names(oid: str, aliases: dict[str, list[str]],
                family: dict[str, list[str]] | None = None) -> list[str]:
    """The names a prose sentence must use for it to be about ``oid``."""
    return ((aliases.get(oid) or []) + cls.PROSE_ALIASES.get(oid, [])
            + (FAMILY_ALIASES if family is None else family).get(oid, []))


def candidates(oid: str, owner: dict, stahl: list[tuple[int, str]],
               aliases: dict[str, list[str]], hits=None, key: str = "effects",
               family: dict[str, list[str]] | None = None,
               epmc_read: list[str] = ()) -> list[dict]:
    """Indexed candidate sentences for one owner: Stahl Essential first, then its article.
    ``hits(line)`` returns the cue ids a sentence carries (stored under ``key``)."""
    hits = hits or effect_hits
    out: list[dict] = []
    names = owner_names(oid, aliases, family)
    rx = target_aliases.alias_regex(names) if names else None
    for page, line in stahl:
        if rx and rx.search(target_aliases.fold(line)):
            hit = hits(line)
            if hit:
                out.append({"corpus": "stahl_essential", "page": page, "line": line,
                            key: hit})
    slug = wikistore.slug_of(owner["wikipedia"]) if owner["wikipedia"] else ""
    slug = cls.PAGE_ALIASES.get(slug, slug)
    text = read_page(cls.WIKI_PAGES, slug) if slug else None
    if text is not None:
        for line in cls.sentences(text):
            hit = hits(line)
            if hit:
                out.append({"corpus": "wikipedia_pharm", "page": slug, "line": line,
                            key: hit})
    out += gtopdb_candidates(oid, hits, key)
    out += europepmc_candidates(epmc_read, rx, hits, key)
    out += paper_candidates(rx, hits, key)
    seen: set[tuple] = set()
    return [c for c in out if not ((c["corpus"], c["line"]) in seen
                                   or seen.add((c["corpus"], c["line"])))]


def build(only: set[str] | None = None, hits=None, key: str = "effects",
          owner_kinds: tuple[str, ...] = ("receptor", "target"),
          family: dict[str, list[str]] | None = None) -> dict:
    """``{"owners": {id: {kind, name, wikipedia, candidates}}}`` for every owner whose
    kind is in ``owner_kinds`` and that has at least one candidate. ``hits`` / ``key``
    pick the cue table (default: the clinical-effect keywords, stored under
    ``effects``); ``fetch_release_modulation`` reuses this with its own cues."""
    stahl = cls.stahl_sentences()
    aliases = target_aliases.aliases_by_target()
    # The Europe PMC effect search (an owner-level UNKNOWN leg) is about effects only.
    ledger = (json.loads(epmc.EFFECT_SEARCH_LEDGER.read_text("utf-8"))
              if hits is None and epmc.EFFECT_SEARCH_LEDGER.exists() else {})
    work = {}
    for oid, owner in owners().items():
        if (only and oid not in only) or oid in SKIP_OWNERS or owner["kind"] not in owner_kinds:
            continue
        read = (ledger.get(effects_site(owner["kind"], oid)) or {}).get("read", [])
        if hits is None:
            read = list(read) + [p for p in EFFECT_PAPERS.get(oid, ()) if p not in read]
        cands = candidates(oid, owner, stahl, aliases, hits or effect_hits, key, family,
                           read)
        if cands:
            work[oid] = {**owner, "candidates": cands}
    return {"owners": work}


def run_cli(doc: str, out_path: Path, builder=build) -> int:
    """The shared ``--only`` / ``--out`` command line: build, merge a scoped run into the
    existing worklist, write it."""
    ap = argparse.ArgumentParser(description=doc,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated receptor/target ids to scope the scan to")
    ap.add_argument("--out", type=Path, default=out_path, help="worklist output path")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",") if d.strip()} if args.only else None
    wl = builder(only)
    if only and args.out.exists():
        wl = merge_scoped(json.loads(args.out.read_text("utf-8")), wl, "owners",
                          order=owners())  # every builder sharing this CLI walks owners()
    worklist_io.write(args.out, wl, name=out_path)
    n = sum(len(v["candidates"]) for v in wl["owners"].values())
    print(f"[ok] wrote {args.out}: {len(wl['owners'])} owners, {n} candidates")
    return 0


def main() -> int:
    return run_cli(__doc__, OUT_PATH)


if __name__ == "__main__":
    raise SystemExit(main())
