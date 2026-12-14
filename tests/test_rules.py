# test_rules.py
# Automated tests for CleanClaim's rule checks.
# Run them all with:  python -m pytest

import pytest

from check_claim import check_claim
from load_icd10 import load_icd10_codes
from load_tabular import load_excludes1
from queries import find_leading_phrases
from rules import check_excludes1, check_patient_fit, check_specificity


@pytest.fixture(scope="module")
def rules():
    """Load the Excludes1 rules once and share them with every test."""
    return load_excludes1()


@pytest.fixture(scope="module")
def codes():
    """Load the ICD-10-CM codes once and share them with every test."""
    return load_icd10_codes()


# --- Excludes1 ---

def test_excludes1_catches_cholecystitis_with_gallstones(rules):
    problems = check_excludes1(["K81.0", "K80.00"], rules)
    assert len(problems) > 0


def test_excludes1_allows_valid_claim(rules):
    assert check_excludes1(["E78.5", "I10"], rules) == []


# --- Patient fit ---

def test_newborn_code_for_adult_is_warning():
    problems = check_patient_fit(["P74.1"], age=82, sex="M")
    assert problems[0]["level"] == "WARNING"


def test_pregnancy_code_for_man_is_error():
    problems = check_patient_fit(["O80"], age=30, sex="M")
    assert problems[0]["level"] == "ERROR"


def test_valid_patient_has_no_problems():
    assert check_patient_fit(["N30.00"], age=45, sex="F") == []


# --- Specificity ---

def test_specific_plus_unspecified_is_error(codes):
    problems = check_specificity(["J02.0", "J02.9"], codes)
    assert problems[0]["level"] == "ERROR"


def test_unspecified_code_lists_more_specific_options(codes):
    problems = check_specificity(["E78.5"], codes)
    assert "E78.2" in problems[0]["options"]


# --- Queries ---

def test_leading_query_is_detected():
    assert "reimbursement" in find_leading_phrases("This improves reimbursement.")


# --- Whole claim ---

def test_check_claim_finds_all_issue_types(rules, codes):
    issues = check_claim(["K81.0", "K80.00", "E78.5", "P74.1"], 82, "M", rules, codes)
    levels = {issue["level"] for issue in issues}
    assert levels == {"ERROR", "WARNING", "INFO"}