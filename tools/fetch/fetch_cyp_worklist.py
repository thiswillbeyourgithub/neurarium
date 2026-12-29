#!/usr/bin/env python
"""Build the cytochrome-P450 worklist: candidate sentences for an LLM to judge.

The fetch / candidate-extraction half of the LLM-extract + quote-gate + judge pipeline
for the ``drug_enzymes`` node kind, mirroring ``fetch_pharmacokinetics.py`` and
``fetch_brand_names.py``.

Why this exists
---------------
The two older passes (``fetch_cyp.py`` over Stahl, ``lib/corpora/wikipedia.py`` over
Wikipedia) decide the role themselves, from regular expressions. For Stahl that is
defensible: its ``Pharmacokinetics`` block is a telegraphic bullet list whose shape is
nearly a grammar ("Substrate for CYP2D6", "Inhibits CYP2C19"). For **Wikipedia prose it
is not**, and the machinery that accumulated there (a negation veto, two victim-frame
vetoes, a head-only subject test, a coordination rule, a positional two-role split) is
that mismatch made visible. A regex cannot see that "inhibitors" is a plural noun here
and a verb's object there, nor that the "it" opening a follow-up sentence is the drug
the paragraph is about.

So this script decides **nothing**. It asks one deterministic question of every line,
"does it name an isoform the dataset models", and hands what survives to a judge.

The candidate is the quote
--------------------------
Every candidate is confirmed **verbatim on its own page here**, under
``lib.quote_match.normalize_for_match`` (the same normalizer the gate uses), and is offered
to the judge under a stable index ``n``. The judge answers with that index, never with a
string, so it cannot paraphrase a quote into existence: the worst it can do is pick the
wrong true sentence. ``apply_cyp_sources.py`` re-gates anyway (a judge that edits a
string must fail loudly, not silently).

Each candidate carries the nearest preceding heading, because the same sentence means
different things in different sections and the judge is given no other context (see
CLAUDE.md, "Where a quote sits").

Four corpora, one worklist, because they ask the judge the same question:

* **Stahl** (corpus #1): the drug's ``Pharmacokinetics`` answer from the structured
  dump, split into bullets, each resolved to the page file that holds it verbatim.
* **Wikipedia** (corpus #9): the stored English article, its drugbox ``Metabolism |``
  row plus every sentence of prose naming a modeled isoform. Reference-list lines are
  skipped: a cited paper's title states a role the article is not asserting here.
* **DailyMed** (corpus #14): the stored US prescribing label's pharmacokinetics
  sections, every sentence naming a modeled isoform. Labels often state the fraction
  metabolized in words ("primarily", "mainly"), which is what the ``drug_enzyme_strength``
  gap pass needs.
* **Europe PMC** (corpus #17): the drug's routed human PK studies
  (``fetch_europepmc.PK_PAPERS``), every sentence naming a modeled isoform. A DDI
  study mostly states its probe drugs' kinetics rather than the drug's own roles,
  which is what the judge is for.

Output: ``tools/generated_cache/cyp_worklist.json``, committed beside the judged file it
feeds (like ``pk_worklist.json`` and ``brand_worklist.json``) so a reviewer can see what
the judge was shown, not only what it answered. Rebuilding it needs the author-side
corpora; applying the judged file does not.

Usage (from the repo root):
    python tools/fetch/fetch_cyp_worklist.py
    python tools/fetch/fetch_cyp_worklist.py --only fluoxetine,modafinil
    python tools/fetch/fetch_cyp_worklist.py --out PATH

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)

from lib.quote_match import normalize_for_match  # noqa: E402  (the quote gate's one normalizer)
from lib import drugs_io  # noqa: E402
from lib.page_file import page_file, read_page_file  # noqa: E402
from lib import worklist_io  # noqa: E402
from fetch_cyp import (  # noqa: E402  (one definition of each shared rule)
    ENZYME_RE,
    gate,
    load_index,
    load_pk_blocks,
    strip_html,
)
from lib.corpora.wikipedia import (  # noqa: E402
    INFOBOX_RE,
    KNOWN_ENZYMES,
    REFERENCE_RE,
    SENTENCE_SPLIT,
    page_for,
)
import fetch_europepmc  # noqa: E402  (PK_PAPERS routing + page tree, one definition)

OUT = os.path.join(REPO, "tools", "generated_cache", "cyp_worklist.json")

# Corpus #14 (DailyMed): the US prescribing label's pharmacokinetics sections, stored
# by ``fetch_dailymed.py``. The label mapping says which setid was chosen per drug.
DAILYMED_PAGES = Path(REPO) / "data_sources" / "dailymed" / "pages"
DAILYMED_LABELS = Path(REPO) / "tools" / "generated_cache" / "dailymed_labels.json"
_DAILYMED_LABELS_CACHE: dict | None = None


def _dailymed_labels() -> dict:
    """The drug-id -> label-entry map ``fetch_dailymed.py`` committed, cached."""
    global _DAILYMED_LABELS_CACHE
    if _DAILYMED_LABELS_CACHE is None:
        _DAILYMED_LABELS_CACHE = (
            json.loads(DAILYMED_LABELS.read_text(encoding="utf-8"))
            if DAILYMED_LABELS.exists() else {})
    return _DAILYMED_LABELS_CACHE

# The vocabularies the judge must answer in, copied into the worklist so the prompt and
# the applier cannot drift apart. Mirrors ENZYME_ROLES / ENZYME_STRENGTHS in
# data_generators/drugs.py (not imported: this script is stdlib-only and runs
# author-side, like every other fetcher).
ROLES = {
    "substrate": "this enzyme metabolises the drug (the drug is cleared by it)",
    "inhibitor": "the drug reduces this enzyme's activity",
    "inducer": "the drug increases this enzyme's activity",
}
STRENGTHS = {
    "substrate": ["major", "minor"],
    "inhibitor": ["strong", "moderate", "weak"],
    "inducer": ["strong", "moderate", "weak"],
}

# A stored Wikipedia page keeps its headings as Markdown ATX lines; a Stahl page does
# not, so its trail is the dump question the bullet came from.
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*\S)\s*$")


def _gated(quote: str, page_text_normalized: str) -> bool:
    """Is this candidate verbatim on its page, by the gate's own normalization?"""
    return normalize_for_match(quote) in page_text_normalized


