"""Structure collectives: every collective names emitted structures only, is sourced,
grades its Wikipedia link, and has a unique id.

Part of the ``tools/check_data.py`` checker (see docs/DATA_CHECKS.md); the collective
quotes themselves are gated with every other quote by the quote-table sweep.
"""


def check_collectives(report, structures, collectives):
    report.header("Structure collectives")
    sids = {s.get("id") for s in structures}
    seen = set()
    for c in collectives:
        cid = c.get("id")
        if cid in seen:
            report.error(f"collective {cid}: duplicate id")
        seen.add(cid)
        members = c.get("structures") or []
        bases = {m.removesuffix("_L").removesuffix("_R") for m in members}
        if not bases:
            report.error(f"collective {cid}: no member structure")
        elif len(bases) == 1 and not c.get("unmodeled"):
            # One modeled structure and nothing else is a synonym (a structure alias),
            # not a collective; the ventral striatum passes on its unmodeled parts.
            report.error(f"collective {cid}: a single member and no unmodeled part "
                         "(make it an alias of that structure instead)")
        for sid in set(members) - sids:
            report.error(f"collective {cid}: structure {sid!r} is not emitted")
        if not c.get("sources"):
            report.error(f"collective {cid}: no source (every node must be sourceable)")
        if c.get("wikipedia") and not c.get("wikipedia_provenance"):
            report.error(f"collective {cid}: wikipedia link without a grade")
    report.ok(f"{len(collectives)} collective(s), "
              f"{sum(1 for c in collectives if c.get('sources'))} sourced")
