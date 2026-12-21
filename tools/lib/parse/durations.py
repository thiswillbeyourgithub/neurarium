"""Duration parsing shared by the pharmacokinetics passes (T½, Tmax, formulations):
``durations_in`` / ``durations_in_fr`` turn one English / French line into
``{hours, hours_max?}`` records (``durations_in_abstract`` for a paper's terse shape),
``SPREAD`` is a ``± sd`` spread, ``PEAK_RE`` spots a line naming a peak, and
``sentences`` cuts a stored page into its checkable units. Stdlib only.

Built with the help of Claude Code.
"""
from __future__ import annotations

import re

from .numbers import number


# One number, with a decimal point or a decimal comma ("1,5"; one or two digits after the
# comma, so a "1,000" thousands separator is never read as 1.0; written `\d\d?`, not `{1,2}`,
# because `_AMOUNT_FR` is a `str.format` template). It never starts or ends
# inside another number: "1,5 hours" is 1.5 h, never its "5" (a truncated figure is a
# wrong figure, and ``tools/tests/test_durations.py`` checks every returned value is a
# whole number of its input).
_INT = r"(?<!\d)(?<!\d[.,])\d+"
_NUM = _INT + r"(?:\.\d+|,\d\d?(?!\d))?(?![.,]?\d)"

# A ± spread ("± 24%", "+/- 0.47", "±24,5 %"): never a range and never a figure of its own,
# so a reader strips it first (shared with ``data_generators.bioavailability``).
SPREAD = re.compile(r"(?:±|\+/-|\+-)\s*\d+(?:[.,]\d+)?\s*%?")


def _range_re(units: str) -> re.Pattern:
    """One English duration: a number, optionally a range, then one of ``units``.

    A range is "X-Y" (the en dash Stahl uses, "24–48"), "X to Y", or "between X and Y";
    a bare "X and Y" is a list, never a range. A compound adjective hyphenates the unit
    ("23–45-hour half-life"), so a hyphen may stand where the space would.
    """
    return re.compile(
        rf"(?P<between>\bbetween\s+)?(?P<lo>{_NUM})\s*"
        rf"(?:[-–]|to|(?(between)and|(?!)))?\s*(?P<hi>{_NUM})?(?:\s*|-)(?P<unit>{units})s?\b",
        re.IGNORECASE)


_DURATION = _range_re(r"minute|min|hour|hr|day|week")


def _repeated_range_re(units: str) -> re.Pattern:
    """A range with the unit repeated after each number: "0.8 hour to 1 hour".

    Dailymed labels write ranges this way ("on average 1.6 hours to 2 hours"); the
    simple pattern above reads them as two independent points because the unit sits
    between the numbers. Matched first and blanked out so the simple pattern never
    sees the pieces.
    """
    return re.compile(
        rf"(?P<lo>{_NUM})\s*(?P<unit1>{units})s?\s+(?:to|[-–])\s+"
        rf"(?P<hi>{_NUM})\s*(?P<unit2>{units})s?\b",
        re.IGNORECASE)


_DURATION_REPEATED = _repeated_range_re(r"minute|min|hour|hr|day|week")


_UNIT_HOURS = {
    "minute": 1 / 60, "min": 1 / 60,
    "hour": 1.0, "hr": 1.0, "h": 1.0,
    "day": 24.0, "week": 168.0,
}


def _record(m: re.Match) -> dict:
    """One ``_range_re`` match as ``{hours, hours_max?}`` (a reversed range keeps its low end)."""
    unit = _UNIT_HOURS[m.group("unit").lower()]
    lo = number(m.group("lo")) * unit
    rec = {"hours": round(lo, 3)}
    if m.group("hi"):
        hi = number(m.group("hi")) * unit
        if hi >= lo:
            rec["hours_max"] = round(hi, 3)
    return rec


def _unspread(line: str) -> str:
    """``line`` with each ± spread blanked, offsets kept ("6.5 ± 1.5 h" states 6.5 h only)."""
    return SPREAD.sub(lambda m: " " * len(m.group()), line)


def parse_duration(line: str) -> dict | None:
    """Parse the first duration in ``line`` into ``{hours, hours_max?}`` (or None).

    Chooses the unit from the matched token and converts to canonical hours; a range
    ("24-48 hours") yields ``hours`` + ``hours_max``. Returns None when the line names
    no ``<number> <time-unit>`` duration.

    Parameters
    ----------
    line
        A candidate half-life line.

    Returns
    -------
    dict or None
        ``{"hours": float, "hours_max": float?}`` or None.
    """
    return next(iter(durations_in(line)), None)


