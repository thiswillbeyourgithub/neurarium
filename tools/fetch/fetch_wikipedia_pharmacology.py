#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "beautifulsoup4>=4.12",
# ]
# ///
"""Fetch a drug's English Wikipedia page and extract its binding-affinity (Ki) table.

Why this exists: PDSP (corpus #5, tools/fetch/fetch_ki.py) is the primary source of
measured Ki, but it does not cover every drug/target (e.g. it drops subtype-less
"Alpha1", and newer or non-psychiatric agents are absent). Many drug articles on
Wikipedia carry a curated "Pharmacodynamics" binding table citing the primary
literature. This script mines that table so a Ki can be sourced even when PDSP has
none. It is deliberately author-side and additive; it never overrides a PDSP Ki
(see --apply in the companion applier once wired).

What it does (two halves, matching the TODO):
  1. STORE THE WHOLE PAGE. Fetch the rendered article via the MediaWiki action API,
     pinned to its current revision id, and write two author-side files under
     data_sources/wikipedia/ (gitignored, corpus #9 `wikipedia_pharm`):
       raw/<slug>.html   the verbatim rendered HTML (the "entire page", kept so we
                         can re-parse / mine other facts later without re-fetching)
       pages/<slug>.md   a plain-text rendering (headings + paragraphs + every table
                         flattened to "cell | cell | ..." rows). This is BOTH the
                         human-readable page AND the quote-gate page: a Ki source's
                         verbatim `quote` is one of these table rows, so
                         tools/check_data.py can confirm it verbatim exactly like a
                         book page (author-side; skipped on a clone lacking the tree).
     Both carry a header stamping the source URL, the revision id, the permanent
     ?oldid= link, and the fetch timestamp, so a citation pins an exact revision.
  2. EXTRACT THE Ki TABLE. Parse every wikitable, expand colspan/rowspan into a grid
     (Wikipedia affinity tables use multi-row headers), find the target column and
     the Ki column by fuzzy header matching, then read one Ki per row and map the
     target name to our target id. Adaptive by design: header wording, subscript
     spacing ("5-HT 1A"), tooltip noise ("SERT Tooltip ...") and footnotes vary, so
     matching is tolerant and every unresolved row/table is logged, not dropped
     silently, so the parser can be enhanced drug by drug (start: vortioxetine).

Reuses the PDSP mapping helpers (norm / parse_ki / NAME_PATTERNS) from fetch_ki.py
rather than re-deriving them; the target-name -> id resolution below only adds the
Wikipedia-specific bits (Greek letters, IUPHAR short codes, tooltip/footnote noise).

Usage (from the repo root; a uv-run script like pdf_to_pages.py, deps installed on demand):
    uv run tools/fetch/fetch_wikipedia_pharmacology.py --drug vortioxetine        # fetch + store + preview
    uv run tools/fetch/fetch_wikipedia_pharmacology.py --title Vortioxetine        # by explicit page title
    uv run tools/fetch/fetch_wikipedia_pharmacology.py --drug vortioxetine --json out.json
    uv run tools/fetch/fetch_wikipedia_pharmacology.py --drug vortioxetine --no-fetch   # re-parse the stored raw/
    uv run tools/fetch/fetch_wikipedia_pharmacology.py --refresh   # refetch every stored article + any roster gap

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse

from bs4 import BeautifulSoup, Tag

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)          # sibling fetch_ki.py
import fetch_ki  # noqa: E402  (reuse norm / parse_ki / NAME_PATTERNS, no duplication)
sys.path.insert(0, os.path.dirname(HERE))
from lib.page_file import page_path  # noqa: E402 (refuses a path-like page)
from lib.corpora.wikipedia import (  # noqa: E402  (the corpus #9 store, one reader)
    PAGES_DIR, PAGES_FR_DIR, RAW_DIR, RAW_FR_DIR, fetch_page, load_valid_ids, store_page, stored_meta, title_slug)

API = "https://en.wikipedia.org/w/api.php"

# Greek letters Wikipedia uses in receptor names -> the latin token our ids use
# (α1A -> alpha1a, μ-opioid -> mu-opioid). Applied before normalization.
GREEK = {
    "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta",
    "κ": "kappa", "μ": "mu", "σ": "sigma", "ω": "omega",
}

# Wikipedia target names that do NOT map to a target id by a plain norm()-equality
# (full-word names, opioid letter codes, the 5-HT3A/5-HT3 mismatch, ...). Keys are
# already norm()-ed. Extend this as new drugs surface names the resolver misses.
WIKI_ALIASES = {
    "serotonintransporter": "sert", "sert": "sert",
    "norepinephrinetransporter": "net", "noradrenalinetransporter": "net", "net": "net",
    "dopaminetransporter": "dat", "dat": "dat",
    "5ht3a": "5ht3", "5ht3": "5ht3",
    "muopioid": "mu", "mopioid": "mu", "mor": "mu",
    "deltaopioid": "delta", "dopioid": "delta", "dor": "delta",
    "kappaopioid": "kappa", "kopioid": "kappa", "kor": "kappa",
    "nmda": "nmda", "sigma1": "sigma1", "sigmar1": "sigma1", "sigma": "sigma1",
    "vmat2": "vmat2", "cb1": "cb1",
    "nk1r": "nk1", "neurokinin1": "nk1", "tacr1": "nk1", "substancepreceptor": "nk1",
    "ryr1": "ryr1", "ryanodinereceptor1": "ryr1", "ryanodinereceptor": "ryr1",
}

# A subtype-less coarse name we deliberately DROP (no coarse id, exactly as PDSP
# drops subtype-less "Alpha1"): matched after the subtype patterns so α1A still wins.
DROP_NAMES = {"alpha1", "alpha1adrenergic", "alpha1adrenoceptor"}

FOOTNOTE_RE = re.compile(r"\[[^\]]*\]")          # [1], [note 2], [a]
TOOLTIP_RE = re.compile(r"\bTooltip\b.*$")       # "SERT Tooltip Serotonin transporter" -> "SERT"
WS_RE = re.compile(r"\s+")
# A Ki header: mentions Ki, or a plain "affinity" column (binding affinity ~ Ki, e.g.
# zuclopenthixol's "Site | Action | Affinity"), but NOT a functional/other-constant
# column (IC50/EC50/Kd/Ka/Kb) nor a log-unit pKi column (values there aren't nM).
# "potency" is deliberately excluded: it labels functional IC50/EC50 (e.g. modafinil's
# uptake-inhibition table), which is not a binding Ki.
KI_HEAD_RE = re.compile(r"\bk\s*i\b|\bki\b|affinity")
NOT_KI_RE = re.compile(r"ic\s*50|ec\s*50|\bkd\b|\bka\b|\bkb\b|pk\s*i|ia\(|%\)")
TARGET_HEAD_RE = re.compile(r"target|site|receptor|protein|compound")
# A target cell that names a RANGE of receptors ("D 1 – D 5", "α 1 – β 3", "H 1 – H 4"):
# one Ki can't be attributed to one target, so drop it. A range dash is flanked by
# spaces, which never happens inside a single code ("5-HT 2A" has no spaced dash).
RANGE_RE = re.compile(r".+\s[–—-]\s.+")


def clean_cell(text: str) -> str:
    """One table cell -> readable text: drop footnotes + tooltip tails, collapse WS."""
    text = TOOLTIP_RE.sub("", text)
    text = FOOTNOTE_RE.sub("", text)
    text = text.replace("\xa0", " ")
    return WS_RE.sub(" ", text).strip()


def greek_to_latin(s: str) -> str:
    for g, latin in GREEK.items():
        s = s.replace(g, latin)
    return s


def resolve_wiki_target(name: str, valid_ids: set[str]) -> str | None:
    """Map a Wikipedia target-cell name to our target id, or None (logged upstream).

    Order: exact norm()-equality against a real id (covers 5-HT1A, D2, H1, M1, SERT,
    α1A, NMDA, AMPA, ...), then the WIKI_ALIASES table, then a clean-prefix match
    against a real id, then the reused PDSP NAME_PATTERNS. The explicit DROP set
    (subtype-less coarse names) is checked first."""
    base = greek_to_latin(name)
    # Drop trailing descriptor words so "5-HT1A receptor" / "β1-adrenergic" / "β1-adr."
    # reduce toward the bare code before matching.
    base = re.sub(r"(?i)\b(receptors?|adrenoceptors?|adrenergic|adr|opioid|"
                  r"transporter)\b\.?", " ", base)
    n = fetch_ki.norm(base)
    if not n:
        return None
    # Dopamine-receptor isoform / splice-variant suffixes collapse to the base id:
    # D2S/D2L -> d2, D4.2/D4.4/D4.7 -> d4, D4.4L -> d4 (the "." is stripped by norm,
    # leaving "d42"/"d44l"): an optional variant-number run then an optional S/L tail.
    n = re.sub(r"^(d[1-5])\d*[sl]?$", r"\1", n)
    # Nicotinic subunit combos (a name carrying "beta", e.g. "α4β2", "α4β4", "α3β4")
    # resolve here rather than via the shared PDSP NAME_PATTERNS, which buckets EVERY
    # non-α4β2 combo onto nachr_a7 and would then mislabel one subtype's Ki as α7's
    # (varenicline lists α4β4 = 0.121 nM next to α7 = 100 nM). Only α4β2 and α7 have a
    # dedicated id; the other homeless combos are dropped, not mis-bucketed. Bare
    # "α1"/"α2" are adrenergic (no "beta") and fall through to normal resolution.
    if "beta" in n and re.fullmatch(r"alpha\d+beta\d+", n):
        return "nachr_a4b2" if n == "alpha4beta2" else None
    if n == "alpha7":
        return "nachr_a7"
    if n in DROP_NAMES:              # subtype-less coarse name we deliberately drop
        return None
    if n in valid_ids:
        return n
    if n in WIKI_ALIASES:
        return WIKI_ALIASES[n]
    # A real id (>=4 chars, so no d2/h1/m1 false hits) is a clean prefix of the
    # normalized name ("beta1adr" -> beta1, "ampareceptor" -> ampa, "gabaaα1β1γ2" ->
    # gaba_a). Longest id first so alpha2a wins over alpha2. Checked BEFORE the looser
    # substring NAME_PATTERNS so a compound subunit name ("GABA-A α2β1γ2") maps to
    # gaba_a rather than a stray "alpha2" substring hit.
    for tid in sorted(valid_ids, key=len, reverse=True):
        nid = fetch_ki.norm(tid)
        if len(nid) >= 4 and n.startswith(nid):
            return tid
    for pat, tid in fetch_ki.NAME_PATTERNS:
        if pat.search(n) and tid in valid_ids:
            return tid
    return None


UNIT_UM_RE = re.compile(r"[µμ]m|\bum\b", re.I)      # micromolar -> x1000 to nM
# A number with its optional bound qualifier: "<10", ">300", "300+", "436".
NUM_RE = re.compile(r"([<>≥≤]?)\s*(\d[\d.]*)\s*(\+?)")
KI_LABEL_RE = re.compile(r"\(\s*k\s*i\s*\)", re.I)   # the "(Ki)" tag itself
# Any per-value metric tag inside a cell that lists several: "(Ki)", "(IC50)", "(Kd)".
METRIC_LABEL_RE = re.compile(r"(\(\s*(?:k\s*i|ic\s*50|ec\s*50|k\s*[dab])\s*\))", re.I)
# A functional / non-binding metric named anywhere in a value cell (IC50, EC50, Kd, Ka,
# Kb, pA2, pKi). Matched even when its parenthesis is unclosed in the flattened text
# ("530 ( EC 50"), so the label's own digits never leak in as a measurement.
OTHER_METRIC_CELL_RE = re.compile(r"\b(?:ic|ec)\s*50|\bk\s*[dab]\b|\bpa\s*2\b|\bpk\s*i", re.I)


def parse_ki_cell(raw: str):
    """A Ki cell -> {median,min,max,raw} in nM, or None if it holds no active value.

    Wikipedia affinity cells vary wildly: "1.6", a range "0.20-9.8 nM", commas
    "1,044", ceilings ">10,000 nM" / "300+", µM units, trailing species notes
    "148 nM (canine)", cells that inline other metrics
    "0.087-0.5 (Ki) 1.9-50 (IC50)", and percent-inhibition readouts "0% at 10 μM" (None). Strategy: when a cell tags multiple metrics keep
    only the (Ki)-tagged value group(s); strip notes/units/commas; pull every number
    but drop lower-bound ceilings (">X"/"X+"/a truncated "X-", i.e. "weaker than X,
    inactive") and any value >= 10 uM (fetch_ki.SENTINEL_NM, mirroring the PDSP filter);
    summarize the remaining active numbers as median/min/max. None when nothing active
    survives (a purely ">10,000" / "300+" / "100-" / no-data cell). "<X" (an upper bound,
    genuinely strong) is kept as a conservative estimate."""
    s = clean_cell(raw or "")
    # A cell that tags several metrics keeps only the value groups labelled "(Ki)":
    # "0.087-0.5 (Ki) 1.9-50 (IC50)" -> "0.087-0.5".
    if KI_LABEL_RE.search(s) and METRIC_LABEL_RE.search(s):
        toks = METRIC_LABEL_RE.split(s)
        kept = [toks[i - 1] for i in range(1, len(toks), 2) if KI_LABEL_RE.search(toks[i])]
        if kept:
            s = " ".join(kept)
    # A cell reporting only a functional/other constant (an EC50/IC50/Kd/Ka/Kb/pA2/pKi)
    # and no (Ki) tag is not a binding Ki: drop the whole cell rather than read its
    # measurement as a Ki or leak the label's own digits ("50" from "EC 50") as a range
    # bound (e.g. mianserin's "KOR | 530 (EC50)" was becoming a bogus 50-530 nM range).
    if OTHER_METRIC_CELL_RE.search(s) and not KI_LABEL_RE.search(s):
        return None
    # A percent left after the label filter is an inhibition readout, not a Ki:
    # brexpiprazole's "NET | 0% at 10 μM" (inactive) was read as a 0 nM Ki.
    if "%" in s:
        return None
    s = re.sub(r"\([^)]*\)", " ", s)               # drop (rat)/(canine)/(HT29) notes
    s = s.replace(",", "").replace("≈", "").replace("~", "")
    if not s or s.strip() in {"-", "–", "—", "?", "ND", "n.d.", "N/A"}:
        return None
    factor = 1000.0 if UNIT_UM_RE.search(s) else 1.0
    nums = []
    for m in NUM_RE.finditer(s):
        qual, num, plus = m.group(1), m.group(2), m.group(3)
        if qual in (">", "≥") or plus:             # ">X"/"X+": lower-bound ceiling -> inactive
            continue
        # A number trailed by a lone dash with no upper value ("100-") is a truncated
        # ">100"/indeterminate marker, not a precise Ki -> drop. A dash *followed* by
        # another number is a range separator ("0.20-9.8", "1044->10,000"), so keep it.
        rest = s[m.end():].lstrip()
        if rest[:1] in ("-", "–", "—") and not re.search(r"\d", rest):
            continue
        try:
            nums.append(float(num) * factor)
        except ValueError:
            continue
    active = [v for v in nums if 0 < v < fetch_ki.SENTINEL_NM]  # a Ki is never 0
    if not active:
        return None
    lo, hi = min(active), max(active)
    return {"median": round((lo + hi) / 2, 3) if lo != hi else round(lo, 3),
            "min": round(lo, 3), "max": round(hi, 3), "raw": clean_cell(raw or "")}


# --------------------------------------------------------------------------- #
# Fetch + store
# --------------------------------------------------------------------------- #

def row_text(tr: Tag) -> str:
    """One <tr> -> 'cell | cell | ...' (non-empty cells only). The single source of
    truth for a row's text, used BOTH for the stored page AND for a Ki source's
    verbatim quote, so a quote is guaranteed to appear in pages/<slug>.md."""
    cells = [clean_cell(c.get_text(" ", strip=True))
             for c in tr.find_all(["th", "td"])]
    return " | ".join(c for c in cells if c != "")


def table_to_text_rows(table: Tag) -> list[str]:
    """Flatten a table to text rows (for the page-text store)."""
    return [t for t in (row_text(tr) for tr in table.find_all("tr")) if t]


def render_page_text(soup: BeautifulSoup) -> str:
    """Full-page plain text: headings, paragraphs and every table as pipe-rows.

    This is the quote-gate page: a Ki source quote is one of the emitted table rows,
    so it is guaranteed to appear here verbatim (check_data confirms substring)."""
    body = soup.find("div", class_="mw-parser-output") or soup
    # An <abbr>'s screen-reader tail ("INN Tooltip International Nonproprietary Name")
    # sits mid-sentence in prose, where clean_cell's cell-shaped TOOLTIP_RE would cut
    # the rest of the paragraph. Tables keep it: their rows are quoted as cleaned.
    for span in body.select("span.sr-only"):
        if span.find_parent("table") is None and span.get_text().startswith("Tooltip"):
            span.decompose()
    out: list[str] = []
    for el in body.find_all(["h2", "h3", "h4", "p", "table", "li"], recursive=True):
        if el.name in ("h2", "h3", "h4"):
            txt = clean_cell(el.get_text(" ", strip=True))
            if txt:
                out.append(("\n" + "#" * int(el.name[1]) + " " + txt))
        elif el.name in ("p", "li"):
            txt = clean_cell(el.get_text(" ", strip=True))
            if txt:
                out.append(("- " if el.name == "li" else "") + txt)
        elif el.name == "table":
            out.extend(table_to_text_rows(el))
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- #
# Table grid + Ki extraction
# --------------------------------------------------------------------------- #

def grid_expand(table: Tag) -> list[list[dict]]:
    """Expand a table into a dense grid honouring rowspan/colspan.

    Returns a list of rows; each cell is {text, header} (header = came from a <th>).
    Standard HTML table model: a spanning cell fills the covered grid slots."""
    grid: list[list[dict | None]] = []
    for r, tr in enumerate(table.find_all("tr")):
        while len(grid) <= r:
            grid.append([])
        col = 0
        for cell in tr.find_all(["th", "td"], recursive=False):
            while col < len(grid[r]) and grid[r][col] is not None:
                col += 1
            try:
                rs = max(1, int(cell.get("rowspan", 1)))
                cs = max(1, int(cell.get("colspan", 1)))
            except (TypeError, ValueError):
                rs = cs = 1
            info = {"text": clean_cell(cell.get_text(" ", strip=True)),
                    "header": cell.name == "th"}
            for dr in range(rs):
                rr = r + dr
                while len(grid) <= rr:
                    grid.append([])
                row = grid[rr]
                while len(row) < col:
                    row.append(None)
                for dc in range(cs):
                    cc = col + dc
                    while len(row) <= cc:
                        row.append(None)
                    row[cc] = info if (dr == 0 and dc == 0) else dict(info)
            col += cs
    width = max((len(r) for r in grid), default=0)
    for row in grid:
        while len(row) < width:
            row.append({"text": "", "header": False})
        for i, c in enumerate(row):
            if c is None:
                row[i] = {"text": "", "header": False}
    return grid  # type: ignore[return-value]


def _header_split(grid: list[list[dict]]) -> tuple[int, list[str]]:
    """Return (num_header_rows, per-column stacked header label lower-cased)."""
    n_head = 0
    for row in grid:
        if row and all(c["header"] for c in row):
            n_head += 1
        else:
            break
    n_head = max(1, n_head)
    width = len(grid[0]) if grid else 0
    labels = []
    for c in range(width):
        parts = []
        for r in range(n_head):
            t = grid[r][c]["text"]
            if t and t not in parts:
                parts.append(t)
        labels.append(" ".join(parts).lower())
    return n_head, labels


def extract_from_table(table: Tag, valid_ids: set[str]) -> tuple[list[dict], list[str]]:
    """Pull (bindings, unresolved-row-notes) from one table, or ([], []) if not a Ki table."""
    grid = grid_expand(table)
    if len(grid) < 2:
        return [], []
    n_head, labels = _header_split(grid)
    ki_col = None
    for i, lab in enumerate(labels):
        if KI_HEAD_RE.search(lab) and not NOT_KI_RE.search(lab):
            ki_col = i
            break
    if ki_col is None:
        return [], []
    # Target column: an explicit "target/site/receptor" header, else column 0.
    tgt_col = 0
    for i, lab in enumerate(labels):
        if TARGET_HEAD_RE.search(lab):
            tgt_col = i
            break
    # grid row index r maps 1:1 to the r-th <tr>, so the quote comes from the raw
    # row (identical to the stored page text), not the span-expanded grid row.
    trs = table.find_all("tr")
    bindings, unresolved = [], []
    for r in range(n_head, len(grid)):
        row = grid[r]
        if len(row) <= max(ki_col, tgt_col):
            continue
        name = row[tgt_col]["text"]
        if not name:
            continue
        # Skip a spanned note/footer row: a full-width colspan cell fills the target
        # and Ki columns with the same prose ("Note: no significant activity at ..."),
        # and a real target name is a short code, never a sentence.
        if name == row[ki_col]["text"] or len(name) > 45:
            continue
        # Skip a receptor-RANGE row ("D 1 - D 5", "α 1 - β 3"): one Ki can't be pinned
        # to a single target, and a loose match would mis-attribute it.
        if RANGE_RE.match(greek_to_latin(name)):
            continue
        ki = parse_ki_cell(row[ki_col]["text"])
        if ki is None:
            continue
        tid = resolve_wiki_target(name, valid_ids)
        if tid is None:
            unresolved.append(f"{name!r} (Ki {ki['raw']})")
            continue
        bindings.append({
            "target": tid, "wiki_name": name, "ki": ki,
            "quote": row_text(trs[r]) if r < len(trs) else name,
        })
    return bindings, unresolved


# A *compound* table is the usual Ki table transposed: one ROW per compound (a drug and its
# metabolites), one COLUMN per target, and the unit stated once in a full-width note row::
#
#     Compound             | SERT      | NET       | DAT
#     Sibutramine          | 298–2,800 | 350–5,451 | 943–1,200
#     Desmethylsibutramine | 15        | 20        | 49
#     Values are K i (nM).
#
# No cell names its target, so a quote of the row alone ("Desmethylsibutramine | 15 | 20 |
# 49") would not say which number is which. The quote is instead the contiguous run of
# stored page lines from the header row down to the compound's row, joined by " / ": still
# verbatim on ``pages/<slug>.md`` under the quote gate (whose normalizer folds the line breaks
# and the separator alike), and it carries the column header that makes the value readable.
COMPOUND_HEAD_RE = re.compile(r"^(?:compound|ligand|drug)$")
COMPOUND_QUOTE_SEP = " / "


def extract_compound_table(table: Tag, valid_ids: set[str]) -> dict[str, list[dict]]:
    """``{compound row name: [binding, ...]}`` from a compound table, ``{}`` for any other.

    Recognized only when the first header says compound/ligand/drug, at least one other
    header resolves to a target, and a full-width note row states the values are Ki (so a
    transposed IC50 or EC50 table never reads as affinity). A column whose header does not
    resolve is skipped, never guessed."""
    grid = grid_expand(table)
    if len(grid) < 3:
        return {}
    n_head, labels = _header_split(grid)
    if not labels or not COMPOUND_HEAD_RE.match(labels[0]):
        return {}
    cols = {c: tid for c in range(1, len(labels))
            if (tid := resolve_wiki_target(grid[0][c]["text"], valid_ids))}
    notes = {r for r in range(n_head, len(grid))
             if len({c["text"] for c in grid[r]}) == 1}
    units = [grid[r][0]["text"].lower() for r in notes]
    if not cols or not any(KI_HEAD_RE.search(u) and not NOT_KI_RE.search(u) for u in units):
        return {}
    trs = table.find_all("tr")
    head = [row_text(trs[r]) for r in range(n_head)]
    out: dict[str, list[dict]] = {}
    for r in range(n_head, min(len(grid), len(trs))):
        name = grid[r][0]["text"]
        if not name or r in notes:
            continue
        quote = COMPOUND_QUOTE_SEP.join(head + [row_text(trs[i]) for i in range(n_head, r + 1)])
        for c, tid in cols.items():
            ki = parse_ki_cell(grid[r][c]["text"])
            if ki is not None:
                out.setdefault(name, []).append({"target": tid, "wiki_name": grid[0][c]["text"],
                                                 "ki": ki, "quote": quote})
    return out


def extract_bindings(soup: BeautifulSoup, valid_ids: set[str]) -> dict:
    """Scan every table; return the merged best Ki per target + diagnostics, plus
    ``compounds``: every compound table's rows by compound name (see
    :func:`extract_compound_table`; read by the metabolite pass, never merged into the
    article's own drug)."""
    best: dict[str, dict] = {}
    unresolved_all: list[str] = []
    compounds: dict[str, list[dict]] = {}
    n_tables = 0
    for table in soup.find_all("table"):
        for name, rows in extract_compound_table(table, valid_ids).items():
            compounds.setdefault(name, []).extend(rows)
        bindings, unresolved = extract_from_table(table, valid_ids)
        if bindings:
            n_tables += 1
        unresolved_all.extend(unresolved)
        for b in bindings:
            # Keep the strongest (lowest median) Ki if a target appears twice.
            cur = best.get(b["target"])
            if cur is None or b["ki"]["median"] < cur["ki"]["median"]:
                best[b["target"]] = b
    return {"bindings": best, "unresolved": unresolved_all, "n_ki_tables": n_tables,
            "compounds": compounds}


# --------------------------------------------------------------------------- #

def drug_title(drug_id: str) -> str | None:
    """Best page title for a drug id: its Wikipedia URL leaf, else its name, else
    None for an id not on the roster. A corrupt ``drugs_data.jsonl`` raises rather
    than reading as "no title", which would hide the corruption behind a skip."""
    for d in fetch_ki.drugs_io.load_drugs():
        if d["id"] == drug_id:
            url = d.get("wikipedia") or ""
            if "/wiki/" in url:
                return urllib.parse.unquote(url.rsplit("/wiki/", 1)[1])
            return d.get("name") or drug_id
    return None


# --------------------------------------------------------------------------- #
# --apply: write the extracted Ki into drugs_data.jsonl (PDSP fallback)
# --------------------------------------------------------------------------- #

def extract_stored(slug: str, valid_ids: set[str]) -> tuple[dict, str] | None:
    """Parse a stored raw/<slug>.html -> (extraction result, permalink), or None."""
    raw_path = page_path(RAW_DIR, slug, ".html")
    if not os.path.exists(raw_path):
        return None
    with open(raw_path, encoding="utf-8") as f:
        html = f.read()
    _, permalink = stored_meta(html)
    return extract_bindings(BeautifulSoup(html, "html.parser"), valid_ids), permalink


def _wiki_ki_obj(w: dict, slug: str, permalink: str) -> dict:
    """The binding `ki` object for a Wikipedia-sourced value. Quote-gated -> verified.

    No human/non-human assay counts (Wikipedia gives a literature value, not a raw
    assay), so the viewer renders it as a literature Ki, not a measured one."""
    ki = w["ki"]
    return {
        "median": ki["median"], "min": ki["min"], "max": ki["max"],
        "source": {
            "corpus": "wikipedia_pharm", "page": slug, "quote": w["quote"],
            "value_nm": ki["median"], "reference": permalink,
            "provenance": "verified",
        },
    }


_is_wiki_ki = fetch_ki._is_wiki_ki


# A (drug, target) whose Wikipedia Ki is the very PDSP assay fetch_ki.KI_ROW_BLOCKLIST
# drops as self-contradicting: the article's range cell starts at that row's value, so
# taking it here would publish through the back door what the PDSP pass refuses.
WIKI_KI_BLOCKLIST = {
    ("ketanserin", "5ht1f"): "1.25 nM is Boess 1994, PDSP Ki row 15912 (see "
                             "fetch_ki.KI_ROW_BLOCKLIST); the cell reads 1.25->10,000 nM",
}


def apply_all(only: str | None = None) -> None:
    """Write Wikipedia Ki into tools/data/drugs_data.jsonl for every drug whose page
    is already stored under data_sources/wikipedia/raw/ (fetch the drugs you want
    first; ``only`` restricts to one drug id). PDSP fallback: a Ki is written only
    onto a binding that has NONE, never over a PDSP (or any existing) Ki; then every
    remaining unmatched target the table lists a genuine Ki for is auto-added as
    `affinity_only` (the whole curated table is kept, not just the strongest rows).
    Such an add whose Ki fetch_ki later took over carries ``listed_by``
    (``fetch_ki.LISTED_BY_WIKI``): it is kept while the table still lists the target,
    dropped once it does not, and handed back (marker removed) if it lost its Ki.
    Idempotent: strips its own prior output (wiki Ki annotations + wiki affinity_only
    adds) first, so re-running just refreshes, in either order with fetch_ki."""
    valid_ids = load_valid_ids()
    data = fetch_ki.drugs_io.load_drugs()
    n_drugs = n_ann = n_add = 0
    for d in data:
        if only and d["id"] != only:
            continue
        title = drug_title(d["id"])
        if not title or fetch_ki.drugs_io.is_combination(d):
            continue
        got = extract_stored(title_slug(title), valid_ids)
        if got is None:
            continue
        res, permalink = got
        wiki = {t: w for t, w in res["bindings"].items()
                if (d["id"], t) not in WIKI_KI_BLOCKLIST}
        slug = title_slug(title)
        # Idempotency: drop our prior affinity_only adds + Ki annotations, keeping any
        # PDSP/other Ki and any hand-authored binding untouched.
        d["bindings"] = [b for b in d["bindings"]
                         if not (b.get("affinity_only") and _is_wiki_ki(b))
                         and not (fetch_ki._listed_by_wiki(b) and b["target"] not in wiki)]
        for b in d["bindings"]:
            if _is_wiki_ki(b):
                b.pop("ki", None)
        if d.get("prodrug"):    # inactive itself: its metabolite carries the pharmacology
            continue
        bound = {b["target"] for b in d["bindings"]}
        touched = False
        for b in d["bindings"]:
            if b.get("ki"):                      # an existing (e.g. PDSP) Ki wins
                continue
            w = wiki.get(b["target"])
            if w:                                # fill a binding PDSP left without a Ki
                b["ki"] = _wiki_ki_obj(w, slug, permalink)
                b.pop("listed_by", None)         # its Ki is ours again
                n_ann += 1
                touched = True
        # Add every remaining unmatched target the table gives a genuine Ki for as
        # affinity_only. parse_ki_cell already dropped ceilings (">X"/"X+") and >=10uM
        # values, so each surviving row is a real measured affinity: keep the whole
        # curated table rather than only its strongest rows (an earlier affinity
        # threshold silently discarded real values, e.g. pimavanserin 5-HT2B = 436 nM
        # and sigma1 = 120 nM).
        for tid, w in sorted(wiki.items()):
            if tid in bound:
                continue
            d["bindings"].append({"target": tid, "affinity_only": True,
                                  "ki": _wiki_ki_obj(w, slug, permalink)})
            n_add += 1
            touched = True
        if touched:
            n_drugs += 1
    fetch_ki.drugs_io.save_drugs(data)
    print(f"applied Wikipedia Ki to {n_drugs} drug(s): {n_ann} binding(s) annotated, "
          f"{n_add} affinity-only added")


SOURCE_RE = re.compile(r"source:\s*(\S+)")


def refresh_all(pause: float = 1.0) -> None:
    """Refetch every stored article (its header's ``source:`` title) plus every roster
    drug with a ``wikipedia`` url but no stored article yet, so the whole EN corpus
    carries one fresh download date (data_generators/freshness.py; check_data.py
    fails on a page over 12 months old). Polite: one request at a time, ``pause``
    seconds apart. A title that now redirects elsewhere is stored under its new slug
    and reported, since the old file then keeps its old date.
    """
    import time
    titles: dict[str, str] = {}  # title -> what asked for it (stored slug / drug id)
    for name in sorted(os.listdir(RAW_DIR)):
        if not name.endswith(".html"):
            continue
        with open(os.path.join(RAW_DIR, name), encoding="utf-8") as f:
            m = SOURCE_RE.search(f.read(600))
        if m:
            titles[urllib.parse.unquote(m.group(1).rsplit("/wiki/", 1)[1]).replace("_", " ")] = name[:-5]
    stored = {t.casefold() for t in titles}
    for d in fetch_ki.drugs_io.load_drugs():
        title = drug_title(d["id"])
        if title and title.replace("_", " ").casefold() not in stored:
            titles[title.replace("_", " ")] = f"drug {d['id']} (new)"
    moved, failed = [], []
    for i, (title, why) in enumerate(sorted(titles.items()), 1):
        try:
            page = fetch_page(title)
        except (SystemExit, OSError) as exc:  # one bad title must not stop the corpus
            failed.append(f"{title} ({why}): {exc}")
            continue
        store_page(page, render_page_text(BeautifulSoup(page["html"], "html.parser")))
        if not why.startswith("drug ") and title_slug(page["title"]) != why:
            moved.append(f"{why} -> {title_slug(page['title'])}")
        print(f"[{i}/{len(titles)}] {page['title']} rev {page['revid']}", flush=True)
        time.sleep(pause)
    for line in moved:
        print("moved (old file keeps its old date):", line)
    for line in failed:
        print("FAILED:", line)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--drug", help="drug id (resolves its Wikipedia title)")
    ap.add_argument("--title", help="explicit Wikipedia page title (overrides --drug)")
    ap.add_argument("--no-fetch", action="store_true",
                    help="re-parse the stored raw/<slug>.html instead of fetching")
    ap.add_argument("--json", metavar="OUT", help="also write the extraction JSON here")
    ap.add_argument("--refresh", action="store_true",
                    help="refetch every stored article plus every roster drug lacking one")
    ap.add_argument("--apply", action="store_true",
                    help="write the extracted Ki into drugs_data.jsonl (PDSP fallback) "
                         "for every drug whose page is already stored")
    ap.add_argument("--lang", choices=("en", "fr"), default="en",
                    help="edition to fetch --title from: fr stores into pages_fr/ + raw_fr/ "
                         "(corpus #10), e.g. a French company article with no English one")
    args = ap.parse_args()

    if args.refresh:
        refresh_all()
        return
    if args.apply:
        apply_all(args.drug)
        return

    title = args.title or (drug_title(args.drug) if args.drug else None)
    if not title:
        raise SystemExit("give --title <PageName> or --drug <id> with a wikipedia URL")
    valid_ids = load_valid_ids()
    pages_dir, raw_dir = (PAGES_FR_DIR, RAW_FR_DIR) if args.lang == "fr" else (PAGES_DIR, RAW_DIR)

    if args.no_fetch:
        slug = title_slug(title)
        raw_path = page_path(raw_dir, slug, ".html")
        if not os.path.exists(raw_path):
            raise SystemExit(f"no stored page at {raw_path}; run without --no-fetch first")
        with open(raw_path, encoding="utf-8") as f:
            html = f.read()
        page = {"title": title, "revid": "?", "url": "", "oldid_url": "",
                "fetched_at": "(stored)", "html": html}
        pages_path = page_path(pages_dir, slug)
    else:
        page = fetch_page(title, args.lang)
        soup0 = BeautifulSoup(page["html"], "html.parser")
        raw_path, pages_path = store_page(page, render_page_text(soup0),
                                          pages_dir=pages_dir, raw_dir=raw_dir)

    soup = BeautifulSoup(page["html"], "html.parser")
    res = extract_bindings(soup, valid_ids)

    slug = title_slug(page["title"])
    out = {
        "drug": args.drug, "title": page["title"], "slug": slug,
        "revid": page["revid"], "url": page.get("oldid_url", ""),
        "raw": os.path.relpath(raw_path, REPO), "page": os.path.relpath(pages_path, REPO),
        "n_ki_tables": res["n_ki_tables"],
        "bindings": {tid: {"wiki_name": b["wiki_name"], "ki_nm": b["ki"],
                           "quote": b["quote"]}
                     for tid, b in sorted(res["bindings"].items())},
        "unresolved": res["unresolved"],
    }

    print(f"== {page['title']} (rev {page['revid']}) ==")
    print(f"stored: {out['raw']} + {out['page']}")
    print(f"Ki tables found: {res['n_ki_tables']}   targets resolved: {len(out['bindings'])}")
    for tid, b in out["bindings"].items():
        k = b["ki_nm"]
        rng = f" [{k['min']}-{k['max']}]" if k["min"] != k["max"] else ""
        print(f"  {tid:<10} {k['median']} nM{rng:<16}  <- {b['wiki_name']}")
    if res["unresolved"]:
        print("  unresolved rows (enhance the resolver):")
        for u in res["unresolved"]:
            print("    -", u)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("wrote", args.json)


if __name__ == "__main__":
    main()
