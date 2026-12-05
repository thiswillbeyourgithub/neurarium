#!/usr/bin/env python
"""Build the time-to-peak (Tmax) worklist from the four corpora already on disk.

The simulation gives **every** drug one assumed 2 h time-to-peak (``TMAX_HOURS`` in
``js/sim-model.js``), so a drug that peaks in 20 minutes and one that peaks in 8 hours
draw the same plasma curve. Tmax is the per-drug fact that fixes it, and it is the only
piece of the missing pharmacokinetics that is actually sourceable (see
``docs/SOURCING_GAPS.md``: the rest of the chain to a real concentration needs Kp,uu,
which has no open source at all).

This is the fetch / candidate-extraction half of the usual four-step pipeline, and it
states **no verdict of its own**: it offers, per drug, every line of the drug's own
pages that names a peak AND carries a duration, already confirmed verbatim on a real
page, and leaves the choosing to the LLM pass that reads
``tools/generated_cache/tmax_worklist.json``. Four corpora are scanned, because none
covers the roster alone (measured over 301 drugs: Wikipedia prose reaches 102, Stahl 13,
and 190 state it nowhere, which is what the labels are here for):

* **#9 ``wikipedia_pharm``** (``page`` = the article slug), the drug's own stored
  English article, which states it as prose ("reaches peak levels after 1.0 to 2.5
  hours"). Every roster article is already stored, so this pass is fully offline.
* **#1 ``stahl``** (``page`` = a page number), the monograph's Pharmacokinetics
  bullets, which state it on the newer monographs only.
* **#14 ``dailymed``** (``page`` = a label set id), the US prescribing label's
  pharmacokinetics section, which states a Tmax for essentially every oral drug
  marketed in the US and is what reaches the drugs the two above miss. Stored by
  ``tools/fetch/fetch_dailymed.py``, which picks one label per drug; this pass only
  reads what that fetcher put on disk, so it stays offline too.
* **#16 ``bdpm``** (``page`` = a CIS code), the French summary of product
  characteristics (RCP) section 5.2, in French, stored by ``tools/fetch/fetch_bdpm.py``
  (one product per drug, like the labels above). It reaches the European-only drugs no
  US label exists for; its lines are parsed by ``durations_in_fr``.
* **#17 ``europepmc``** (``page`` = a PMID), human PK study abstracts (+ open-access full
  text) routed per drug by ``fetch_europepmc.PK_PAPERS``, offered last; parsed by
  ``durations_in_abstract``.

The drugbox is deliberately NOT read. It has no Tmax row at all, and its ``Onset of
action`` row is a different fact: on 60 of its 76 rows it is the clinical onset
(alprazolam's "30-60 minutes" is when it works, not when it peaks), so taking that row
would publish onset as peak. Only a row explicitly annotated as a peak is a Tmax, and
those 16 come through the prose scan anyway, as the flattened table line.

Each candidate is pre-parsed into every ``{hours, hours_max?}`` duration it contains
(reusing ``fetch_pharmacokinetics.parse_duration``'s unit table), because the applier
gates the judged number against the durations actually present in the quote: the LLM's
job is to pick WHICH line is the drug's own oral time-to-peak, never to compute a
number.

Usage (from the repo root)::

    python tools/fetch/fetch_tmax.py                  # -> the worklist
    python tools/fetch/fetch_tmax.py --only olanzapine,fluoxetine

Stdlib only; author-side (needs the gitignored ``data_sources/`` trees).

Built with the help of Claude Code.
"""
import argparse
import functools
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent           # repo root
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))

from lib import drugs_io                                                 # noqa: E402
from lib import stahl_index                                              # noqa: E402 (the one INDEX.md reader)
from lib.page_file import page_file, page_path, read_page, read_page_file  # noqa: E402 (refuses a path-like page)
from lib import worklist_io  # noqa: E402
from lib.corpora import wikipedia as wikistore                            # noqa: E402 (page_for)
from lib.parse.durations import (PEAK_RE, durations_in, durations_in_abstract,  # noqa: E402
                                 durations_in_fr, durations_for, sentences)
