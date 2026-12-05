"""Put entries back in a known key order: the one ranking helper the writers share.

Two writers need "these entries, in the order a reference sequence lists their keys":
``drugs_io.save_drugs`` (a record's fields back in their on-disk order) and the scoped
worklist merges in ``worklist_io`` (a newly scoped drug back at its roster position, so a
scoped run writes exactly what a full run would).

Built with the help of Claude Code.
"""
from __future__ import annotations

from typing import Callable, Iterable


def in_order(items, order: Iterable, key: Callable | None = None):
    """``items`` sorted by where ``order`` lists each one's key, stable.

    ``items`` is a dict (ranked on its keys, a dict returned) or a list (ranked on
    ``key(entry)``, a list returned). A key ``order`` does not list goes last, the
    unlisted ones keeping their relative order.

    >>> in_order({"c": 3, "x": 0, "a": 1}, ["a", "b", "c"])
    {'a': 1, 'c': 3, 'x': 0}
    >>> in_order([{"k": "c"}, {"k": "a"}], "abc", key=lambda e: e["k"])
    [{'k': 'a'}, {'k': 'c'}]
    """
    rank = {k: i for i, k in enumerate(order)}
    if isinstance(items, dict):
        return dict(sorted(items.items(), key=lambda kv: rank.get(kv[0], len(rank))))
    return sorted(items, key=lambda e: rank.get(key(e), len(rank)))
