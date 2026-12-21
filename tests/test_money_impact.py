# Tests for src/money_impact.py: values from the official CMS FY 2027 MS-DRG and V28 HCC tables.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from money_impact import BASE_RATE, claim_impact, code_value, drg_for, raf


def test_code_values_come_from_cms_tables():
    assert code_value("J96.21")["cc_level"] == "MCC" and code_value("J96.21")["hcc"] == "HCC213"
    assert code_value("E46")["cc_level"] == "CC"
    assert code_value("E11.9")["cc_level"] == ""                 # not a CC


def test_unknown_code_has_no_value():
    assert code_value("Z00.00") == {"cc_level": "", "hcc": "", "hcc_label": "", "hcc_weight": 0.0}


def test_severity_moves_the_drg_within_the_family():
    assert drg_for("J18.9", [])["drg"] == "195"                   # without CC/MCC
    assert drg_for("J18.9", ["N17.9"])["drg"] == "194"            # with CC (AKI)
    assert drg_for("J18.9", ["N17.9", "J96.21"])["drg"] == "193"  # with MCC: the highest level wins


def test_two_level_family_ignores_a_cc():
    # Cellulitis has only "with MCC" (602) and "without MCC" (603): a CC pays like no CC
    assert drg_for("L03.90", ["N17.9"])["drg"] == "603"
    assert drg_for("L03.90", ["J96.21"])["drg"] == "602"


def test_missed_mcc_is_worth_the_weight_difference():
    impact = claim_impact("J18.9", ["J44.9", "E11.9", "I10"], added=["J96.21"])
    expected = round((drg_for("J18.9", ["J96.21"])["weight"] - drg_for("J18.9", [])["weight"]) * BASE_RATE, 2)
    assert impact["drg_dollars"] == expected > 0


def test_same_hcc_upgrade_is_worth_nothing():
    impact = claim_impact("J18.9", ["E11.9"], added=["E11.65"], removed=["E11.9"])
    assert impact["drg_dollars"] == 0 and impact["raf_change"] == 0


def test_denied_mcc_is_money_at_risk():
    impact = claim_impact("J18.9", ["J96.21"], removed=["J96.21"])
    assert impact["drg_dollars"] < 0


def test_hcc_hierarchy_counts_only_the_most_severe():
    # CKD stage 5 (HCC326) and stage 4 (HCC327): only stage 5 counts
    assert raf(["N18.5", "N18.4"]) == raf(["N18.5"])


def test_unknown_principal_gives_no_drg_estimate():
    assert drg_for("S72.001A", ["J96.21"]) is None