def stahl_candidates(name: str, span: tuple[int, int], answer: str) -> list[dict]:
    """The drug's Pharmacokinetics bullets that name an isoform, each with its page.

    Resolved through ``fetch_cyp.gate``, which finds the page file inside the
    monograph's span holding the bullet verbatim and, failing that, retries it cut just
    past the last isoform. That retry is not cosmetic: the dump sometimes carries a
    running header into a bullet and a hyphen rejoins differently across a page break,
    so four real claims (fluoxetine's CYP3A4 inhibition among them) are only offerable
    in the shortened form. A bullet no page holds either way is dropped rather than
    offered, because a quote the gate will reject is not a candidate.
    """
    out, seen = [], set()
    for raw in re.split(r"<br\s*/?>|\u2022", answer):
        bullet = strip_html(raw)
        if not bullet or not ENZYME_RE.search(bullet) or bullet in seen:
            continue
        seen.add(bullet)
        gated = gate(bullet, *span)
        if gated is None:
            continue
        page, quote = gated
        out.append({"corpus": "stahl", "page": page, "quote": quote,
                    "heading": f"{name.title()} / Pharmacokinetics"})
    return out


def wikipedia_candidates(path: str, slug: str) -> list[dict]:
    """Every drugbox metabolism row and prose sentence naming an isoform.

    No veto of any kind. A negation ("without involvement of CYP2D6"), a victim frame
    ("medications that are metabolized by CYP3A4") and a sentence about another molecule
    are all offered, because telling them apart is what the judge is for and what the
    regexes got wrong.
    """
    text = read_page_file(path)
    normalized = normalize_for_match(text)
    out, seen, heading = [], set(), ""
    for raw in text.splitlines():
        head = HEADING_RE.match(raw)
        if head:
            heading = head.group(2)
            continue
        line = raw.strip()
        if not line or not ENZYME_RE.search(line) or REFERENCE_RE.search(line):
            continue
        pieces = [line] if INFOBOX_RE.match(line) else SENTENCE_SPLIT.split(line)
        for piece in pieces:
            piece = piece.strip()
            if not piece or not ENZYME_RE.search(piece) or piece in seen:
                continue
            seen.add(piece)
            if not _gated(piece, normalized):
                continue           # a sentence split mid-quote: not offerable verbatim
            out.append({"corpus": "wikipedia_pharm", "page": slug, "quote": piece,
                        "heading": heading or "(lead)"})
    return out


def dailymed_candidates(drug: dict) -> list[dict]:
    """Every sentence of the drug's US label naming a modeled isoform.

    Same offer-everything policy as ``wikipedia_candidates``: a negation, a victim
    frame and a sentence about another molecule are all offered, because telling them
    apart is what the judge is for. DailyMed pages carry no Markdown headings (they are
    flat pharmacokinetics prose, one paragraph per line), so the heading is the label
    title.
    """
    entry = _dailymed_labels().get(drug["id"])
    if not entry:
        return []
    setid = entry.get("setid")
    path = page_file(DAILYMED_PAGES, setid)
    if not path or not path.exists():
        return []
    text = read_page_file(path)
    if not text:
        return []
    normalized = normalize_for_match(text)
    title = entry.get("title", "US label")
    out, seen = [], set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line or not ENZYME_RE.search(line):
            continue
        # DailyMed pages have no infobox rows and no reference lists to skip; every
        # line is prose, so split it into sentences like the Wikipedia prose path.
        for piece in SENTENCE_SPLIT.split(line):
            piece = piece.strip()
            if not piece or not ENZYME_RE.search(piece) or piece in seen:
                continue
            seen.add(piece)
            if not _gated(piece, normalized):
                continue
            out.append({"corpus": "dailymed", "page": setid, "quote": piece,
                        "heading": title})
    return out


