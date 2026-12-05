"""What a patient can take one of: the dose units a drug's French products offer.

Node kind ``drug_dose_units`` (BETA): ONE node per (drug, unit, release, amount, parts),
aggregated over the marketed oral single-active products offering it, read off ANSM's
public drug database (corpus #27 ``bdpm_compo``) by ``tools/fetch/fetch_dose_units.py``
into the committed ``tools/generated_cache/bdpm_dose_units.json`` (code read, no judge).
Examples::

    venlafaxine  {per: capsule, release: xr, amount: 37.5, parts: 1}
    cyamemazine  {per: tablet,  release: ir, amount: 25,   parts: 2}   # scored
    cyamemazine  {per: drop,    release: ir, amount: 1,    parts: 1}   # Tercian 40 mg/ml

``amount`` is mg per unit (per drop for a drop solution), ``parts`` the equal pieces a
scored tablet splits into (1, 2 or 4). ``release`` reuses ``formulations.RELEASES``. Every
node cites a product's composition line and, when the RCP supplied the drop size or the
split, that sentence. The taper planner (``public/taper.html``) builds every reachable
daily amount out of these.

Built with the help of Claude Code.
"""

from __future__ import annotations

from typing import Any, Callable

from . import caches, formulations
from lib.parse.numbers import fmt_number

CACHE = caches.CACHE_DIR / "bdpm_dose_units.json"

# Unit -> label. Order is display order.
PERS: dict[str, dict[str, str]] = {
    "tablet": {"en": "tablet", "fr": "comprimé"},
    "capsule": {"en": "capsule", "fr": "gélule"},
    "lyophilisate": {"en": "oral lyophilisate", "fr": "lyophilisat oral"},
    "lozenge": {"en": "lozenge", "fr": "pastille"},
    "sachet": {"en": "sachet", "fr": "sachet"},
    "drop": {"en": "drop", "fr": "goutte"},
}
PARTS = (1, 2, 4)

_DATA = caches.load(CACHE.name, required=False)


def meta_labels() -> dict[str, dict[str, str]]:
    """The ``dose_unit_pers`` meta map."""
    return caches.labels(PERS)


def drug_dose_units(drug_id: str, quote_sources: Callable, data: dict | None = None
                    ) -> dict[str, Any]:
    """The emitted ``dose_units`` field of one drug, or ``{}``. Validates each node so a
    hand edit of the cache fails the build instead of shipping a unit the planner would
    misread."""
    rows = ((data if data is not None else _DATA).get("drugs") or {}).get(drug_id) or []
    out, seen = [], set()
    for r in rows:
        key = (r.get("per"), r.get("release"), r.get("amount"), r.get("parts"))
        what = f"Drug {drug_id!r} dose unit {key!r}"
        if r.get("per") not in PERS:
            raise KeyError(f"{what}: unit not in dose_units.PERS")
        if r.get("release") not in formulations.RELEASES:
            raise KeyError(f"{what}: release not in formulations.RELEASES")
        amount = r.get("amount")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount <= 0:
            raise ValueError(f"{what}: amount must be a positive number of mg")
        if r.get("unit") != "mg":
            raise ValueError(f"{what}: unit must be mg")
        if r.get("parts") not in PARTS or (r["parts"] > 1 and r["per"] != "tablet"):
            raise ValueError(f"{what}: parts must be one of {PARTS}, >1 only for a tablet")
        if key in seen:
            raise ValueError(f"{what}: duplicate node")
        seen.add(key)
        products = r.get("products") or []
        if not products or not all(p.get("cis") and p.get("name") for p in products):
            raise ValueError(f"{what}: no product")
        if not r.get("sources"):
            raise ValueError(f"{what}: no source")
        out.append({"per": r["per"], "release": r["release"], "amount": amount, "unit": "mg",
                    "parts": r["parts"],
                    "products": [{"cis": p["cis"], "name": p["name"]} for p in products],
                    "sources": quote_sources(r["sources"], what)})
    order = list(PERS)
    out.sort(key=lambda n: (order.index(n["per"]), n["release"], n["amount"], n["parts"]))
    return {"dose_units": out} if out else {}


def node_key(node: dict) -> str:
    """The node's identity within a drug, e.g. ``capsule:xr:37.5mg``,
    ``tablet:ir:25mg/2`` (a scored tablet splitting in two)."""
    key = f"{node['per']}:{node['release']}:{fmt_number(node['amount'])}{node['unit']}"
    return key + (f"/{node['parts']}" if node["parts"] > 1 else "")


def claim_en(node: dict, drug_name: str) -> str:
    """The node read as one English sentence (claim walk), e.g. "Drug cyamemazine is sold
    in France as a tablet of 25 mg (immediate release), scored to split into 2 equal
    doses."."""
    rel = formulations.RELEASES[node["release"]]["en"].lower()
    split = (f", scored to split into {node['parts']} equal doses" if node["parts"] > 1 else "")
    return (f"Drug {drug_name} is sold in France as a {PERS[node['per']]['en']} of "
            f"{fmt_number(node['amount'])} {node['unit']} ({rel}){split}.")
