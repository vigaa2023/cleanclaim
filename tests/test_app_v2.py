# Tests for day 9: the demo cases, the worklist, the re-sequenced denial, and the app itself.
# The model is replaced by a fake one, so these run in seconds without downloading anything.
from pathlib import Path

import pandas as pd
import pytest

import missed_codes
import support_checker
from app_data import APP_DATA
from coding_edits import CODES, TITLES
from demo_cases import DEMO_CASES
from full_review import full_review
from money_impact import claim_impact, drg_for

APP_FILE = Path(__file__).resolve().parent.parent / "demo" / "cleanclaim_v2.py"


@pytest.fixture
def fake_model(monkeypatch):
    """A fake model that is never sure, so CleanClaim falls back to the unspecified code."""
    monkeypatch.setattr(missed_codes, "batch_probabilities", lambda item, descriptions, t, m: [0.02] * len(descriptions))
    monkeypatch.setattr(support_checker, "load_support_model", lambda *args: (None, None))


def review(name):
    case = DEMO_CASES[name]
    return full_review(case["note"], case["claim"], case["age"], case["sex"], CODES, None, None)


def test_denied_principal_is_resequenced():
    # Sepsis denied -> the UTI becomes the principal diagnosis: DRG 872 (sepsis) -> 690 (UTI)
    impact = claim_impact("A41.9", ["N39.0", "I10"], removed=["A41.9"])
    assert impact["drg_after"]["drg"] == drg_for("N39.0", ["I10"])["drg"]
    assert impact["drg_dollars"] < 0


def test_demo_claims_use_valid_codes():
    for case in DEMO_CASES.values():
        assert all(code in TITLES for code in case["claim"])


def test_demo_cases_show_three_different_problems(fake_model):
    names = list(DEMO_CASES)
    assert any(f["type"] == "Missed diagnosis" and f["drg_dollars"] > 0 for f in review(names[0])["findings"])
    sepsis = review(names[1])
    assert any(f["type"] == "Denial risk" for f in sepsis["findings"])
    assert sepsis["summary"]["dollars_at_risk"] > 0
    assert any(f["title"] == "Sequencing" for f in review(names[2])["findings"])


def test_worklist_has_numbers_but_no_note_text():
    worklist = pd.read_csv(APP_DATA / "worklist.csv", keep_default_na=False)
    assert len(worklist) == 300
    assert not {"note", "transcription", "evidence", "sentence"} & set(worklist.columns)
    assert list(worklist["priority_dollars"]) == sorted(worklist["priority_dollars"], reverse=True)


def test_app_runs_and_reviews_the_first_example(fake_model):
    testing = pytest.importorskip("streamlit.testing.v1")
    app = testing.AppTest.from_file(str(APP_FILE), default_timeout=60).run()
    assert not app.exception
    app.button[0].click().run()                   # "Review claim"
    assert not app.exception
    assert app.metric[0].label == "To gain: coding fixes"


def test_codes_and_plan_written_in_the_note_are_not_clinical_detail():
    assert missed_codes.condition_snippet(
        "Hyperlipidemia", "Hyperlipidemia (E78.5)     Plan: continue atorvastatin.") == "Hyperlipidemia"
    assert "B12" in missed_codes.condition_snippet("Anemia", "Vitamin B12 deficiency anemia - start injections")


def test_the_same_fix_is_reported_once(monkeypatch):
    # The model is sure about E11.65: it is both a "missed hyperglycemia" and an "E11.9 -> E11.65" upgrade
    monkeypatch.setattr(missed_codes, "batch_probabilities", lambda item, descriptions, t, m:
                        [0.9 if d == "Type 2 diabetes mellitus with hyperglycemia" else 0.02 for d in descriptions])
    note = "ASSESSMENT AND PLAN:\n1. Type 2 diabetes mellitus with hyperglycemia (E11.9)\n   Plan: start basal insulin.\n"
    findings = full_review(note, ["E11.9"], 71, "F", CODES, None, None)["findings"]
    assert sum("E11.65" in (f["code"] + f["title"]) for f in findings) == 1