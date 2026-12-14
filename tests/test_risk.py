# test_risk.py
# Automated tests for the Phase 4 risk score.

import pandas as pd
import pytest

from load_icd10 import load_icd10_codes
from load_tabular import load_excludes1
from make_claims_table import hcpcs_kind, make_claims_table
from risk_score import base_level, load_risk_model, risk_score


# ---------- Small functions (no data files needed) ----------

def test_hcpcs_kind():
    assert hcpcs_kind(None) == "none"
    assert hcpcs_kind("99213") == "CPT"
    assert hcpcs_kind("J1234") == "J"


def test_base_level_thresholds():
    assert base_level(0.10) == "LOW"
    assert base_level(0.15) == "MEDIUM"
    assert base_level(0.29) == "MEDIUM"
    assert base_level(0.30) == "HIGH"


def test_claims_table_labels():
    """A Disagree line makes the claim an error; an Overturned line does not."""
    lines = pd.DataFrame({
        "claim_id":      ["A", "A", "B"],
        "part":          ["1. Part B"] * 3,
        "drg":           [None] * 3,
        "hcpcs":         ["99213", "J1234", "99213"],
        "provider_type": ["Cardiology"] * 3,
        "bill_type":     [None] * 3,
        "decision":      ["Agree", "Disagree", "Agree"],
        "error":         ["-", "Incorrect Coding", "Overturned"],
    })
    claims = make_claims_table(lines).set_index("claim_id")

    assert claims.loc["A", "has_error"]
    assert claims.loc["A", "main_error"] == "Incorrect Coding"
    assert claims.loc["A", "n_lines"] == 2
    assert not claims.loc["B", "has_error"]
    assert claims.loc["B", "main_error"] == "none"


# ---------- risk_score (uses the saved model and the ICD-10-CM files) ----------

@pytest.fixture(scope="module")
def setup():
    model, background = load_risk_model()
    return {"rules": load_excludes1(), "codes": load_icd10_codes(),
            "model": model, "background": background}


def score(setup, provider_type, claim_codes, unsupported=()):
    claim_info = {"part": "1. Part B", "provider_type": provider_type, "bill_type": "none",
                  "hcpcs_kind": "CPT", "n_lines": 2, "n_codes": 2, "has_drg": False}
    return risk_score(claim_info, claim_codes, 70, "F", setup["rules"], setup["codes"],
                      setup["model"], setup["background"], unsupported)


def test_clean_low_risk_claim_is_low(setup):
    assert score(setup, "Ophthalmology", ["H25.11"])["level"] == "LOW"


def test_info_issue_raises_low_to_medium(setup):
    assert score(setup, "Ophthalmology", ["E78.5"])["level"] == "MEDIUM"


def test_unsupported_code_makes_high(setup):
    result = score(setup, "Ophthalmology", ["H25.11"], unsupported=["H25.11"])
    assert result["level"] == "HIGH"
    assert any("not supported" in reason for reason in result["reasons"])


def test_risk_is_a_probability(setup):
    result = score(setup, "Emergency Medicine", ["H25.11"])
    assert 0 <= result["base_risk"] <= 1