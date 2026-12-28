import json
import os

# Single source of lab-metric synonyms, shared with scripts/generate_dataset.py
SYNONYMS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "metric_synonyms.json")


def _key(name: str) -> str:
    """Normalize case and whitespace for alias comparison."""
    return " ".join(name.lower().split())


def _build_alias_map() -> dict:
    with open(SYNONYMS_PATH, encoding="utf-8") as f:
        synonyms = json.load(f)
    alias_map = {}
    for canonical, aliases in synonyms.items():
        for alias in [canonical, *aliases]:
            if alias_map.setdefault(_key(alias), canonical) != canonical:
                raise ValueError(f"Alias {alias!r} maps to more than one metric")
    return alias_map


ALIAS_TO_METRIC = _build_alias_map()


def canonical_metric(name: str) -> str:
    """
    Return the canonical metric name for a known alias, or the input unchanged.

    Only whole names match, never substrings, so short symbols such as 'K' or 'Cr'
    cannot match inside other words.
    """
    return ALIAS_TO_METRIC.get(_key(name), name)