import fetch_pharmacokinetics as pk                              # noqa: E402 (spans, units)
import fetch_papers  # noqa: E402 (PAPERS)
import fetch_europepmc as epmc  # noqa: E402 (PK_PAPERS, PAGES_DIR)
from lib.corpora import papers  # noqa: E402 (sentences)

OUT_PATH = ROOT / "tools" / "generated_cache" / "tmax_worklist.json"
DAILYMED_PAGES = ROOT / "data_sources" / "dailymed" / "pages"
DAILYMED_LABELS = ROOT / "tools" / "generated_cache" / "dailymed_labels.json"

BDPM_PAGES = ROOT / "data_sources" / "bdpm" / "pages"
BDPM_LABELS = ROOT / "tools" / "generated_cache" / "bdpm_labels.json"

# Each fetcher's drug -> chosen-label map, read once per process (the worklist walks
# every drug, and the maps are small).
_LABELS: dict[Path, dict] = {}


# A candidate line longer than this is a paragraph the page happens to hold on one
# line, not a sentence: it would make a quote nobody can check by eye.
MAX_LINE = 400


def candidates_in(text: str, corpus: str, page, pattern=PEAK_RE,
                  durations=durations_in, values=None) -> list[dict]:
    """Every ``pattern``-naming, duration-carrying candidate of one page, deduplicated.

    ``pattern`` names the fact the line must be about (a peak here, a half-life for
    ``fetch_half_life.py``, which reuses this whole scan); ``durations`` parses the
    page's language (``durations_in_fr`` for a French RCP). ``values`` (a line ->
    list callable) replaces the duration filter for a fact that is not a duration
    (``fetch_excretion.py``: the vocabulary values a line names), stored as ``named``.
    """
    return scan_lines(sentences(text), corpus, page, pattern, durations, values)


def scan_lines(lines, corpus: str, page, pattern=PEAK_RE, durations=durations_in,
               values=None, extra=None) -> list[dict]:
    """:func:`candidates_in` over already-split ``lines``; ``extra(line)`` adds keys to
    each candidate (a paper's ``pdf_page``)."""
    out: list[dict] = []
    seen: set[str] = set()
    for s in lines:
        if len(s) > MAX_LINE or s in seen or not pattern.search(s):
            continue
        found = (values or durations)(s)
        if not found:
            continue
        seen.add(s)
        out.append({"corpus": corpus, "page": page, "line": s,
                    "named" if values else "durations": found, **(extra(s) if extra else {})})
    return out


def wikipedia_candidates(drug: dict, pattern=PEAK_RE, values=None) -> list[dict]:
    """Candidates from the drug's own stored English article (corpus #9)."""
    path = wikistore.page_for(drug)
    if not path or not os.path.exists(path):
        return []
    slug = os.path.splitext(os.path.basename(path))[0]
    return candidates_in(read_page_file(path), "wikipedia_pharm", slug, pattern,
                         values=values)


def stahl_candidates(drug: dict, spans: dict, pattern=PEAK_RE, values=None) -> list[dict]:
    """Candidates from the drug's Stahl monograph span (corpus #1)."""
    span = spans.get(pk._norm_name(drug.get("name") or ""))
    if not span:
        return []
    out: list[dict] = []
    for page in range(span[0], span[1] + 1):
        path = page_path(stahl_index.PAGES, page)
        if path.exists():
            out += candidates_in(read_page_file(path),
                                 "stahl", page, pattern, values=values)
    return out


def _label_candidates(drug: dict, labels_path: Path, key: str, pages: Path,
                      corpus: str, pattern, durations=durations_in, values=None
                      ) -> list[dict]:
    """Candidates from the one label page a corpus fetcher chose for this drug.

    The choice is whichever entry the fetcher recorded in its ``*_labels.json``
    (``fetch_dailymed.py`` / ``fetch_bdpm.py``), so it is made once, reviewably, in the
    fetcher rather than re-litigated here. ``key`` names the page id field.
    """
    page, path = label_page(drug, labels_path, key, pages)
    if not path:
        return []
    return candidates_in(read_page_file(path),
                         corpus, page, pattern, durations, values)


