"""``lib.parse.durations``: ranges, decimals, spreads, and a no-truncation guard.

"reaches its maximal concentration between 1.5 and 3 hours" (MDMA, Wikipedia) parsed as a
lone 3 h, because "between X and Y" was not a range; and "1,5 hours" parsed as 5 h, a
decimal comma losing its integer part. The guard at the bottom checks, over hand-made
traps and every line the committed duration worklists offer, that each returned figure
is a WHOLE number of its input (times a unit factor), so any later truncation fails.

Built with the help of Claude Code.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from lib.parse import durations as D  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
import fetch_tmax  # noqa: E402 (duration_parser: a routed paper reads like an abstract)

CACHE = ROOT / "tools" / "generated_cache"


class RangeTest(unittest.TestCase):
    def test_between_and_is_a_range(self):
        line = ("The MDMA concentration in the bloodstream starts to rise after about 30 "
                "minutes, and reaches its maximal concentration between 1.5 and 3 hours "
                "after oral administration .")
        want = [{"hours": 0.5}, {"hours": 1.5, "hours_max": 3.0}]
        self.assertEqual(D.durations_in(line), want)
        self.assertEqual(D.durations_in_abstract(line), want)
        self.assertEqual(D.durations_in("Between 30 and 90 minutes"),
                         [{"hours": 0.5, "hours_max": 1.5}])
        self.assertEqual(D.durations_in_abstract("between 2 and 4 h"),
                         [{"hours": 2.0, "hours_max": 4.0}])

    def test_entre_et_is_a_range(self):
        self.assertEqual(D.durations_in_fr("entre 2 et 4 heures"),
                         [{"hours": 2.0, "hours_max": 4.0}])
        self.assertEqual(D.durations_in_fr("entre 1,5 et 3 heures"),
                         [{"hours": 1.5, "hours_max": 3.0}])

    def test_hyphenated_compound_keeps_its_low_end(self):
        # Stahl's "23–45-hour half-life" read as a lone 45 h (the range ending in "-hour").
        for parser in (D.durations_in, D.durations_in_abstract):
            self.assertEqual(parser("Parent drug has 23–45-hour half-life"),
                             [{"hours": 23.0, "hours_max": 45.0}])
            self.assertEqual(parser("Parent drug 2–3-day half-life"),
                             [{"hours": 48.0, "hours_max": 72.0}])
            self.assertEqual(parser("a 5-hour half-life"), [{"hours": 5.0}])

    def test_bare_and_stays_a_list(self):
        # The label parser keeps its one-figure-per-unit reading, the abstract one a list.
        self.assertEqual(D.durations_in("2 and 3 hours"), [{"hours": 3.0}])
        self.assertEqual(D.durations_in_abstract("an average time of 2.1 and 2.6 h"),
                         [{"hours": 2.1}, {"hours": 2.6}])
        self.assertEqual(D.durations_in_fr("respectivement en 2 et 3 heures"),
                         [{"hours": 2.0}, {"hours": 3.0}])


class DecimalTest(unittest.TestCase):
    def test_decimal_comma_keeps_its_integer_part(self):
        self.assertEqual(D.durations_in("a peak at 1,5 hours"), [{"hours": 1.5}])
        self.assertEqual(D.durations_in_abstract("a peak at 1,5 h"), [{"hours": 1.5}])
        self.assertEqual(D.durations_in("between 1,5 and 3 hours"),
                         [{"hours": 1.5, "hours_max": 3.0}])

    def test_thousands_separator_is_not_a_decimal(self):
        self.assertEqual(D.durations_in("over 1,000 hours"), [])

    def test_parse_duration_is_the_first_record(self):
        self.assertEqual(D.parse_duration("a half-life of 1,5 hours, or 3 days"), {"hours": 1.5})


class SpreadTest(unittest.TestCase):
    def test_spread_is_one_value_never_a_range(self):
        self.assertEqual(D.durations_in("a half-life of 6.5 ± 1.5 hours"), [{"hours": 6.5}])
        self.assertEqual(D.durations_in_abstract("6.5 ± 1.5 h"), [{"hours": 6.5}])
        self.assertEqual(D.durations_in_fr("Tmax de 6,5 ± 1,5 h"), [{"hours": 6.5}])


# --- the no-truncation guard ------------------------------------------------------------

# Independent of the parser's own number regex, so a broken ``_NUM`` cannot hide itself:
# a maximal run of digits and separators is one number ("1,5" is 1.5, never 5).
_RUN = re.compile(r"\d[\d.,]*\d|\d")
_FACTORS = (1 / 60, 1.0, 24.0, 168.0)

# Lines a careless number regex truncates or misreads.
TRAPS = [
    "between 1.5 and 3 hours", "1,5 hours", "a peak at 12.5 hours", "between 1,5 and 3 hours",
    "6.5 ± 1.5 hours", "0.94 +/- 0.47 h", "1.63 ± 0.13 h and 1.83 ± 0.07 h", "2.1 and 2.6 h",
    "1,000 hours", "24–48 hours", "1.5-2.5 hr", "entre 1,5 et 3 heures", "1 h 30",
    "30 min à 1 heure 30", "6,5 ± 1,5 h", "10.25 hours", "2.75 days", "version 3.1.5 hours",
]


def _numbers(text: str) -> list[float]:
    out = []
    for run in _RUN.findall(text):
        try:
            out.append(float(run.replace(",", ".")))
        except ValueError:                       # "3.1.5": several separators, no one number
            pass
    return out


def explained(value: float, text: str) -> bool:
    """Is ``value`` hours a whole number of ``text`` in some unit (or a French "1 h 30")?"""
    nums = _numbers(text)
    if any(round(n * f, 3) == value for n in nums for f in _FACTORS):
        return True
    return any(round(a + b / 60, 3) == value for a, b in zip(nums, nums[1:]))


def unexplained(parser, line: str) -> list[float]:
    return [v for rec in parser(line) for v in (rec["hours"], rec.get("hours_max"))
            if v is not None and not explained(v, line)]


WORKLISTS = ("tmax_worklist.json", "half_life_worklist.json", "formulation_worklist.json",
             "pk_worklist.json")


def _offered_lines():
    """``(corpus, line)`` for every parsed candidate the committed duration worklists hold
    (any dict carrying a ``line`` and its ``durations`` / Stahl ``parsed``)."""
    def walk(node):
        if isinstance(node, dict):
            if "line" in node and ("durations" in node or "parsed" in node):
                yield node.get("corpus", "stahl"), node["line"]
            for v in node.values():
                yield from walk(v)
        elif isinstance(node, list):
            for v in node:
                yield from walk(v)
    for name in WORKLISTS:
        yield from walk(json.loads((CACHE / name).read_text(encoding="utf-8")))


class NoTruncationTest(unittest.TestCase):
    def test_guard_catches_a_truncated_figure(self):
        self.assertFalse(explained(5.0, "1,5 hours"))
        self.assertTrue(explained(1.5, "1 h 30"))

    def test_traps(self):
        for line in TRAPS:
            for parser in (D.durations_in, D.durations_in_abstract, D.durations_in_fr):
                with self.subTest(line=line, parser=parser.__name__):
                    self.assertEqual(unexplained(parser, line), [])

    def test_every_offered_line(self):
        lines = list(_offered_lines())
        self.assertGreater(len(lines), 100)
        for corpus, line in lines:
            with self.subTest(corpus=corpus, line=line[:80]):
                self.assertEqual(unexplained(D.durations_for(corpus), line), [])


# --- every stored duration is one its quote states --------------------------------------

DATA = ROOT / "tools" / "data"

# Stored values no parse of their quote yields, each for a reason that is not a misread.
NOT_REPARSED = {
    ("amphetamine_dl", "half_life"): "Stahl gives d- 10 h and l- 13 h, stored as the racemate's span",
    ("brotizolam", "half_life"): "drugbox \"2.6–6.9 h\": the label parser reads no bare \"h\"",
    ("naloxone", "half_life"): "drugbox \"1–1.5 h\": the label parser reads no bare \"h\"",
    ("primidone", "half_life"): "drugbox \"5-18 h\": the label parser reads no bare \"h\"",
    ("tramadol", "half_life"): "drugbox \"6.3 ± 1.4 h\": the label parser reads no bare \"h\"",
}


def _stored_durations():
    """``(owner id, key, value, sources)`` for every ``{hours}`` stored beside ``<key>_sources``,
    on a drug, one of its formulations, or a metabolite."""
    def walk(owner, node):
        if isinstance(node, dict):
            for key, val in node.items():
                if isinstance(val, dict) and "hours" in val and \
                        isinstance(node.get(key + "_sources"), list):
                    yield owner, key, val, node[key + "_sources"]
                yield from walk(owner, val)
        elif isinstance(node, list):
            for v in node:
                yield from walk(owner, v)
    for name in ("drugs_data.jsonl", "metabolites_data.jsonl"):
        for line in (DATA / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                yield from walk(rec["id"], rec)


def _key(rec):
    return round(rec["hours"], 3), (round(rec["hours_max"], 3) if rec.get("hours_max") else None)


class StoredDurationTest(unittest.TestCase):
    """Mescaline stored 3.6-5.3 h off "3.6 hours (range 2.6–5.3 hours)" and vigabatrin
    5-13 h off "5–8 hours in young adults, 12–13 hours in the elderly": neither range is
    written anywhere. A stored value must be one a parse of its quotes returns."""

    def test_every_stored_duration_is_read_off_its_quote(self):
        rows = list(_stored_durations())
        self.assertGreater(len(rows), 400)
        for owner, key, val, sources in rows:
            if (owner, key) in NOT_REPARSED:
                continue
            read = {_key(r) for s in sources
                    for r in fetch_tmax.duration_parser(s["corpus"], s.get("page"))(
                        s.get("quote", ""))}
            with self.subTest(owner=owner, key=key):
                self.assertIn(_key(val), read)

    def test_exceptions_are_live(self):
        held = {(owner, key) for owner, key, _, _ in _stored_durations()}
        self.assertEqual(set(NOT_REPARSED) - held, set())


if __name__ == "__main__":
    unittest.main()
