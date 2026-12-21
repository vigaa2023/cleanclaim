# Tests for src/clinical_validation.py: do the numbers in the note support the diagnoses?

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from clinical_validation import extract_flags, extract_values, find_indicator_queries, validate_note


def status_of(note, diagnosis):
    return {r["diagnosis"]: r["status"] for r in validate_note(note)}.get(diagnosis)


def queried(note):
    return {q["condition"] for q in find_indicator_queries(note)}


# --- Step 1: reading the numbers -------------------------------------------

def test_reads_vitals_and_labs():
    values = extract_values("T 101.8 F, HR 118, RR 30, BP 82/44, lactate was 4.2, platelets 88,000")
    assert values["temp"] == [38.8]                 # Fahrenheit -> Celsius
    assert values["map"] == [57]                    # calculated from 82/44
    assert values["lactate"] == [4.2]
    assert values["platelets"] == [88.0]


def test_baseline_creatinine_is_kept_apart():
    values = extract_values("creatinine 2.4 (baseline creatinine 1.1)")
    assert values["creatinine"] == [2.4] and values["baseline_creatinine"] == [1.1]


def test_impossible_values_are_ignored():
    values = extract_values("Fracture at T4. Pulses 2+ bilaterally.")
    assert "temp" not in values and "heart_rate" not in values


def test_negated_findings_do_not_count():
    assert extract_flags("Patient denies weight loss. No confusion.") == {}
    assert "altered_mental_status" in extract_flags("Patient is confused.")


# --- Step 2: checking the criteria -----------------------------------------

def test_sepsis_with_organ_dysfunction_is_supported():
    note = "ASSESSMENT: Sepsis due to pneumonia. T 38.9, HR 112, lactate 3.4, BP 84/46."
    assert status_of(note, "Sepsis") == "supported"


def test_sepsis_with_only_sirs_is_weak():
    note = "ASSESSMENT: Sepsis - IV antibiotics. T 38.4, HR 104, WBC 13.1."
    assert status_of(note, "Sepsis") == "weak"


def test_respiratory_failure_with_normal_oxygen_is_a_denial_risk():
    note = "ASSESSMENT: Acute respiratory failure - nasal cannula 2 L. SpO2 95%."
    assert status_of(note, "Acute respiratory failure") == "denial risk"


def test_aki_needs_a_baseline():
    assert status_of("ASSESSMENT: Acute kidney injury. Creatinine 1.4.", "Acute kidney injury") == "weak"
    note = "ASSESSMENT: Acute kidney injury. Creatinine 2.4, baseline creatinine 1.1."
    assert status_of(note, "Acute kidney injury") == "supported"


def test_albumin_alone_does_not_support_malnutrition():
    assert status_of("ASSESSMENT: Severe malnutrition. Albumin 2.8.", "Malnutrition") == "denial risk"


# --- Step 3: numbers without a diagnosis -----------------------------------

def test_abnormal_labs_without_diagnosis_become_queries():
    note = "LABS: sodium 126, K 2.9, platelets 72.\nASSESSMENT: Type 2 diabetes."
    assert queried(note) == {"Hyponatremia", "Hypokalemia", "Thrombocytopenia"}


def test_no_query_when_the_diagnosis_is_documented():
    assert queried("LABS: sodium 126.\nASSESSMENT: Hyponatremia - fluid restriction.") == set()


def test_sepsis_query_needs_a_documented_infection():
    vitals = "VITALS: T 38.9, HR 112, BP 84/46. LABS: lactate 3.4.\n"
    assert "Sepsis" in queried(vitals + "ASSESSMENT: Pneumonia - ceftriaxone.")
    assert "Sepsis" not in queried(vitals + "ASSESSMENT: Hip fracture.")


def test_every_indicator_query_is_non_leading():
    for q in find_indicator_queries("LABS: sodium 126, K 2.9.\nASSESSMENT: Type 2 diabetes."):
        assert {"Other (please specify)", "Unable to determine", "Not clinically significant"} <= set(q["options"])