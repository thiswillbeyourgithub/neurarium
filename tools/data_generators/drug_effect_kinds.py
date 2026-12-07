"""The registry of drug-level effect kinds (``data_generators.drug_effects.DrugEffectKind``).

Order is the drug panel's section order. Every consumer loops over :data:`KINDS`, so a new
kind is its vocabulary module plus one line here.

Built with the help of Claude Code.
"""
from __future__ import annotations

from . import food_interactions, seizure_threshold, sleep

KINDS = (food_interactions.KIND, sleep.KIND, seizure_threshold.KIND)
BY_FIELD = {k.field: k for k in KINDS}
