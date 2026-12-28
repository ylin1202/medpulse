import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from agent import metric_aliases
from agent.metric_aliases import SYNONYMS_PATH, UNSUPPORTED_PATH, canonical_metric, is_unsupported_lab

with open(SYNONYMS_PATH, encoding="utf-8") as f:
    SYNONYMS = json.load(f)
with open(UNSUPPORTED_PATH, encoding="utf-8") as f:
    UNSUPPORTED = [name for lab, aliases in json.load(f).items() for name in [lab, *aliases]]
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


@pytest.mark.parametrize("alias,metric", PAIRS)
def test_supported_names_are_never_unsupported(alias, metric):
    assert not is_unsupported_lab(alias) and not is_unsupported_lab(metric)


def test_every_unsupported_name_is_recognized_in_any_case():
    for name in UNSUPPORTED:
        for variant in (name, name.lower(), name.upper(), f"  {name} "):
            assert is_unsupported_lab(variant), variant
            assert canonical_metric(variant) == variant


@pytest.mark.parametrize("name", [
    "HbA1c", "a1c", "Hemoglobin A1c", "HAPTOGLOBIN", "CK", "creatine  kinase", "Uric Acid", "Urine Sodium",
    "Ionized Calcium",
])
def test_common_unsupported_labs(name):
    assert is_unsupported_lab(name)


@pytest.mark.parametrize("name", [
    "sodium level", "red cells", "calcium", "mean cell haemoglobin", "Hemoglobin A1c and Glucose", "CK 480",
    "Myoglobin", "",
])
def test_only_whole_names_are_unsupported(name):
    assert not is_unsupported_lab(name)


def test_a_name_in_both_lists_is_rejected(tmp_path, monkeypatch):
    path = tmp_path / "labs.json"
    path.write_text('{"Some Lab": ["wbc"]}')
    monkeypatch.setattr(metric_aliases, "UNSUPPORTED_PATH", str(path))
    with pytest.raises(ValueError, match="wbc"):
        metric_aliases._build_unsupported_names()