def europepmc_candidates(pmids: tuple[str, ...], pages_dir=None) -> list[dict]:
    """Every sentence of the drug's routed Europe PMC PK studies naming a modeled isoform.

    Same offer-everything policy as ``dailymed_candidates``: a negation, a victim
    frame (a DDI study mostly states its probe drugs' kinetics) and a sentence about
    another molecule are all offered, because telling them apart is what the judge is
    for. The pages carry Markdown headings (the paper title, the full-text marker), so
    the heading trail is tracked like the Wikipedia leg, and reference-list lines are
    skipped like there too. ``pages_dir`` exists for tests; the real tree is
    ``fetch_europepmc.PAGES_DIR``.
    """
    pages_dir = pages_dir if pages_dir is not None else fetch_europepmc.PAGES_DIR
    out, seen = [], set()
    for pmid in pmids:
        path = page_file(pages_dir, pmid)
        if not path or not path.exists():
            continue
        text = read_page_file(path)
        if not text:
            continue
        normalized = normalize_for_match(text)
        heading = ""
        for raw in text.splitlines():
            head = HEADING_RE.match(raw)
            if head:
                heading = head.group(2)
                continue
            line = raw.strip()
            if not line or not ENZYME_RE.search(line) or REFERENCE_RE.search(line):
                continue
            for piece in SENTENCE_SPLIT.split(line):
                piece = piece.strip()
                if not piece or not ENZYME_RE.search(piece) or piece in seen:
                    continue
                seen.add(piece)
                if not _gated(piece, normalized):
                    continue
                out.append({"corpus": "europepmc", "page": pmid, "quote": piece,
                            "heading": heading or "(header)"})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=OUT, help="worklist output path")
    ap.add_argument("--only", help="comma-separated drug ids, for a cheap slice")
    args = ap.parse_args()

    only = {s.strip() for s in args.only.split(",")} if args.only else None
    try:
        index, blocks = load_index(), load_pk_blocks()
    except OSError:
        print("missing the author-side Stahl tree; see CLAUDE.local.md", file=sys.stderr)
        return 1

    worklist: dict[str, dict] = {}
    stats: collections.Counter = collections.Counter()
    for drug in drugs_io.load_drugs():
        if only and drug["id"] not in only:
            continue
        name = (drug.get("name") or "").strip().lower()
        cands: list[dict] = []
        answer, span = blocks.get(name), index.get(name)
        if answer and span:
            cands += stahl_candidates(name, span, answer)
        else:
            stats["drug: not on Stahl's roster"] += 1
        path = page_for(drug)
        if path:
            cands += wikipedia_candidates(path, os.path.splitext(os.path.basename(path))[0])
        else:
            stats["drug: no stored Wikipedia article"] += 1
        dm = dailymed_candidates(drug)
        if dm:
            cands += dm
        else:
            stats["drug: no stored DailyMed label"] += 1
        pmids = fetch_europepmc.PK_PAPERS.get(drug["id"], ())
        if pmids:
            em = europepmc_candidates(pmids)
            if em:
                cands += em
            else:
                stats["drug: routed Europe PMC pages name no modeled isoform"] += 1
        if not cands:
            stats["drug: no candidate names a modeled isoform"] += 1
            continue
        for n, c in enumerate(cands):
            c["n"] = n
        worklist[drug["id"]] = {"name": drug.get("name"), "candidates": cands}
        stats["drug: queued"] += 1
        stats["candidates"] += len(cands)

    payload = {
        "vocabulary": {"roles": ROLES, "strengths": STRENGTHS,
                       "enzymes": sorted(KNOWN_ENZYMES)},
        "drugs": worklist_io.merge_scoped_ids(
            worklist_io.read(args.out, required=False, default={}).get("drugs", {}),
            worklist, only, order=drugs_io.roster_ids()),
    }
    worklist_io.write(args.out, payload, name=OUT)
    print(f"{stats['drug: queued']} drugs, {stats['candidates']} candidate sentences")
    for key, n in sorted(stats.items()):
        if key != "candidates":
            print(f"  {key:<44} {n}")
    print(f"\nwrote {os.path.relpath(args.out, REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