# A line worth offering: it names a PEAK. Kept permissive on purpose (a worklist
# vetoes nothing), but it must name the peak itself, never merely an "onset", which is
# the clinical-effect fact this pass must not confuse with a Tmax.
PEAK_RE = re.compile(
    r"(t\s*_?max\b|\bc\s*max\b|peak\s+(?:plasma|serum|blood)|"
    r"peak\s+(?:plasma\s+|serum\s+)?(?:concentration|level)|"
    # "maximum plasma level", "maximal venous blood drug concentration": a level or a
    # concentration must follow, so "maximum dose" / "maximal effect" stay out.
    r"maxim(?:um|al)\s+(?:venous\s+|arterial\s+)?(?:plasma\s+|serum\s+|blood\s+)?"
    r"(?:drug\s+)?(?:concentration|level)|time\s+to\s+peak|"
    r"reach(?:es|ed|ing)?\s+(?:its\s+)?peak|"
    # French (corpus #16 BDPM RCPs): "concentrations plasmatiques maximales", "pic
    # plasmatique", "taux plasmatique maximal". Phrases no English page holds, so the
    # English scan is unchanged.
    r"concentrations?\s+(?:plasmatiques?\s+|s[ée]riques?\s+)?maximales?|"
    r"taux\s+(?:plasmatiques?\s+|s[ée]riques?\s+)?maxim(?:al|aux|um)|"
    r"pics?\s+(?:plasmatiques?|s[ée]riques?|de\s+concentration))", re.IGNORECASE)


def durations_in(line: str) -> list[dict]:
    """Every ``{hours, hours_max?}`` duration stated in one line, left to right.

    The applier gates a judged Tmax against this list, so a number the quote does not
    contain cannot be written. :func:`parse_duration` is its first record, since the two
    passes must agree on what "2-4 h" means.

    >>> durations_in("maximal concentration between 1.5 and 3 hours after a dose")
    [{'hours': 1.5, 'hours_max': 3.0}]
    >>> durations_in("a half-life of 6.5 ± 1.5 hours")
    [{'hours': 6.5}]
    >>> durations_in("on average 0.8 hour to 1 hour (0.3 hour to 4.5 hours)")
    [{'hours': 0.8, 'hours_max': 1.0}, {'hours': 0.3, 'hours_max': 4.5}]

    Parameters
    ----------
    line
        A candidate line.

    Returns
    -------
    list of dict
        One record per duration found; empty when the line states none.
    """
    text = _unspread(line)                                     # keeps offsets for ordering
    found: list[tuple[int, dict]] = []
    for m in _DURATION_REPEATED.finditer(text):
        lo = number(m.group("lo")) * _UNIT_HOURS[m.group("unit1").lower()]
        hi = number(m.group("hi")) * _UNIT_HOURS[m.group("unit2").lower()]
        rec = {"hours": round(lo, 3)}
        if hi >= lo:
            rec["hours_max"] = round(hi, 3)
        found.append((m.start(), rec))
        text = text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]
    found += [(m.start(), _record(m)) for m in _DURATION.finditer(text)]
    return [rec for _, rec in sorted(found, key=lambda f: f[0])]


# A paper abstract's terse shape, kept apart from ``_DURATION`` so the label and book
# corpora's parsed durations never change under them: the bare "h" unit, the mean with
# its spread after it ("0.94 +/- 0.47 h" is 0.94 h, never 0.47 h), and a list sharing one
# unit ("2.1 and 2.6 h" is two durations, the second often a metabolite's).
_UNIT_ABSTRACT = r"(?P<unit>minute|min|hour|hr|h|day|week)s?\b"
_BETWEEN_BEFORE = re.compile(r"\bbetween\s+$", re.IGNORECASE)
_DURATION_ABSTRACT = _range_re(r"minute|min|hour|hr|h|day|week")
_LIST_ABSTRACT = re.compile(
    rf"(?P<nums>{_NUM}(?:\s*(?:,\s*(?:and\s+)?|and\s+){_NUM})+)\s*{_UNIT_ABSTRACT}",
    re.IGNORECASE)


def durations_in_abstract(line: str) -> list[dict]:
    """:func:`durations_in` for a paper abstract (corpus #17), left to right.

    >>> durations_in_abstract("absorbed rapidly (tmax = 0.94 +/- 0.47 h)")
    [{'hours': 0.94}]
    >>> durations_in_abstract("obtained in an average time of 2.1 and 2.6 h (tmax)")
    [{'hours': 2.1}, {'hours': 2.6}]
    >>> durations_in_abstract("peaking between 1,5 and 3 h")
    [{'hours': 1.5, 'hours_max': 3.0}]
    """
    text = _unspread(line)                                     # keeps offsets for ordering
    found: list[tuple[int, dict]] = []
    for m in _LIST_ABSTRACT.finditer(text):
        if _BETWEEN_BEFORE.search(text, 0, m.start()):         # "between 1 and 2 h": a range
            continue
        unit = _UNIT_HOURS[m.group("unit").lower()]
        found += [(m.start() + n.start(), {"hours": round(number(n.group()) * unit, 3)})
                  for n in re.finditer(_NUM, m.group("nums"))]
        text = text[:m.start()] + " " * (m.end() - m.start()) + text[m.end():]
    found += [(m.start(), _record(m)) for m in _DURATION_ABSTRACT.finditer(text)]
    return [rec for _, rec in sorted(found, key=lambda f: f[0])]


