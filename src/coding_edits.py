# coding_edits.py
# Checks a claim against the official ICD-10-CM coding rules a coder knows by heart, and gives each
# problem the CARC (Claim Adjustment Reason Code) a payer would most likely send back if it denied.
# The claim's codes are IN ORDER: the first code is the principal diagnosis.

from textwrap import shorten

import pandas as pd

from app_data import APP_DATA
from money_impact import describe_value
from rules import check_excludes1, check_patient_fit

CODES = pd.read_csv(APP_DATA / "icd10_codes.csv", dtype=str, keep_default_na=False)
TITLES = dict(zip(CODES["code_dotted"], CODES["description"]))
NOTES = pd.read_csv(APP_DATA / "coding_notes.csv", dtype=str, keep_default_na=False)
EXCLUDES1 = pd.read_csv(APP_DATA / "excludes1.csv", dtype=str, keep_default_na=False)

# The denial reason a payer would most likely use (X12 CARC list)
CARC = {
    "9": "The diagnosis is inconsistent with the patient's age.",
    "10": "The diagnosis is inconsistent with the patient's gender.",
    "16": "Claim/service lacks information or has submission/billing error(s).",
    "146": "Diagnosis was invalid for the date(s) of service reported.",
}


def finding(edit, level, code, message, carc="", guideline=""):
    return {"edit": edit, "level": level, "code": code, "message": message,
            "carc": carc, "carc_meaning": CARC.get(carc, ""), "guideline": guideline}


def matches(code, item):
    """Does a claim code match a listed item? 'G30.1' matches 'G30'; 'E03.9' matches the range 'E00:E03'."""
    if ":" in item:
        start, end = item.split(":")
        return start <= code[:3] <= end
    return code.startswith(item)


def notes_for(code, note_type):
    """The instructions of this type written at the code or at any of its parent codes (N18 -> N18.4)."""
    return NOTES[(NOTES["type"] == note_type) & NOTES["code"].apply(lambda c: code.startswith(c))]


# --- 1. Invalid codes --------------------------------------------------------------
def check_valid(claim):
    return [finding("Invalid code", "ERROR", code,
                    f"{code} is not a valid, billable ICD-10-CM code (a category header or a typo?)",
                    "146", "Use the full code to the highest number of characters available (I.A.2)")
            for code in claim if code not in TITLES]


# --- 2. Codes that can never be the principal diagnosis -----------------------------
NEVER_PRINCIPAL = [
    (("Z68",), "Body mass index (BMI) codes are only reported as secondary codes"),
    (("Z79",), "Long-term drug therapy codes are only reported as secondary codes"),
    (("B95", "B96", "B97"), "Infectious agent codes only identify the cause of a condition coded elsewhere"),
    (tuple("VWXY"), "External cause codes are never the principal diagnosis (I.C.20)"),
]


def check_principal(claim):
    problems = []
    if not claim:
        return problems
    principal = claim[0]
    for prefixes, reason in NEVER_PRINCIPAL:
        if principal.startswith(prefixes):
            problems.append(finding("Not allowed as principal", "ERROR", principal, reason, "16",
                                    "ICD-10-CM Official Guidelines"))
    if "classified elsewhere" in TITLES.get(principal, "").lower():
        problems.append(finding("Manifestation as principal", "ERROR", principal,
                                "A manifestation code ('in diseases classified elsewhere') can never be the "
                                "principal diagnosis: the underlying condition must be sequenced first",
                                "16", "Etiology/manifestation convention (I.A.13)"))
    return problems


# --- 3. "Code first" and "Use additional code" (Tabular List instructions) ----------
def check_instructions(claim):
    problems = []
    for position, code in enumerate(claim):
        for _, note in notes_for(code, "code first").iterrows():
            listed = [item for item in note["listed_codes"].split("|") if item]
            before = [c for c in claim[:position] if any(matches(c, item) for item in listed)]
            after = [c for c in claim[position + 1:] if any(matches(c, item) for item in listed)]
            if after and not before:
                problems.append(finding("Sequencing", "ERROR", code,
                                        f"{after[0]} must be sequenced BEFORE {code} (Tabular {note['code']}: code first "
                                        f"{shorten(note['text'], 70, placeholder='...')})", "16", "Code first instruction (I.A.13)"))
            elif note["mandatory"] == "True" and not before:
                example = ", ".join(listed[:3])
                problems.append(finding("Underlying condition missing", "WARNING", code,
                                        f"{code} is a manifestation: code its underlying condition first "
                                        f"(e.g. {example})", "16", "Etiology/manifestation convention (I.A.13)"))
        for _, note in notes_for(code, "use additional code").iterrows():
            listed = [item for item in note["listed_codes"].split("|") if item]
            if listed and not any(matches(c, item) for c in claim for item in listed):
                problems.append(finding("Use additional code", "INFO", code,
                                        f"Tabular {note['code']}: use additional code, if documented - "
                                        f"{shorten(note['text'], 90, placeholder='...')}",
                                        "", "Use additional code instruction (I.A.12)"))
    return problems


