#!/usr/bin/env python
"""Apply judged excretion picks, quote-gated: the ``drug_excretion`` nodes.

Third of the four steps (see ``tools/fetch/fetch_excretion.py``): an LLM answered per
drug ``[{index, qid, aspect, value, amount?}]`` into
``tools/generated_cache/excretion_judged.json`` (``[]`` = judged, nothing usable), and
this applier is the **sole writer** of ``tools/generated_cache/excretion.json``. Every
pick is re-gated, never trusted from the judged file:

1. the drug is in the dataset and the fresh ``fetch_excretion.build()`` offers it;
2. ``index`` + ``qid`` resolve to the candidate it was judged on (``pipeline.judged``);
3. ``value`` is in ``excretion.ASPECTS[aspect]`` and the line itself names it
   (``excretion.says``), so "renal" cannot ride a sentence about faeces;
4. the line is verbatim on the page it cites (``PageGate`` over every corpus's
   ``pages_dir``);
5. ``amount``, when given, is a verbatim span of that line ("80%", "less than 1%").

One node per (drug, aspect, value): a second accepted line adds a source, and the
first ``amount`` seen is kept (a later pick's figure is dropped, not merged). Example
pick: ``{"index": 2, "qid": "82e5435e", "aspect": "unchanged", "value": "urine"}``.

The applier writes no ``llm`` stamp, so ``tools/sourcing/recheck_quotes.py build --kinds
drug_excretion --unjudged`` + judge + apply must follow, or ``check_data.py`` family 5
fails on extracted-but-unjudged citations.

Usage (repo root)::

    python tools/sourcing/apply_excretion.py --dry-run
    python tools/sourcing/apply_excretion.py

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
import fetch_excretion                                          # noqa: E402
from data_generators import excretion as X                      # noqa: E402

JUDGED_PATH = ROOT / "tools" / "generated_cache" / "excretion_judged.json"


def check(p: dict, line: str, cand: dict | None = None) -> tuple[str, dict, str | None]:
    """Gates 3 and 5 for one pick (``drug_effect_gate.gate_picks`` runs the rest)."""
    aspect, value, amount = p.get("aspect"), p.get("value"), p.get("amount")
    key = f"{aspect}:{value}"
    if value not in X.values(aspect):
        return key, {}, "not in excretion.ASPECTS"
    if not X.says(aspect, value, line):
        return key, {}, "the line does not name it"
    if amount is not None and not X.is_span(amount, line):
        return key, {}, f"amount {amount!r} is not a span of the line"
    return key, {"aspect": aspect, "value": value, "amount": amount}, None


def gate(judged: dict, offered: dict, drug_ids: set[str], pages
         ) -> tuple[dict[str, list[dict]], list[str]]:
    """Gate every pick. Returns ``({drug: [{aspect, value, amount?, sources}]}, rejections)``."""
    return G.gate_picks(judged, offered, drug_ids, pages, check)


undecided = G.undecided


def main() -> int:
    return G.run(__doc__, JUDGED_PATH, fetch_excretion.build, gate, X.CACHE, "excretion")


if __name__ == "__main__":
    raise SystemExit(main())
