# money_impact.py
# Puts a VALUE on every finding, using the official CMS tables from load_cms_values.py:
#   - Inpatient (MS-DRG): does the code make the stay a higher-paying DRG (CC / MCC)?
#   - Risk adjustment (CMS-HCC V28): does the code add to the patient's risk score (RAF)?
# These are ESTIMATES for prioritising work, not a replacement for a certified DRG grouper.

import json

import pandas as pd

from app_data import APP_DATA

CODE_VALUES = pd.read_csv(APP_DATA / "code_values.csv", dtype={"code_dotted": str}, keep_default_na=False)
CODE_VALUES = CODE_VALUES.set_index("code_dotted")
DRG_WEIGHTS = pd.read_csv(APP_DATA / "drg_weights.csv", dtype={"drg": str})
RATES = json.loads((APP_DATA / "cms_rates.json").read_text())
BASE_RATE = RATES["base_rate"]                    # dollars per 1.0 of DRG weight (FY 2027 national)
HIERARCHIES = RATES["hcc_hierarchies"]            # e.g. HCC17 beats HCC18-HCC23 (only the worst cancer counts)

# Illustrative dollars per 1.0 of risk score per year. Every plan is different: set your own.
DOLLARS_PER_RAF = 12000

LEVEL_RANK = {"": 0, "CC": 1, "MCC": 2}


# --- 1. The value of one code ---------------------------------------------------
def code_value(code):
    """{'cc_level': 'MCC', 'hcc': 'HCC213', 'hcc_label': ..., 'hcc_weight': 0.37} (empty when none)."""
    if code not in CODE_VALUES.index:
        return {"cc_level": "", "hcc": "", "hcc_label": "", "hcc_weight": 0.0}
    row = CODE_VALUES.loc[code]
    return {"cc_level": row["cc_level"], "hcc": row["hcc"], "hcc_label": row["hcc_label"],
            "hcc_weight": float(row["hcc_weight"]) if row["hcc_weight"] != "" else 0.0}


def describe_value(code):
    """'MCC; HCC213 Cardio-Respiratory Failure and Shock (RAF +0.37)' - a one-line summary."""
    v = code_value(code)
    parts = [v["cc_level"] or "non-CC"]
    parts.append(f"{v['hcc']} {v['hcc_label']} (RAF +{v['hcc_weight']:g})" if v["hcc"] else "no HCC")
    return "; ".join(parts)


# --- 2. Inpatient: MS-DRG ---------------------------------------------------------
# The principal diagnosis decides the DRG family. This small table covers common medical admissions.
PRINCIPAL_FAMILIES = [
    (("A40", "A41"), "SEPTICEMIA OR SEVERE SEPSIS WITHOUT MV >96 HOURS"),
    (("J12", "J13", "J14", "J16", "J18"), "SIMPLE PNEUMONIA AND PLEURISY"),
    (("J15", "J69"), "RESPIRATORY INFECTIONS AND INFLAMMATIONS"),
    (("J44",), "CHRONIC OBSTRUCTIVE PULMONARY DISEASE"),
    (("I50", "I11.0", "I13.0", "I13.2"), "HEART FAILURE AND SHOCK"),
    (("N17",), "RENAL FAILURE"),
    (("N39.0", "N10", "N30"), "KIDNEY AND URINARY TRACT INFECTIONS"),
    (("L03",), "CELLULITIS"),
    (("E10", "E11", "E13"), "DIABETES"),
    (("I47", "I48", "I49"), "CARDIAC ARRHYTHMIA AND CONDUCTION DISORDERS"),
    (("I21",), "ACUTE MYOCARDIAL INFARCTION, DISCHARGED ALIVE"),
    (("E86", "E87"), "MISCELLANEOUS DISORDERS OF NUTRITION, METABOLISM, FLUIDS AND ELECTROLYTES"),
]


def drg_family_for(principal):
    for prefixes, family in PRINCIPAL_FAMILIES:
        if principal.startswith(prefixes):
            return family
    return None


def severity(secondary_codes):
    """The highest level among the secondary diagnoses: 'MCC', 'CC' or ''."""
    return max((code_value(c)["cc_level"] for c in secondary_codes), key=LEVEL_RANK.get, default="")


def drg_for(principal, secondary_codes):
    """The MS-DRG row (drg, title, weight) for this principal diagnosis and these secondary codes."""
    family = drg_family_for(principal)
    if family is None:
        return None
    rows = DRG_WEIGHTS[DRG_WEIGHTS["family"] == family].set_index("level")
    level = severity(c for c in secondary_codes if c != principal)
    # Some families have only 2 levels ("with MCC" / "without MCC"): a CC then pays like no CC
    for wanted in {"MCC": ["MCC", "CC", "NONE"], "CC": ["CC", "NONE"], "": ["NONE"]}[level]:
        if wanted in rows.index:
            return rows.loc[wanted].to_dict()
    return None


