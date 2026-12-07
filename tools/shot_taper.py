#!/usr/bin/env python
# /// script
# requires-python = ">=3.9"
# dependencies = ["playwright>=1.40"]
# ///
"""Render the taper planner README pictures (screenshot.<lang>.png + schedule.<lang>.png).

Loads ``taper.html`` on a fixed plan written in its URL hash (the planner's own ``tp*``
keys, see docs/DRUGS.md "Taper planner"), once per UI language (README.md shows the
English pictures, README.fr.md the French ones), and saves two clips of the page:
``screenshot`` runs from the page header down to the tier line under the "Modeled course" plots,
``schedule`` holds the step-by-step schedule and the "To prescribe" count. Rerun it
whenever the planner's look or the drug's data changes so the README pictures stay
current::

    uv run tools/shot_taper.py                  # -> public/taper/screenshot.{en,fr}.png + schedule.{en,fr}.png
    uv run tools/shot_taper.py --lang fr --hash "#tpd=sertraline&tpdose=100" --out-dir /tmp

The pictures live next to the READMEs so the relative links work both on GitHub and on
the copy the site serves. It reuses ``tools/shot.py``'s throwaway dev server; the plots
are SVG, so no WebGL flags are needed. Built with the help of Claude Code.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shot import REPO_ROOT, dev_server, set_lang  # noqa: E402

DEFAULT_OUT_DIR = REPO_ROOT / "public" / "taper"
LANGS = ("en", "fr")

# The README's plan: citalopram 40 mg/day over the default 8 weeks. It shows every tier-A
# feature at once: a measured PET ED50, a scored tablet cut in quarters, and the late steps
# that only a 2-3 day intake cycle can make.
DEFAULT_HASH = "#tpd=citalopram&tpdose=40"

# The vertical extent of each picture, as [top element, bottom element] selectors: the
# clip runs from the first one's top edge to the second one's bottom edge, full width.
# The output is built by js/taper/main.js (the plots section) then js/taper/report.js
# (the tier line, then the schedule, prescription and caveats sections), in that order.
CLIPS = {
    "screenshot": (".dmp-header", "#tp-out .tp-tier"),
    "schedule": ("#tp-out .tp-tier + .tp-section", "#tp-out .tp-tier + .tp-section + .tp-section"),
}

CLIP_BOX = """([top, bottom]) => {
  const a = document.querySelector(top).getBoundingClientRect();
  const b = document.querySelector(bottom).getBoundingClientRect();
  const pad = 12;
  return {x: 0, y: a.top + scrollY - pad, width: document.documentElement.clientWidth,
          height: b.bottom - a.top + 2 * pad};
}"""


def capture(page, base: str, view_hash: str, lang: str, out_dir: Path) -> list[Path]:
    """Load the planner in ``lang`` on ``view_hash`` and save every CLIPS picture."""
    set_lang(page, lang)
    page.goto(f"{base}taper.html{view_hash}")
    page.wait_for_selector("#tp-out .tp-plots svg", timeout=30000)
    page.wait_for_timeout(1000)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, sel in CLIPS.items():
        out = out_dir / f"{name}.{lang}.png"
        page.screenshot(path=str(out), clip=page.evaluate(CLIP_BOX, list(sel)), full_page=True)
        written.append(out)
    return written


def main() -> int:
    """Parse the CLI, capture the pictures for each language, return a process exit code."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--hash", default=DEFAULT_HASH, help="the plan, as a URL hash")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="where the pictures are written")
    ap.add_argument("--width", type=int, default=1000, help="viewport width, CSS px")
    ap.add_argument("--lang", choices=LANGS, action="append",
                    help="UI language to render (repeatable; default: every one)")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    with dev_server() as base, sync_playwright() as p:
        browser = p.chromium.launch()
        for lang in args.lang or LANGS:
            # A fresh page per language: the init script that picks it is per page.
            page = browser.new_page(viewport={"width": args.width, "height": 900}, device_scale_factor=2)
            page.on("pageerror", lambda e, lang=lang: errors.append(f"{lang}: {e}"))
            for out in capture(page, base, args.hash, lang, args.out_dir):
                print(f"wrote {out}")
            page.close()
        browser.close()
    if errors:
        print("page errors:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
