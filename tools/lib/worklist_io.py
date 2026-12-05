"""Shared helper for the ``--only`` scoped rebuild of an LLM worklist.

Every worklist under ``tools/generated_cache/`` is answered **by index** into a committed
``*_judged.json``. A scoped (``--only``) rebuild that overwrote the whole file would orphan
every other entry's already-applied picks (it once dropped 5600 lines of candidates), so a
scoped build is **merged** into the existing worklist instead.

:func:`write` is the one way a fetcher saves a worklist: it stamps every candidate's
``qid`` fingerprint first (``pipeline.judged``), so the judge can echo it and the applier
can refuse a pick whose index has since shifted onto another sentence.

:func:`read` is the matching way an applier loads its worklist or ``*_judged.json``.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lib import cache_io
from lib.key_order import in_order
from pipeline.judged import stamp


def merge_scoped(existing: dict, scoped: dict, key: str, order) -> dict:
    """Merge a scoped build into ``existing``: entries under ``key`` are merged (scoped
    wins per entry), every other top-level field is taken from the fresh ``scoped`` build.

    ``order`` is the key sequence the fetcher's FULL build walks (the drug roster, the
    owner table, ...): the merged entries are put in it, so a scoped run writes exactly
    the bytes a full run would (a new key lands at its roster place, not last).

    >>> merge_scoped({"v": 1, "d": {"x": 1, "z": 2}}, {"v": 2, "d": {"y": 3}}, "d", "xyz")
    {'v': 2, 'd': {'x': 1, 'y': 3, 'z': 2}}
    """
    out = {**existing, **{k: v for k, v in scoped.items() if k != key}}
    out[key] = in_order({**existing.get(key, {}), **scoped.get(key, {})}, order)
    return out


def merge_scoped_list(existing: list, scoped: list, key: str, order) -> list:
    """The list-shaped twin of :func:`merge_scoped`: entries matched on ``entry[key]``,
    a scoped entry replacing its old self, the result put in the full build's ``order``.

    >>> merge_scoped_list([{"k": "a", "v": 1}, {"k": "c", "v": 2}],
    ...                   [{"k": "c", "v": 3}, {"k": "b", "v": 4}], "k", "abc")
    [{'k': 'a', 'v': 1}, {'k': 'b', 'v': 4}, {'k': 'c', 'v': 3}]
    """
    fresh = {e[key]: e for e in scoped}
    out = [fresh.pop(e[key], e) for e in existing]
    return in_order(out + list(fresh.values()), order, key=lambda e: e[key])


def merge_scoped_ids(existing: dict, scoped: dict, only, order) -> dict:
    """Merge a scoped build of an id-keyed mapping into ``existing``.

    Every id in ``only`` is re-decided by ``scoped`` (kept when it still has candidates,
    dropped when it no longer does), every other entry is kept untouched, and the result
    is put in the full build's ``order``. With no ``only`` the build was a full one and
    wins outright.

    >>> merge_scoped_ids({"a": 1, "c": 3, "d": 4}, {"b": 9}, {"b", "d"}, "abcd")
    {'a': 1, 'b': 9, 'c': 3}
    >>> merge_scoped_ids({"a": 1}, {"b": 2}, None, "ab")
    {'b': 2}
    """
    if not only:
        return scoped
    out = {k: v for k, v in existing.items() if k not in only or k in scoped}
    out.update(scoped)
    return in_order(out, order)


def shown(path, root) -> Path:
    """``path`` relative to ``root`` for a fetcher's log line, else ``path`` unchanged: a
    ``--out`` outside the repo (a scratch rebuild) must not crash after the write.

    >>> str(shown(Path("/r/tools/x.json"), Path("/r"))), str(shown(Path("/tmp/x.json"), Path("/r")))
    ('tools/x.json', '/tmp/x.json')
    """
    path = Path(path)
    return path.relative_to(root) if path.is_relative_to(root) else path


def write(path, worklist, name=None) -> None:
    """Stamp ``qid`` on every candidate of ``worklist`` and write it in its cache's format
    (``lib/cache_io``; ``name`` picks it when ``path`` is not the cache's own file)."""
    cache_io.write(path, stamp(worklist), name=name)


def read(path, required: bool = True, default: Any = None) -> Any:
    """The parsed JSON of a worklist or judged file.

    Parameters
    ----------
    path
        The file (``str`` or ``Path``), read as UTF-8.
    required
        When true (the default) a missing file raises ``FileNotFoundError``: an applier
        run before its fetcher should stop, not apply nothing. When false a missing
        file returns ``default`` (a judge pass that has not run yet is "no picks").
    default
        What an absent, not-required file reads as.

    Returns
    -------
    Any
        The parsed document, or ``default``.

    A file that exists but does not parse always raises (``json.JSONDecodeError``),
    whatever ``required`` says: a truncated judged file must never read as "no picks".
    """
    path = Path(path)
    if not required and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))