# --- 3. Risk adjustment: CMS-HCC V28 ---------------------------------------------
def raf(codes):
    """Disease part of the V28 risk score: each HCC counts once, and a more severe HCC in the
    same hierarchy removes the milder ones (e.g. HCC326 CKD stage 5 removes HCC327 stage 4)."""
    hccs = {code_value(c)["hcc"]: code_value(c)["hcc_weight"] for c in codes if code_value(c)["hcc"]}
    removed = {lower for hcc in hccs for lower in HIERARCHIES.get(hcc, [])}
    return round(sum(w for hcc, w in hccs.items() if hcc not in removed), 3)


# --- 4. Before vs after -----------------------------------------------------------
def claim_impact(principal, secondary_codes, added=(), removed=()):
    """How the claim's value changes when codes are ADDED (missed diagnoses, queries answered)
    or REMOVED (a payer denies a diagnosis in clinical validation)."""
    before = [c for c in secondary_codes if c != principal]
    after = [c for c in before if c not in removed] + [c for c in added if c not in before]

    # If the PRINCIPAL diagnosis is denied (e.g. sepsis fails clinical validation), the payer
    # re-sequences the claim: the next diagnosis becomes the principal (sepsis DRG 872 -> UTI DRG 690)
    principal_after = principal
    if principal in removed:
        principal_after, after = (after[0], after[1:]) if after else (None, [])

    drg_before = drg_for(principal, before)
    drg_after = drg_for(principal_after, after) if principal_after else None
    drg_dollars = 0.0
    if drg_before and drg_after:
        drg_dollars = round((drg_after["weight"] - drg_before["weight"]) * BASE_RATE, 2)

    raf_before = raf([principal] + before)
    raf_after = raf(([principal_after] if principal_after else []) + after)
    return {"drg_before": drg_before, "drg_after": drg_after, "drg_dollars": drg_dollars,
            "raf_before": raf_before, "raf_after": raf_after,
            "raf_change": round(raf_after - raf_before, 3),
            "hcc_dollars_per_year": round((raf_after - raf_before) * DOLLARS_PER_RAF, 2)}


def show_drg(drg):
    return f"DRG {drg['drg']} {drg['title']} (weight {drg['weight']})" if drg else "no DRG estimate"


if __name__ == "__main__":
    print("VALUE OF SINGLE CODES (official CMS FY 2027 / V28 data):")
    for code in ["J96.21", "J96.90", "J18.9", "E11.65", "E11.9", "E43", "E46", "N17.0", "N17.9", "I50.23", "I50.9"]:
        print(f"  {code:7} {describe_value(code)}")

    principal, secondary = "J18.9", ["J44.9", "E11.9", "I10"]
    print(f"\nCLAIM: principal {principal} (pneumonia), secondary {secondary}")
    print(f"  now: {show_drg(drg_for(principal, secondary))} = ${drg_for(principal, secondary)['weight'] * BASE_RATE:,.0f}")

    for title, added, removed in [
        ("Day 2 found the missed J96.21 (acute on chronic respiratory failure with hypoxia)", ["J96.21"], []),
        ("Day 3 upgraded E11.9 -> E11.65 (hyperglycemia)", ["E11.65"], ["E11.9"]),
        ("Day 3 query answered: chronic systolic heart failure I50.22", ["I50.22"], []),
    ]:
        i = claim_impact(principal, secondary, added, removed)
        print(f"\n  {title}")
        print(f"     DRG: {show_drg(i['drg_before'])}")
        print(f"       -> {show_drg(i['drg_after'])}   = ${i['drg_dollars']:+,.0f} per stay")
        print(f"     RAF: {i['raf_before']} -> {i['raf_after']} ({i['raf_change']:+g})"
              f"   = ${i['hcc_dollars_per_year']:+,.0f} per year (at ${DOLLARS_PER_RAF:,} per 1.0)")

    i = claim_impact(principal, secondary + ["J96.21"], removed=["J96.21"])
    print("\n  Day 4 risk: if the payer DENIES J96.21 in clinical validation")
    print(f"     DRG {i['drg_before']['drg']} -> {i['drg_after']['drg']}   = ${i['drg_dollars']:+,.0f} at risk per stay")

    i = claim_impact("A41.9", ["N39.0", "I10"], removed=["A41.9"])
    print("\n  Day 9 risk: if the payer DENIES sepsis (the PRINCIPAL), the UTI becomes the principal")
    print(f"     DRG {i['drg_before']['drg']} {i['drg_before']['title']}")
    print(f"       -> {i['drg_after']['drg']} {i['drg_after']['title']}   = ${i['drg_dollars']:+,.0f} at risk per stay")