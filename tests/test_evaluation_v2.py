# Tests for day 8: the test-claim builder and the evaluation (no model and no MTSamples needed).
import random

from coding_edits import CODES, TITLES
from evaluate_v2 import matching_finding, mentions_code
from full_review import full_review
from make_test_claims import apply_combinations, plant_error, plant_invalid, plant_missed

NOTE = """ASSESSMENT AND PLAN:
1. Hypertension.
2. Hyperlipidemia.
3. GERD.
"""
CORRECT = ["I10", "E78.5", "K21.9"]


def review(claim, age=60, sex="M"):
    return full_review(NOTE, claim, age, sex, CODES)["findings"]


def test_hypertension_and_ckd_use_combination_code():
    assert apply_combinations(["I10", "N18.9"]) == ["I12.9", "N18.9"]
    assert apply_combinations(["I10", "I50.9", "N18.9"]) == ["I13.0", "I50.9", "N18.9"]
    assert apply_combinations(["I10", "I50.9"]) == ["I11.0", "I50.9"]


def test_diabetes_combination_codes():
    assert apply_combinations(["E11.9", "R73.9"]) == ["E11.65"]
    assert apply_combinations(["E11.9", "N18.9", "R73.9"]) == ["E11.22", "N18.9", "E11.65"]


def test_planted_missed_diagnosis_is_never_the_principal():
    claim, removed = plant_missed(CORRECT, random.Random(1))
    assert removed != "I10" and removed not in claim and claim[0] == "I10"


def test_planted_invalid_code_is_a_header():
    claim, header = plant_invalid(CORRECT, random.Random(1))
    assert len(header) == 3 and header not in TITLES and header in claim


def test_correct_claim_has_no_false_alarm():
    findings = review(CORRECT)
    assert not [f for f in findings if f["type"] == "Missed diagnosis"]
    assert not [f for f in findings if f["type"] == "Coding edit" and f["severity"] == "HIGH"]


def test_every_planted_error_is_caught():
    for error_type in ["Missed diagnosis", "Invalid code", "Not allowed as principal", "Excludes1", "Sex mismatch"]:
        claim, error_code = plant_error(error_type, CORRECT, random.Random(3), "M")
        row = {"error_type": error_type, "error_code": error_code}
        assert matching_finding(row, review(claim)) is not None, error_type


def test_code_is_matched_as_a_whole_code():
    assert mentions_code("Cannot be coded with E66.2: obesity", "E66.2")
    assert not mentions_code("Cannot be coded with E66.21", "E66.2")