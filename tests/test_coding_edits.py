# Tests for src/coding_edits.py: official ICD-10-CM coding rules, each with a CARC.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from coding_edits import matches, run_coding_edits


def edits(claim, age=None, sex=None):
    """{(edit name, code, CARC), ...} for a claim."""
    return {(p["edit"], p["code"], p["carc"]) for p in run_coding_edits(claim, age, sex)}


def names(claim, age=None, sex=None):
    return {p["edit"] for p in run_coding_edits(claim, age, sex)}


def test_matches_codes_and_ranges():
    assert matches("G30.9", "G30") and matches("E03.9", "E00:E03")
    assert not matches("E05.00", "E00:E03")


def test_invalid_code_is_carc_146():
    assert ("Invalid code", "E66", "146") in edits(["E66"])


def test_bmi_cannot_be_principal_but_can_be_secondary():
    assert "Not allowed as principal" in names(["Z68.41", "E66.01"])
    assert "Not allowed as principal" not in names(["E66.01", "Z68.41"])


def test_manifestation_cannot_be_principal():
    assert ("Manifestation as principal", "F02.80", "16") in edits(["F02.80", "G30.9"])


def test_code_first_sequencing():
    assert "Sequencing" in names(["F02.80", "G30.9"])            # wrong order
    assert "Sequencing" not in names(["G30.9", "F02.80"])        # right order


def test_manifestation_without_underlying_condition():
    assert "Underlying condition missing" in names(["I10", "F02.80"])


def test_hypertension_and_ckd_are_presumed_linked():
    messages = [p["message"] for p in run_coding_edits(["I10", "N18.4"]) if p["edit"] == "Presumed linkage"]
    assert any("I12.9" in m for m in messages)


def test_hypertension_heart_failure_and_ckd_suggest_i13():
    messages = [p["message"] for p in run_coding_edits(["I10", "I50.22", "N18.4"])]
    assert any("I13" in m for m in messages)


def test_diabetes_and_ckd_need_the_combination_code():
    assert "Presumed linkage" in names(["E11.9", "N18.4"])
    assert not any(p["code"].startswith("E11") and p["edit"] == "Presumed linkage"
                   for p in run_coding_edits(["E11.22", "N18.4"]))


def test_severe_sepsis_needs_the_infection_code():
    assert "Severe sepsis without sepsis" in names(["J18.9", "R65.20"])
    assert "Severe sepsis without sepsis" not in names(["A41.9", "R65.20", "J18.9"])


def test_sepsis_after_local_infection_is_flagged():
    assert "Sepsis sequencing" in names(["J18.9", "A41.9"])
    assert "Sepsis sequencing" not in names(["A41.9", "J18.9"])


def test_v1_rules_get_a_carc():
    assert ("Age / sex", "O24.410", "10") in edits(["E11.9", "O24.410"], age=45, sex="M")
    assert any(e[0] == "Excludes1" and e[2] == "16" for e in edits(["K81.0", "K80.00"], age=60, sex="F"))


def test_errors_come_first():
    levels = [p["level"] for p in run_coding_edits(["Z68.41", "E66", "I10", "N18.4"])]
    assert levels == sorted(levels, key=["ERROR", "WARNING", "INFO"].index)