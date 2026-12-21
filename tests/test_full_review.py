# Tests for src/full_review.py: one ranked list of findings with money, for a note + a claim.
# The notes have no extra detail, so the rules decide and the model is not needed.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from coding_edits import CODES
from full_review import full_review as run_full_review
from money_impact import BASE_RATE, drg_for


def full_review(note, claim):
    """The full review with the official code table (no model: these notes need no model)."""
    return run_full_review(note, claim, codes=CODES)


WEAK_NOTE = """ASSESSMENT AND PLAN:
1. Pneumonia - ceftriaxone.
2. Acute respiratory failure - nasal cannula 2 L. SpO2 95%.
3. Metabolic encephalopathy.
"""

SEPTIC_NOTE = """VITALS: T 38.9, HR 112, RR 28, BP 86/48.
LABS: WBC 17.2, lactate 3.6.
ASSESSMENT AND PLAN:
1. Pneumonia - ceftriaxone.
"""


def of_type(review, kind):
    return [f for f in review["findings"] if f["type"] == kind]


def test_findings_are_ranked_by_money():
    dollars = [abs(f["drg_dollars"]) for f in full_review(SEPTIC_NOTE, ["J18.9"])["findings"]]
    assert dollars == sorted(dollars, reverse=True)


def test_unsupported_diagnoses_become_denial_risks():
    review = full_review(WEAK_NOTE, ["J18.9", "J96.01", "G93.41"])
    risky = {f["code"] for f in of_type(review, "Denial risk")}
    assert {"J96.01", "G93.41"} <= risky


def test_two_mccs_at_risk_are_not_simply_added():
    # Losing ONE of two MCCs costs nothing (the other MCC keeps the DRG) ...
    review = full_review(WEAK_NOTE, ["J18.9", "J96.01", "G93.41"])
    assert all(f["drg_dollars"] == 0 for f in of_type(review, "Denial risk"))
    # ... but losing BOTH drops the DRG from 193 to 195
    expected = round((drg_for("J18.9", ["J96.01"])["weight"] - drg_for("J18.9", [])["weight"]) * BASE_RATE, 2)
    assert review["summary"]["dollars_at_risk"] == expected


def test_queries_are_marked_as_potential_money():
    review = full_review(SEPTIC_NOTE, ["J18.9"])
    queries = [f for f in review["findings"] if f["type"].startswith("Query")]
    assert queries and all(f["potential"] for f in queries)
    assert not any(f["potential"] for f in review["findings"] if not f["type"].startswith("Query"))


def test_sepsis_query_is_valued_as_a_new_principal_diagnosis():
    sepsis = [f for f in full_review(SEPTIC_NOTE, ["J18.9"])["findings"] if f["title"] == "Sepsis"][0]
    expected = round((drg_for("A41.9", ["J18.9"])["weight"] - drg_for("J18.9", [])["weight"]) * BASE_RATE, 2)
    assert sepsis["drg_dollars"] == expected > 0


def test_coding_edits_keep_their_carc():
    edits = of_type(full_review("ASSESSMENT: Pneumonia.", ["Z68.41", "J18.9"]), "Coding edit")
    assert any(f["carc"] == "16" and f["title"] == "Not allowed as principal" for f in edits)


def test_summary_counts():
    summary = full_review(SEPTIC_NOTE, ["J18.9"])["summary"]
    assert summary["findings"] >= summary["queries"] >= 1
    assert summary["drg_now"]["drg"] == "195"