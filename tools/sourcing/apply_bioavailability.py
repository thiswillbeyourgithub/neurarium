#!/usr/bin/env python
"""Apply judged bioavailability picks, quote-gated: the ``drug_bioavailability`` nodes.

Third of the four steps (see ``tools/fetch/fetch_bioavailability.py``): an LLM answered
per drug ``[{index, qid, route, percent, percent_max?}]`` into
``tools/generated_cache/bioavailability_judged.json`` (``[]`` = judged, nothing usable),
and this applier is the **sole writer** of ``tools/generated_cache/bioavailability.json``.
Every pick is re-gated, never trusted from the judged file:

1. the drug is in the dataset and the fresh ``fetch_bioavailability.build()`` offers it;
2. ``index`` + ``qid`` resolve to the candidate it was judged on (``pipeline.judged``);
3. ``bioavailability.node_error`` accepts the pick against the line: ``route`` in
   ``ROUTES`` and named by the line (or, for a route-less French RCP line offered on its
   page header's one route, the header line re-read off the page, stored as the node's
   ``route_sources``; or, for a route-less F-value / absolute-bioavailability line on a
   PK_PAPERS-routed Europe PMC page, the page's one extravascular route re-read off the
   page, stored as the node's ``route_frame`` so the claim says the route was
   inferred), every figure written in it (a ± spread is not a
   range: "76.1 ± 24%" backs ``percent`` 76.1, never ``percent_max`` 24; a bare figure
   at most one reads as a fraction, "F = 0.76" backing 76, never 0.76);
4. the line is verbatim on the page it cites (``PageGate`` over every corpus's
   ``pages_dir``).

One node per (drug, route): a second accepted line adds a source only when it backs the
same figures too (``node_error`` against that line), so two sources never sit under a
figure only one of them writes. Example pick:
``{"index": 3, "qid": "6df0cdf7", "route": "oral", "percent": 76.1}``.

The applier writes no ``llm`` stamp, so ``tools/sourcing/recheck_quotes.py build --kinds
drug_bioavailability --unjudged`` + judge + apply must follow, or ``check_data.py``
family 5 fails on extracted-but-unjudged citations.

Usage (repo root)::

    python tools/sourcing/apply_bioavailability.py --dry-run
    python tools/sourcing/apply_bioavailability.py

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
import fetch_bioavailability                                    # noqa: E402
import fetch_europepmc                                         # noqa: E402 (PAGES_DIR)
import fetch_tmax                                               # noqa: E402
from lib.page_file import page_file, read_page_file             # noqa: E402
from data_generators import bioavailability as B                # noqa: E402

JUDGED_PATH = ROOT / "tools" / "generated_cache" / "bioavailability_judged.json"


def check(p: dict, line: str, cand: dict | None = None) -> tuple[str, dict, str | None]:
    """Gate 3 for one pick (``drug_effect_gate.gate_picks`` runs the rest). The node key
    carries the figures, so a second line stating another figure for the same route
    lands as a second node, which the generator then refuses as a duplicate route.

    A candidate offered on its page header's route (``route_line``) passes only when
    that header line is, verbatim, the ``route:`` line its BDPM page holds now and names
    the picked route alone; it then becomes the node's ``route_sources`` (a code read).
    A candidate offered on its page's frame (``route_frame``) passes only when the
    Europe PMC page still names that one extravascular route; the frame then rides the
    node so the claim says the route was inferred."""
    fields = {"route": p.get("route"), "percent": p.get("percent"),
              "percent_max": p.get("percent_max")}
    key = f"{fields['route']}:{fields['percent']}:{fields['percent_max']}"
    header = (cand or {}).get("route_line")
    if header is not None:
        held = fetch_bioavailability.page_route_line(
            read_page_file(page_file(fetch_tmax.BDPM_PAGES, cand.get("page"))))
        if cand.get("corpus") != "bdpm" or held != header:
            return key, {}, f"route_line {header!r} is not the page's route line ({held!r})"
    frame = (cand or {}).get("route_frame")
    if frame is not None:
        if cand.get("corpus") != "europepmc":
            return key, {}, (f"route_frame rides only a europepmc page, not "
                             f"{cand.get('corpus')!r}")
        held = fetch_bioavailability.page_frame(
            read_page_file(page_file(fetch_europepmc.PAGES_DIR, cand.get("page"))))
        if held != frame:
            return key, {}, f"route_frame {frame!r} is not the page's frame ({held!r})"
    why = B.node_error(fields, line, header, frame=frame)
    if why:
        return key, {}, why
    if header is not None and not B.says(fields["route"], line):
        fields["route_sources"] = [{"corpus": "bdpm", "page": cand["page"], "quote": header,
                                    "provenance": "verified", "extraction": "code"}]
    if frame is not None and not B.says(fields["route"], line):
        fields["route_frame"] = frame
    return key, fields, None


def gate(judged: dict, offered: dict, drug_ids: set[str], pages
         ) -> tuple[dict[str, list[dict]], list[str]]:
    """Gate every pick. Returns ``({drug: [{route, percent, percent_max?, sources}]},
    rejections)``; a route judged twice with different figures is rejected whole."""
    out, rejected = G.gate_picks(judged, offered, drug_ids, pages, check)
    for did, nodes in list(out.items()):
        routes = [n["route"] for n in nodes]
        clash = sorted({r for r in routes if routes.count(r) > 1})
        if clash:
            rejected.append(f"{did}: route(s) {', '.join(clash)} picked with different figures")
            nodes = [n for n in nodes if n["route"] not in clash]
        if nodes:
            out[did] = nodes
        else:
            del out[did]
    return out, rejected


undecided = G.undecided


def main() -> int:
    return G.run(__doc__, JUDGED_PATH, fetch_bioavailability.build, gate, B.CACHE,
                 "bioavailability")


if __name__ == "__main__":
    raise SystemExit(main())
