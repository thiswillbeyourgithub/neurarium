"""An offline fetcher re-run against the current ``data_sources/`` must reproduce its
committed ``tools/generated_cache/`` file byte for byte.

Three ways a committed cache stopped reproducing slipped past every test: a proposals file
whose fetcher filtered on a state its own applier consumes (it re-ran to ``{}``), a
``--no-fetch`` lookup keyed by a redirect title instead of the stored one, and a worklist
never rebuilt after its matching rule changed. Each is caught here the same way: rebuild into
a scratch path, compare with the committed bytes.

Author-side: skipped on a clone without ``data_sources/``. ``FAST`` always runs there;
``SLOW`` (tens of seconds each) runs only with ``NEURARIUM_SLOW_TESTS=1``.

Every refreshed cache is listed; ``projection_worklist`` reproduces but is left out on
runtime alone (about 17 minutes of single-threaded window matching).
Add one here once its cache has been refreshed.

Built with the help of Claude Code.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE = ROOT / "tools" / "generated_cache"

# fetcher script (tools/fetch/<name>.py) -> the committed cache its default --out writes.
FAST = {
    "fetch_category_worklist": "category_worklist.json",
    "fetch_drug_history": "drug_history_worklist.json",
    "fetch_half_life": "half_life_worklist.json",
    "fetch_originator": "originator_worklist.json",
    "fetch_pharmacokinetics": "pk_worklist.json",
    "fetch_seizure_threshold": "seizure_threshold_worklist.json",
}
SLOW = {
    "fetch_cyp_worklist": "cyp_worklist.json",
    "fetch_formulation_worklist": "formulation_worklist.json",
    "fetch_prodrug_worklist": "prodrug_worklist.json",
    "fetch_classification_worklist": "classification_worklist.json",
    "fetch_binding_direction_tables": "binding_directions_tables.json",
    "fetch_food_interactions": "food_interactions_worklist.json",
    "fetch_tmax": "tmax_worklist.json",
    "fetch_receptor_effects": "receptor_effects_worklist.json",
    # --no-fetch: without it the fetcher would download a page it has not stored.
    "fetch_metabolite_bindings": ("metabolite_bindings_worklist.json", ["--no-fetch"]),
}

# A fetcher that needs a third-party module (every other one is stdlib-only, and these
# ship their deps inline for `uv run`) -> that module. Consulted by every loop below, so
# a plain `python` run of the suite skips exactly the scripts it cannot import instead of
# erroring on them; one line here covers a new such fetcher in all of them.
NEEDS_MODULE = {
    "fetch_metabolite_bindings": "bs4",
    "fetch_binding_direction_tables": "bs4",
}

# Every fetcher whose --only run merges into its committed worklist (``worklist_io.merge_scoped*``)
# -> (cache, where its keyed entries live: None = the top level, a field name, or
# ``("list", field)`` for a list of records keyed on ``field``, extra args). Its scoped
# run of one dropped middle key must write the committed bytes again: a scoped merge once
# appended that key last instead of at its full-run place. ``fetch_binding_gaps`` has no
# ``--out`` (its merge is covered in ``test_worklist_order``).
SCOPED = {
    "fetch_tmax": ("tmax_worklist.json", None, []),
    "fetch_half_life": ("half_life_worklist.json", None, []),
    "fetch_excretion": ("excretion_worklist.json", None, []),
    "fetch_bioavailability": ("bioavailability_worklist.json", None, []),
    "fetch_occupancy": ("drug_occupancy_worklist.json", None, []),
    "fetch_cyp_worklist": ("cyp_worklist.json", "drugs", []),
    "fetch_category_worklist": ("category_worklist.json", "drugs", []),
    "fetch_prodrug_worklist": ("prodrug_worklist.json", "drugs", []),
    "fetch_formulation_worklist": ("formulation_worklist.json", "drugs", []),
    "fetch_drug_history": ("drug_history_worklist.json", "drugs", []),
    "fetch_originator": ("originator_worklist.json", "drugs", []),
    "fetch_receptor_effects": ("receptor_effects_worklist.json", "owners", []),
    "fetch_demographics": ("demographics_worklist.json", "owners", []),
    "fetch_release_modulation": ("release_modulation_worklist.json", "owners", []),
    "fetch_projection_worklist": ("projection_worklist.json", "projections", []),
    "fetch_metabolite_bindings": ("metabolite_bindings_worklist.json", ("list", "key"),
                                  ["--no-fetch"]),
}


def without_middle(doc, where) -> tuple[object, str]:
    """``doc`` with its middle keyed entry removed, and that entry's key."""
    if isinstance(where, tuple):
        field = where[1]
        mid = doc[len(doc) // 2][field]
        return [e for e in doc if e[field] != mid], mid
    entries = doc if where is None else doc[where]
    mid = list(entries)[len(entries) // 2]
    kept = {k: v for k, v in entries.items() if k != mid}
    return (kept if where is None else {**doc, where: kept}), mid


def rebuilt(script: str, out_dir: Path, extra: list[str] = ()) -> bytes:
    """Run ``script`` offline with ``--out`` in ``out_dir`` (+ ``extra``), return what it wrote."""
    out = out_dir / f"{script}.json"
    subprocess.run([sys.executable, str(ROOT / "tools" / "fetch" / f"{script}.py"),
                    "--out", str(out), *extra], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out.read_bytes()


@unittest.skipUnless((ROOT / "data_sources").is_dir(), "author-side: needs data_sources/")
class CacheReproducibleTest(unittest.TestCase):

    def skip_without_dep(self, script: str) -> None:
        """Skip this subTest when ``script`` needs a module this interpreter lacks."""
        need = NEEDS_MODULE.get(script)
        if need and not importlib.util.find_spec(need):
            self.skipTest(f"{script} needs {need}")

    def check(self, table: dict[str, str]) -> None:
        # Inside the repo: some fetchers print their --out relative to it.
        with tempfile.TemporaryDirectory(dir=ROOT, prefix=".repro_") as tmp:
            for script, cache in table.items():
                cache, extra = cache if isinstance(cache, tuple) else (cache, [])
                with self.subTest(script=script):
                    self.skip_without_dep(script)
                    self.assertEqual(rebuilt(script, Path(tmp), extra), (CACHE / cache).read_bytes(),
                                     f"{script} no longer reproduces {cache}")

    def test_fast_fetchers_reproduce_their_cache(self):
        self.check(FAST)

    @unittest.skipUnless(os.environ.get("NEURARIUM_SLOW_TESTS") == "1",
                         "slow: set NEURARIUM_SLOW_TESTS=1")
    def test_slow_fetchers_reproduce_their_cache(self):
        self.check(SLOW)

    def test_scoped_runs_reproduce_their_cache(self):
        """Class-wide guard for the scoped merge order: drop the middle entry from a copy
        of the committed worklist, rebuild it with ``--only <that key>``, expect the
        committed bytes. A scoped run is cheap, so this runs without the slow flag."""
        with tempfile.TemporaryDirectory(dir=ROOT, prefix=".repro_") as tmp:
            for script, (cache, where, extra) in SCOPED.items():
                with self.subTest(script=script):
                    self.skip_without_dep(script)
                    committed = (CACHE / cache).read_bytes()
                    doc, mid = without_middle(json.loads(committed), where)
                    (Path(tmp) / f"{script}.json").write_text(json.dumps(doc), "utf-8")
                    self.assertEqual(rebuilt(script, Path(tmp), [*extra, "--only", mid]),
                                     committed, f"{script} --only {mid} reorders {cache}")


if __name__ == "__main__":
    unittest.main()
