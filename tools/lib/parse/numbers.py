"""Reading and writing one figure, shared by the fetchers, appliers and generators.

:func:`number` reads a figure as written, the comma's meaning chosen per corpus: a French
RCP or an abstract writes "1,5" for 1.5 (``comma="decimal"``), a guideline table or a Ki
sentence writes "1,200" for 1200 (``comma="thousands"``), a CSV column writes neither
(``comma=None``, so a comma fails like any other junk). :func:`fmt_number` /
:func:`fmt_range` write a figure back the shortest way (``5.0`` -> ``"5"``,
``76.1, 85`` -> ``"76.1-85"``), as node keys and claim sentences show it.

Stdlib only (``generate_data.py`` imports it). Built with the help of Claude Code.
"""
from __future__ import annotations

from typing import Any

_RAISE = object()
# what a comma becomes before float() reads the text
_COMMA = {"decimal": ".", "thousands": "", None: ","}


def number(text: Any, *, comma: str | None = "decimal", integral: bool = False,
           default: Any = _RAISE) -> Any:
    """One written figure as a float.

    ``integral`` hands a whole figure back as an int (a table's "300" stays ``300``);
    ``default`` is returned instead of raising on unreadable input (junk, ``None``).

    >>> number("1,5"), number("1,200", comma="thousands", integral=True)
    (1.5, 1200)
    >>> number("n/a", comma=None, default=None) is None
    True
    """
    try:
        v = float(text.replace(",", _COMMA[comma]) if isinstance(text, str) else text)
    except (TypeError, ValueError):
        if default is _RAISE:
            raise
        return default
    return int(v) if integral and v.is_integer() else v


def fmt_number(x: float) -> str:
    """``x`` the shortest way: ``5.0`` -> ``"5"``, ``37.5`` -> ``"37.5"``."""
    return f"{x:g}"


def fmt_range(lo: float, hi: float | None = None) -> str:
    """``lo``, or ``lo-hi`` when a top is given: ``"76.1"``, ``"60-80"``."""
    return fmt_number(lo) + (f"-{fmt_number(hi)}" if hi is not None else "")
