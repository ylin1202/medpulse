import json
import os

# Single source of lab-metric synonyms, shared with scripts/generate_dataset.py
SYNONYMS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "metric_synonyms.json")
# Known tests and vital signs outside the 20 metrics, which hybrid search could match to a similar name
UNSUPPORTED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unsupported_labs.json")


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


def _build_unsupported_names() -> frozenset:
    with open(UNSUPPORTED_PATH, encoding="utf-8") as f:
        labs = json.load(f)
    names = frozenset(_key(name) for lab, aliases in labs.items() for name in [lab, *aliases])
    conflicts = names & ALIAS_TO_METRIC.keys()
    if conflicts:
        raise ValueError(f"Names listed as both supported and unsupported: {sorted(conflicts)}")
    return names


UNSUPPORTED_NAMES = _build_unsupported_names()


def canonical_metric(name: str) -> str:
    """
    Return the canonical metric name for a known alias, or the input unchanged.

    Only whole names match, never substrings, so short symbols such as 'K' or 'Cr'
    cannot match inside other words.
    """
    return ALIAS_TO_METRIC.get(_key(name), name)


def is_unsupported_lab(name: str) -> bool:
    """Return True if the whole name is a known test outside the 20 metrics, in any case."""
    return _key(name) in UNSUPPORTED_NAMES