def label_page(drug: dict, labels_path: Path, key: str, pages: Path):
    """``(page id, path)`` of the label page a corpus fetcher chose for this drug, or
    ``(page id or None, None)`` when it has none stored."""
    if labels_path not in _LABELS:
        _LABELS[labels_path] = (json.loads(labels_path.read_text(encoding="utf-8"))
                                if labels_path.exists() else {})
    page = (_LABELS[labels_path].get(drug["id"]) or {}).get(key)
    path = page_file(pages, page)
    return page, (path if path and path.exists() else None)


def bdpm_candidates(drug: dict, pattern=PEAK_RE, values=None) -> list[dict]:
    """Candidates from the drug's stored French RCP section 5.2 (corpus #16)."""
    return _label_candidates(drug, BDPM_LABELS, "cis", BDPM_PAGES, "bdpm", pattern,
                             durations_in_fr, values)


def dailymed_candidates(drug: dict, pattern=PEAK_RE, values=None) -> list[dict]:
    """Candidates from the drug's stored US prescribing label (corpus #14)."""
    return _label_candidates(drug, DAILYMED_LABELS, "setid", DAILYMED_PAGES, "dailymed",
                             pattern, values=values)


def duration_parser(corpus: str, page) -> callable:
    """The duration parser for a quote off ``page`` of ``corpus``: a held paper routed to
    a drug (``drugs`` in ``fetch_papers.PAPERS``) is a PK study written like an abstract
    ("10.99 h"), so it reads as Europe PMC does; else ``durations_for(corpus)``."""
    if corpus == "papers" and fetch_papers.PAPERS.get(page, {}).get("drugs"):
        return durations_in_abstract
    return durations_for(corpus)


@functools.lru_cache(maxsize=None)
def _paper_sentences(key: str) -> tuple[tuple[int, str], ...]:
    return tuple(papers.sentences(key))


def papers_candidates(drug: dict, name: re.Pattern | None, pattern=PEAK_RE,
                      values=None, titled: bool = False, routed: bool = False) -> list[dict]:
    """Candidates from the held full-text papers (corpus #25, ``page`` = paper key) whose
    sentence names the drug (its unique INN, whole word: ``nortropatepine`` is not
    tropatepine), papers in ``fetch_papers.PAPERS`` order. A paper is about whatever it
    names, unlike a drug's own article or label, hence the name filter.

    ``titled`` also offers every sentence of a paper whose title names the drug, since
    a single-drug study states its figures without repeating the name ("The
    bioavailability was 76.1 ± 24%" in "Pharmacokinetics of Tropatepine ..."). Opt-in:
    turning it on for an existing pass would shift that pass's judged indices.

    A paper whose ``drugs`` lists the drug is a study OF it (hand-routed, like
    ``fetch_europepmc.PK_PAPERS``, and the only way in for a paper naming it by another
    INN: trimeprazine is alimemazine): ``routed=True`` offers every sentence of exactly
    those papers, ``routed=False`` skips them, so no sentence is offered twice. Each paper is parsed by
    :func:`duration_parser`, the same one the stored-figure guard re-reads it with."""
    out: list[dict] = []
    for key, paper in fetch_papers.PAPERS.items():
        if (drug["id"] in paper.get("drugs", ())) != routed:
            continue
        if name is None and not routed:
            continue
        whole = routed or (titled and bool(name.search(paper.get("title") or "")))
        rows = [(pg, s) for pg, s in _paper_sentences(key) if whole or name.search(s)]
        pdf_page = dict((s, pg) for pg, s in reversed(rows))
        out += scan_lines([s for _, s in rows], "papers", key, pattern,
                          duration_parser("papers", key), values,
                          extra=lambda s: {"pdf_page": pdf_page[s]})
    return out


