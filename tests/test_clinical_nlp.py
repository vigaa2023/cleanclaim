# Tests for src/clinical_nlp.py: does CleanClaim read each sentence the way a coder would?

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from clinical_nlp import documented_diagnoses, find_mentions


def status_of(note, condition):
    """The status of the first mention of a condition in the note."""
    for m in find_mentions(note):
        if m["condition"] == condition:
            return m["status"]
    return None


def test_plain_mention_is_present():
    assert status_of("Patient has pneumonia.", "Pneumonia") == "present"


def test_denies_and_lists_are_negated():
    note = "Denies fever, chills, nausea or vomiting."
    for condition in ["Fever", "Chills", "Nausea", "Vomiting"]:
        assert status_of(note, condition) == "negated"


def test_but_stops_the_negation():
    note = "No fever but has a productive cough."
    assert status_of(note, "Fever") == "negated"
    assert status_of(note, "Cough") == "present"


def test_ruled_out_after_the_condition():
    assert status_of("Pulmonary embolism was ruled out by CT.", "Pulmonary embolism") == "negated"


def test_cannot_rule_out_is_possible_not_negated():
    assert status_of("Cannot rule out sepsis.", "Sepsis") == "possible"


def test_possible_and_rule_out_are_possible():
    assert status_of("Possible sepsis.", "Sepsis") == "possible"
    assert status_of("Rule out myocardial infarction.", "Myocardial infarction") == "possible"


def test_history_of_and_status_post():
    assert status_of("History of stroke in 2019.", "Stroke") == "history"
    assert status_of("S/p NSTEMI last year.", "Myocardial infarction") == "history"


def test_family_history_section_and_family_words():
    note = "FAMILY HISTORY: Mother had breast cancer."
    assert status_of(note, "Cancer") == "family"
    assert status_of("Father with coronary artery disease.", "Coronary artery disease") == "family"


def test_family_word_far_away_is_not_family():
    note = "Lives with her daughter, has hypertension and is on lisinopril."
    assert status_of(note, "Hypertension") == "present"


def test_chronic_condition_in_past_medical_history_is_still_present():
    note = "PAST MEDICAL HISTORY: Hypertension, prior stroke."
    assert status_of(note, "Hypertension") == "present"
    assert status_of(note, "Stroke") == "history"


def test_longest_phrase_wins():
    note = "ASSESSMENT: Septic shock. Acute on chronic hypoxic respiratory failure."
    names = {m["condition"] for m in find_mentions(note)}
    assert "Septic shock" in names and "Sepsis" not in names
    assert "Acute respiratory failure" in names


def test_wrapped_line_stays_one_sentence():
    note = "HPI: 70-year-old with COPD who\npresents with worsening dyspnea."
    sentences = {m["sentence"] for m in find_mentions(note)}
    assert len(sentences) == 1


def test_documented_diagnoses_skips_symptoms_and_negated():
    note = """HPI: Cough and fever. Denies chest pain. No evidence of heart failure.
ASSESSMENT: 1. Pneumonia. 2. Possible sepsis."""
    names = [row["condition"] for row in documented_diagnoses(note)]
    assert names == ["Pneumonia", "Sepsis"]


def test_risks_and_instructions_are_hypothetical():
    assert status_of("He is at high risk of DVT.", "Deep vein thrombosis") == "hypothetical"
    assert status_of("Return if chest pain or fever.", "Chest pain") == "hypothetical"


def test_closest_trigger_wins():
    note = "Troponin rise without prior cardiac history, possibly due to sepsis."
    assert status_of(note, "Sepsis") == "possible"


def test_long_review_of_systems_list_stays_negated():
    note = "Denies headache, dizziness, palpitations, swelling in her legs, weight loss, fever or chills."
    assert status_of(note, "Fever") == "negated"
    assert status_of(note, "Chills") == "negated"


def test_father_died_of_cancer_is_family():
    assert status_of("Father died at age 62 of colon cancer.", "Cancer") == "family"


def test_no_history_of_is_negated():
    assert status_of("No history of DVT.", "Deep vein thrombosis") == "negated"
    assert status_of("There is no history of heart attack or stroke.", "Stroke") == "negated"


def test_duration_history_is_present():
    assert status_of("A 2-month-old with 1-week history of congestion and fever.", "Fever") == "present"


def test_history_of_chronic_condition_is_still_present():
    assert status_of("History of coronary artery disease.", "Coronary artery disease") == "present"
    assert status_of("History of pneumonia last year.", "Pneumonia") == "history"


def test_pulmonary_hypertension_is_not_hypertension():
    names = {m["condition"] for m in find_mentions("Moderate pulmonary hypertension.")}
    assert names == {"Pulmonary hypertension"}
