"""Where a source states a claim only in a **hedged** way (the ``hedged_claim`` badge).

The sibling of ``contradictions.py``. A contradiction is two graded sources saying
opposite things; a hedge is one source saying the thing *quietly*: it names the drug
among several others, calls the mechanism "one of several possible" ones, or otherwise
avoids stating it outright. The claim ships (the sentence really is on the page and
really is about this drug), but a flat green check would overstate it, so the node
carries an **uncertain** badge whose bullet quotes the hedging sentence.

The recurring shape is a **review's group listing**. A primary source states a drug's
mechanism outright; a later review file the drug under "for X, Y and Z, mechanism M is
one of several possible mechanisms", which supports that the drug acts there without
stating the mechanism as established or giving its direction. Both sentences are real.
Dropping the review would hide what the literature says; keeping it silently would let
the reader believe the mechanism is settled. So the row ships, flagged, with the hedge
quoted.

**Hand-curated, like** ``contradictions.py`` **and for the same reason**: a scan for
hedging words ("possible", "may", "one of several") over the stored articles returns
mostly sentences that hedge something *else* (a side effect, another drug, a class), so
the derivation would encode its own false positives as doubt. Each entry below was read
in context and written by hand, and the ordinary quote gate (``check_data.py`` family 5)
still confirms it verbatim on the cited page, exactly like the claim it qualifies.

One table, :data:`HEDGED`, keyed by the doubted node's **citation site** (the grammar of
``tools/sourcing/citation_site.py``), each mapping to the hedging source(s). Unlike a
denial, a hedging sentence is normally **one of the node's own sources** (it backs the
claim, just quietly), so it is filed on the node as well and the viewer prints the quote
once; ``tools/tests/test_generate.py`` holds that invariant, so the two copies cannot
drift. The applier is the shared :func:`~.uncertainty.apply_curated_uncertainty`;
``generate_data.py`` raises if a site names no emitted node (or two), so a re-run of a
fetcher cannot silently strip the flag.
"""
from __future__ import annotations

from typing import Any


def _europepmc(pmid: str, quote: str, llm: str = "mistral-5-flash") -> dict[str, Any]:
    """A hedge read off a stored Europe PMC page (corpus #17), judged like any quote."""
    return {"corpus": "europepmc", "page": pmid, "quote": quote,
            "provenance": "verified", "llm": llm}


HEDGED: dict[str, Any] = {
    # Stiripentol's GABA-A positive allosteric modulation. Wikipedia states it
    # outright ("a barbiturate-like effect, since it increases the duration of
    # opening of GABA-A receptor channels"); Greenfield's review of the molecular
    # mechanisms files stiripentol among five drugs for which "GABAAR modulation is
    # one of several possible antiseizure mechanisms", supporting the binding without
    # stating the direction or treating the mechanism as established. Judge
    # (mistral-5-flash): present, supports, hedged - no positive direction stated.
    "drug:stiripentol/bindings[gaba_a:pam]": _europepmc(
        "23683707",
        "For topiramate, felbamate, retigabine, losigamone and stiripentol, "
        "GABAAR modulation is one of several possible antiseizure mechanisms."),
}
