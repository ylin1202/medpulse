import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from agent.metric_aliases import SYNONYMS_PATH, canonical_metric

with open(SYNONYMS_PATH, encoding="utf-8") as f:
    SYNONYMS = json.load(f)
PAIRS = [(alias, metric) for metric, aliases in SYNONYMS.items() for alias in aliases]


@pytest.mark.parametrize("alias,metric", PAIRS)
def test_every_alias_resolves_in_any_case(alias, metric):
    for variant in (alias, alias.lower(), alias.upper(), f"  {alias} "):
        assert canonical_metric(variant) == metric


@pytest.mark.parametrize("alias,metric", [
    ("WBC", "White Blood Cells"), ("wbc count", "White Blood Cells"), ("Platelets", "Platelet Count"),
    ("K+", "Potassium"), ("fasting glucose", "Glucose"), ("Blood sugar level", "Glucose"),
    ("K", "Potassium"), ("Cl", "Chloride"), ("CL", "Chloride"), ("Cr", "Creatinine"), ("Na", "Sodium"),
])
def test_common_aliases(alias, metric):
    assert canonical_metric(alias) == metric


@pytest.mark.parametrize("name", [
    "vitamin K", "K2", "CK", "CK-MB", "CRP", "Cr-51", "Clostridium", "C", "Naproxen", "HbA1c", "% Hemoglobin A1c",
    "HBsAg", "MCHC ratio", "25 mg", "Albumin", "Haptoglobin", "Free Calcium", "Troponin T", "tire pressure", "",
])
def test_other_names_are_left_unchanged(name):
    assert canonical_metric(name) == name
