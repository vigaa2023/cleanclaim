# Tests for src/specificity.py: vague documentation -> queries, vague claim codes -> upgrades.
# These tests use the rules only, so they do not need to download the model.

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from specificity import (check_claim_specificity, conditions_in_category, find_query_opportunities,
                         is_vague)

CODES = pd.DataFrame({
    "code_dotted": ["I50.9", "I50.23", "J96.90", "J96.01", "E11.9"],
    "description": ["Heart failure, unspecified", "Acute on chronic systolic (congestive) heart failure",
                    "Respiratory failure, unspecified, unspecified whether with hypoxia or hypercapnia",
                    "Acute respiratory failure with hypoxia", "Type 2 diabetes mellitus without complications"],
})


def queried(note):
    return {q["condition"]: q["missing"] for q in find_query_opportunities(note)}


def test_vague_heart_failure_gets_a_query():
    assert queried("ASSESSMENT: Heart failure - furosemide.") == {"Heart failure": ["type", "acuity"]}


def test_specific_heart_failure_needs_no_query():
    assert queried("ASSESSMENT: Acute on chronic systolic heart failure - furosemide.") == {}


def test_only_the_missing_detail_is_asked():
    assert queried("ASSESSMENT: Chronic heart failure.") == {"Heart failure": ["type"]}


def test_ckd_with_stage_needs_no_query():
    assert queried("ASSESSMENT: Chronic kidney disease stage 3b.") == {}
    assert queried("ASSESSMENT: Chronic kidney disease.") == {"Chronic kidney disease": ["stage"]}


def test_negated_condition_is_never_queried():
    assert queried("ASSESSMENT: No evidence of heart failure.") == {}


def test_every_query_is_non_leading():
    for q in find_query_opportunities("ASSESSMENT: Heart failure. Malnutrition. Anemia."):
        assert "Other (please specify)" in q["options"]
        assert "Unable to determine" in q["options"]


def test_vague_codes():
    assert is_vague("I50.9", CODES) and is_vague("E11.9", CODES)
    assert not is_vague("I50.23", CODES)


def test_conditions_in_category():
    assert "Acute respiratory failure" in conditions_in_category("J96")
    assert "Hyperglycemia" in conditions_in_category("E11")


def test_vague_note_means_no_upgrade():
    # "Heart failure" with no detail: I50.9 is CORRECT for what is written -> query, not upgrade
    assert check_claim_specificity("ASSESSMENT: Heart failure - furosemide.", ["I50.9"], CODES, None, None) == []