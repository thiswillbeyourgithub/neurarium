#!/usr/bin/env python
"""Re-map a judged file's picks onto its fetcher's fresh build, by ``qid``.

A judged file answers by ``{index, qid}`` into a worklist, and its applier re-builds
that worklist fresh on every run and refuses a pick whose index no longer points at
the candidate it was judged on. So after anything that shifts the candidates (a
tightened fetcher pattern, a refreshed corpus page), the committed picks go stale and
the next applier run drops their nodes. This tool re-maps each pick onto the candidate
carrying its ``qid`` in the fresh build and updates its index
(``lib.worklist_io.reanchor``); a pick whose qid vanished, or whose drug the build no
longer offers, is reported and blocks the write: it needs a re-judge, never a silent
drop.

The workflow after a pattern or page change::

    python tools/fetch/fetch_excretion.py            # rebuild the worklist
    python tools/sourcing/reanchor_picks.py fetch_excretion --write
    python tools/sourcing/apply_excretion.py         # re-gate; the cache must not move
    NEURARIUM_SLOW_TESTS=1 python -m unittest discover -t tools/tests -s tools/tests \\
        -p test_judged_picks_resolve.py             # every pick resolves on a fresh build

Usage (repo root)::

    python tools/sourcing/reanchor_picks.py fetch_excretion [--judged PATH] [--write]

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent           # repo root
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))

from lib import cache_io, worklist_io                          # noqa: E402

CACHE = ROOT / "tools" / "generated_cache"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fetcher", help="the tools/fetch module name, e.g. fetch_excretion")
    ap.add_argument("--judged", type=Path,
                    help="the judged file (default tools/generated_cache/<stem>_judged.json)")
    ap.add_argument("--write", action="store_true",
                    help="write the re-anchored judged file (default: report only)")
    args = ap.parse_args()
    stem = args.fetcher.removeprefix("fetch_")
    judged_path = args.judged or CACHE / f"{stem}_judged.json"
    offered = importlib.import_module(args.fetcher).build()
    judged = worklist_io.read(judged_path)
    moved, problems = worklist_io.reanchor(judged, offered)
    shifted = sum(1 for did, picks in moved.items() if not did.startswith("_")
                  for old, new in zip(judged.get(did) or [], picks or [])
                  if isinstance(old, dict) and isinstance(new, dict)
                  and old.get("index") != new.get("index"))
    for p in problems:
        print(f"[problem] {p}")
    print(f"[ok] {shifted} pick(s) re-indexed, {len(problems)} problem(s)")
    if args.write:
        if problems:
            print("[!] not written: review the problems first (a vanished qid needs a re-judge)")
            return 1
        cache_io.write(judged_path, moved)
        print(f"[ok] wrote {judged_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
