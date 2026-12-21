# Tests for src/missed_codes.py: does CleanClaim find what is missing from the claim?
# These tests use the rules only, so they do not need to download the model.

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from missed_codes import (condition_snippet, find_missed_diagnoses, has_extra_detail,
                          is_on_claim, suggest_code_for)

NOTE = """HPI: 78-year-old man with COPD and type 2 diabetes. Denies chest pain. No history of DVT.
PAST MEDICAL HISTORY: Hypertension, hyperlipidemia, prior stroke in 2019.
ASSESSMENT AND PLAN:
1. Pneumonia, right lower lobe - start ceftriaxone.
2. Possible sepsis.
3. No evidence of heart failure.
"""

# A tiny code table, so the tests do not need app_data
CODES = pd.DataFrame({
    "code_dotted": ["J18.9", "A41.9", "E78.5", "I10"],
    "description": ["Pneumonia, unspecified organism", "Sepsis, unspecified organism",
                    "Hyperlipidemia, unspecified", "Essential (primary) hypertension"],
})


def missed_names(claim, inpatient=True):
    return {m["condition"] for m in find_missed_diagnoses(NOTE, claim, inpatient)}


def test_code_prefix_covers_condition():
    assert is_on_claim("Pneumonia", ["J18.9"])
    assert is_on_claim("Type 2 diabetes", ["E11.65"])
    assert not is_on_claim("Hyperglycemia", ["E11.9"])     # E11.9 = WITHOUT complications


def test_finds_missed_diagnoses():
    assert missed_names(["J44.9", "E11.9", "I10"]) == {"Pneumonia", "Sepsis", "Hyperlipidemia"}


def test_complete_claim_has_nothing_missed():
    assert missed_names(["J44.9", "E11.9", "I10", "J18.9", "A41.9", "E78.5"]) == set()


def test_negated_and_past_conditions_are_never_missed():
    names = missed_names([])
    assert not names & {"Chest pain", "Deep vein thrombosis", "Heart failure", "Stroke"}


def test_possible_diagnosis_only_counts_for_inpatient():
    assert "Sepsis" in missed_names(["J44.9", "E11.9", "I10"], inpatient=True)
    assert "Sepsis" not in missed_names(["J44.9", "E11.9", "I10"], inpatient=False)


def test_snippet_is_only_the_condition_part():
    evidence = "Hypertension, hyperlipidemia, prior stroke in 2019."
    assert condition_snippet("Hyperlipidemia", evidence) == "hyperlipidemia"


def test_extra_detail():
    assert not has_extra_detail("Sepsis", "Possible sepsis")
    assert has_extra_detail("Acute respiratory failure", "Acute on chronic hypoxic respiratory failure")


def test_no_detail_gives_the_unspecified_code():
    # The rule decides before the model is needed, so tokenizer and model can be None
    suggestion = suggest_code_for("Pneumonia", "Pneumonia, right lower lobe - start ceftriaxone.",
                                  CODES, None, None)
    assert suggestion["code"] == "J18.9"
    assert suggestion["source"].startswith("rule")