# The French duration shape of an RCP: "1 heure", "1,5 h", "1 h 30", "1 à 3 heures",
# "entre 2 et 4 heures", "30 min à 1 heure 30", "30 minutes". Separate from
# the English table above so the English corpora's parsed durations
# never change under them.


_UNIT_FR = r"(?:heures?|h|minutes?|min|jours?|semaines?)(?![^\W\d_])"


# One amount: "1,5 h", "30 minutes", or hours-and-minutes "1 h 30" / "1h30" / "1 heure 30".
_AMOUNT_FR = (rf"(?:(?P<{{g}}h>{_INT})\s*h(?:eures?)?\s*(?P<{{g}}m>[0-5]\d)(?!\s*(?:%|\d|[.,]\d))"
              rf"|(?P<{{g}}n>{_NUM})\s*(?P<{{g}}u>{_UNIT_FR})?)")


_DURATION_FR = re.compile(
    r"(?P<entre>\bentre\s+)?" + _AMOUNT_FR.format(g="lo")
    + r"(?:\s*(?P<conn>[-–]|à|et)\s*" + _AMOUNT_FR.format(g="hi") + r")?",
    re.IGNORECASE)


_UNIT_HOURS_FR = {"heure": 1.0, "h": 1.0, "minute": 1 / 60, "min": 1 / 60,
                  "jour": 24.0, "semaine": 168.0}


def _hours_fr(m, g: str, unit: str | None) -> float | None:
    """One matched amount in hours, or None when it carries no unit."""
    if m.group(f"{g}h"):
        return int(m.group(f"{g}h")) + int(m.group(f"{g}m")) / 60
    unit = (m.group(f"{g}u") or unit or "").lower().rstrip("s")
    if not unit:
        return None
    return number(m.group(f"{g}n")) * _UNIT_HOURS_FR[unit]


def durations_in_fr(line: str) -> list[dict]:
    """``durations_in`` for a French line (decimal comma, "à" ranges, "1 h 30").

    A range's low end borrows the high end's unit ("1 à 3 heures"). "et" joins a range
    only after "entre": "en 2 et 3 heures respectivement" is two values, not a range.

    >>> durations_in_fr("un Tmax atteint en 1 heure environ")
    [{'hours': 1.0}]
    >>> durations_in_fr("entre 1,5 et 3 heures, ou 30 minutes")
    [{'hours': 1.5, 'hours_max': 3.0}, {'hours': 0.5}]
    >>> durations_in_fr("30 min à 1 heure 30 plus tard; environ 1h30 après")
    [{'hours': 0.5, 'hours_max': 1.5}, {'hours': 1.5}]
    >>> durations_in_fr("atteintes respectivement en 2 et 3 heures")
    [{'hours': 2.0}, {'hours': 3.0}]
    """
    out: list[dict] = []
    for m in _DURATION_FR.finditer(_unspread(line)):
        has_hi = bool(m.group("hih") or m.group("hin"))
        hi = _hours_fr(m, "hi", None) if has_hi else None
        hi_unit = m.group("hiu") if has_hi else None
        lo = _hours_fr(m, "lo", hi_unit if has_hi else None)
        if lo is None:
            continue
        lo = round(lo, 3)
        if hi is None:
            out.append({"hours": lo})
        elif m.group("conn").lower() == "et" and not m.group("entre"):
            out += [{"hours": lo}, {"hours": round(hi, 3)}]
        elif hi >= lo:
            out.append({"hours": lo, "hours_max": round(hi, 3)})
        else:
            out.append({"hours": lo})
    return out


def durations_for(corpus: str):
    """The duration parser for a quote from ``corpus``, in its page's language and shape."""
    if corpus in ("bdpm", "wikipedia_fr"):
        return durations_in_fr
    return durations_in_abstract if corpus == "europepmc" else durations_in


def sentences(text: str):
    """Yield the page's checkable units: one sentence, or one flattened table row.

    A stored article keeps each table as ``"cell | cell | ..."`` lines, which carry no
    sentence punctuation, so splitting on ``.``/``;`` leaves such a row whole and it
    stays quotable verbatim exactly as the Ki passes quote it.
    """
    for raw in text.splitlines():
        line = raw.strip().lstrip("#*->").strip()
        if not line:
            continue
        for part in re.split(r"(?<=[.;])\s+", line):
            part = part.strip()
            if part:
                yield part