# --- 4. "With": conditions ICD-10-CM presumes are linked ----------------------------
def has(claim, *prefixes):
    return [c for c in claim if c.startswith(prefixes)]


def check_linkage(claim):
    problems = []
    htn, ckd, hf = has(claim, "I10"), has(claim, "N18"), has(claim, "I50")
    diabetes = has(claim, "E08", "E09", "E10", "E11", "E13")

    if htn and ckd and hf:
        problems.append(finding("Presumed linkage", "WARNING", "I10",
                                "Hypertension + heart failure + CKD are presumed linked: use I13.- "
                                f"instead of I10 [{describe_value('I13.0')} for I13.0]",
                                "", "Hypertensive heart and CKD (I.C.9.a.3)"))
    elif htn and ckd:
        problems.append(finding("Presumed linkage", "WARNING", "I10",
                                "Hypertension + CKD are presumed linked: use I12.9 (I12.0 for stage 5 / ESRD) "
                                f"instead of I10 [{describe_value('I12.9')} for I12.9]",
                                "", "Hypertensive CKD (I.C.9.a.2)"))
    elif htn and hf:
        problems.append(finding("Presumed linkage", "WARNING", "I10",
                                "Hypertension + heart failure are presumed linked: use I11.0 + the I50.- code "
                                f"instead of I10 [{describe_value('I11.0')} for I11.0]",
                                "", "Hypertension with heart disease (I.C.9.a.1)"))

    if diabetes and ckd and not has(claim, "E08.2", "E09.2", "E10.2", "E11.2", "E13.2"):
        problems.append(finding("Presumed linkage", "WARNING", diabetes[0],
                                "Diabetes + CKD are presumed linked ('with'): add the diabetic CKD code "
                                f"(e.g. E11.22) unless the provider documents they are unrelated "
                                f"[{describe_value('E11.22')} for E11.22]", "", "The word 'with' (I.A.15)"))
    return problems


# --- 5. Sepsis --------------------------------------------------------------------
LOCAL_INFECTIONS = ("J12", "J13", "J14", "J15", "J16", "J18", "J69", "N39.0", "N10", "N30", "L03")


def check_sepsis(claim):
    problems = []
    sepsis = has(claim, "A40", "A41")
    if has(claim, "R65.2") and not sepsis:
        problems.append(finding("Severe sepsis without sepsis", "ERROR", has(claim, "R65.2")[0],
                                "R65.2- (severe sepsis) needs the underlying systemic infection coded first "
                                "(e.g. A41.9)", "16", "Sepsis guidelines (I.C.1.d.1)"))
    if sepsis and claim and claim[0].startswith(LOCAL_INFECTIONS):
        problems.append(finding("Sepsis sequencing", "WARNING", sepsis[0],
                                f"Sepsis is coded after the local infection {claim[0]}: if sepsis was present "
                                "on admission, the sepsis code should be the principal diagnosis",
                                "16", "Sepsis and localized infection (I.C.1.d.4)"))
    return problems


# --- 6. The checks from CleanClaim v1, now with a CARC -------------------------------
def check_v1_rules(claim, age, sex):
    problems = []
    for p in check_excludes1(claim, EXCLUDES1):
        problems.append(finding("Excludes1", "ERROR", p["code"],
                                f"Cannot be coded with {p['conflicts_with']}: {p['rule']}", "16", "Excludes1 (I.A.12.a)"))
    for p in check_patient_fit(claim, age, sex):
        carc = "9" if "years old" in p["problem"] else "10"
        problems.append(finding("Age / sex", p["level"], p["code"], p["problem"], carc, "Medicare Code Editor"))
    return problems


LEVEL_ORDER = {"ERROR": 0, "WARNING": 1, "INFO": 2}


def run_coding_edits(claim, age=None, sex=None):
    """Every coding edit on the claim (codes in order, principal first), errors first."""
    problems = (check_valid(claim) + check_principal(claim) + check_instructions(claim)
                + check_linkage(claim) + check_sepsis(claim))
    if age is not None and sex is not None:
        problems += check_v1_rules(claim, age, sex)
    return sorted(problems, key=lambda p: LEVEL_ORDER[p["level"]])


if __name__ == "__main__":
    examples = [
        ("Dementia coded before Alzheimer's", ["F02.80", "G30.9"], 81, "F"),
        ("Hypertension + CKD + diabetes coded separately", ["I10", "N18.4", "E11.9"], 70, "M"),
        ("Pneumonia first, sepsis second, severe sepsis", ["J18.9", "A41.9", "R65.20", "N17.9"], 68, "F"),
        ("BMI as principal, a header code, a pregnancy code for a man", ["Z68.41", "E66", "O24.410"], 45, "M"),
    ]
    for title, claim, age, sex in examples:
        print(f"\n=== {title} ===  claim {claim}, {age}{sex}")
        for p in run_coding_edits(claim, age, sex):
            carc = f"CARC {p['carc']}" if p["carc"] else "no denial"
            print(f"  {p['level']:7} {p['code']:8} [{carc}] {p['edit']}: {p['message']}")