def europepmc_candidates(drug: dict, pattern=PEAK_RE, values=None,
                         pages: Path | None = None) -> list[dict]:
    """Candidates from the drug's routed Europe PMC studies (corpus #17, ``page`` = PMID),
    in ``fetch_europepmc.PK_PAPERS`` order: the abstract, plus the open-access full text
    when the page holds one. The routing is the name filter (a PK study of tianeptine
    writes "tmax = 0.94 +/- 0.47 h" without repeating the name), so a figure about a
    metabolite or another drug in the same paper is offered too and left to the pick.
    The page's header block (title + ``key: value`` lines, up to the first blank line) is
    dropped, so a title is never offered as a quote. Parsed by ``durations_in_abstract``
    (the bare "h", a mean before its spread, "2.1 and 2.6 h" as two figures)."""
    out: list[dict] = []
    for pmid in epmc.PK_PAPERS.get(drug["id"], ()):
        text = read_page(pages or epmc.PAGES_DIR, pmid)
        if text:
            out += candidates_in(text.partition("\n\n")[2], "europepmc", pmid, pattern,
                                 durations_in_abstract, values)
    return out


def build(only: set[str] | None = None, pattern=PEAK_RE, skip=None, values=None,
          titled: bool = False) -> dict[str, dict]:
    """The worklist: ``drug id -> {name, candidates[]}``, drugs with none omitted.

    ``skip(drug)`` true leaves a drug out (a fact another pass already owns);
    ``values`` is passed to :func:`candidates_in`, ``titled`` to
    :func:`papers_candidates`.
    """
    spans = pk.load_index() if stahl_index.INDEX.exists() else {}
    names = drugs_io.unique_name_patterns(drugs_io.load_drugs())
    worklist: dict[str, dict] = {}
    for drug in drugs_io.load_drugs():
        if only and drug["id"] not in only:
            continue
        if skip and skip(drug):
            continue
        # The article first: it is where this fact overwhelmingly lives, so the judged
        # index usually lands on candidate 0 and a Stahl line only corroborates it.
        # The label comes last for the same reason and not because it is weaker: it is
        # the primary source, but it is also the verbose one (a whole 12.3 section),
        # and putting it first would push the one-sentence answers down the list.
        cands = (wikipedia_candidates(drug, pattern, values)
                 + stahl_candidates(drug, spans, pattern, values)
                 + dailymed_candidates(drug, pattern, values)
                 + bdpm_candidates(drug, pattern, values)
                 # Held papers last, so a newly held paper never shifts a judged index.
                 + papers_candidates(drug, names.get(drug["id"]), pattern, values,
                                     titled)
                 # Routed Europe PMC studies after them, for the same reason.
                 + europepmc_candidates(drug, pattern, values)
                 # Held papers routed to the drug last of all, likewise.
                 + papers_candidates(drug, names.get(drug["id"]), pattern, values,
                                     routed=True))
        if cands:
            worklist[drug["id"]] = {"name": drug.get("name") or drug["id"],
                                    "candidates": cands}
    return worklist


def write_worklist(worklist: dict, out: Path, what: str, name: Path = OUT_PATH,
                   only: set[str] | None = None) -> None:
    """Write a worklist (in the format of the cache ``name``) and print its per-corpus
    candidate counts. A scoped build (``only``) is merged into the existing ``out``, so
    the other drugs' candidates, which their judged picks index into, survive, each
    drug at its roster place (every builder writing through here walks the roster)."""
    if only:
        worklist = worklist_io.merge_scoped_ids(
            worklist_io.read(out, required=False, default={}), worklist, only,
            order=drugs_io.roster_ids())
    worklist_io.write(out, worklist, name=name)
    n_cand = sum(len(v["candidates"]) for v in worklist.values())
    by_corpus: dict[str, int] = {}
    for v in worklist.values():
        for c in v["candidates"]:
            by_corpus[c["corpus"]] = by_corpus.get(c["corpus"], 0) + 1
    total = len(drugs_io.load_drugs())
    shown = worklist_io.shown(out.resolve(), ROOT)
    print(f"[ok] wrote {shown}: {len(worklist)} of {total} drugs "
          f"offer {what} line ({n_cand} candidates)")
    for corpus, n in sorted(by_corpus.items()):
        print(f"  {corpus:<18} {n}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated drug ids to scope the scan to")
    ap.add_argument("--out", type=Path, default=OUT_PATH, help="worklist output path")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",") if d.strip()} if args.only else None

    write_worklist(build(only), args.out, "a time-to-peak", only=only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
