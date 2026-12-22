# make_test_claims.py
# Builds a TEST SET of fictional claims from real MTSamples notes, so CleanClaim can be MEASURED.
#   1. Build the CORRECT claim: one code for every diagnosis documented in the note.
#   2. PLANT one coding error on purpose (or none, to measure false alarms).
# Because we know which error we planted, we can count how many of them CleanClaim catches.
# The claims are fictional: no real patient, no real payer. The notes are public MTSamples notes.
# Run it from the main cleanclaim folder:  python src/make_test_claims.py

import random
from pathlib import Path

import pandas as pd

from clinical_nlp import documented_diagnoses
from coding_edits import EXCLUDES1, TITLES, run_coding_edits
from load_notes import load_notes
from missed_codes import DEFAULT_CODES, MORE_SPECIFIC, is_on_claim
from note_reader import find_age_sex

OUTPUT = Path("data/processed/test_claims.csv")      # data/ is not pushed to GitHub
NUMBER_OF_CLAIMS = 300
ERROR_TYPES = ["Missed diagnosis", "Invalid code", "Not allowed as principal", "Excludes1", "Sex mismatch", "None"]


# --- 1. The correct claim -------------------------------------------------------------
def apply_combinations(codes):
    """ICD-10-CM 'with' rules: some conditions coded together must use a combination code."""
    codes = list(codes)

    def swap(old, new):
        codes[codes.index(old)] = new

    htn, hf, ckd = "I10" in codes, "I50.9" in codes, "N18.9" in codes
    if htn and hf and ckd:
        swap("I10", "I13.0")          # hypertensive heart AND kidney disease with heart failure
    elif htn and ckd:
        swap("I10", "I12.9")          # hypertensive kidney disease
    elif htn and hf:
        swap("I10", "I11.0")          # hypertensive heart disease with heart failure

    if "E11.9" in codes and ckd:
        swap("E11.9", "E11.22")       # type 2 diabetes with diabetic CKD
    if "R73.9" in codes and any(c.startswith("E11") for c in codes):
        swap("R73.9", "E11.65")       # type 2 diabetes with hyperglycemia
    if "E16.2" in codes and any(c.startswith("E11") for c in codes):
        swap("E16.2", "E11.649")      # type 2 diabetes with hypoglycemia
    if "E11.9" in codes and sum(c.startswith("E11") for c in codes) > 1:
        codes.remove("E11.9")         # E11.9 means "no complications": wrong next to another E11 code

    return list(dict.fromkeys(codes))   # remove duplicates, keep the order


def correct_claim(note):
    """The codes for every diagnosis documented in the note (first one = principal), or None
    if a diagnosis has no default code (then we cannot be sure what the correct claim is)."""
    diagnoses = documented_diagnoses(note)
    found = {row["condition"] for row in diagnoses}
    codes = []
    for row in sorted(diagnoses, key=lambda r: note.lower().find(r["evidence"].lower())):
        condition = row["condition"]
        if any(specific in found for specific in MORE_SPECIFIC.get(condition, [])):
            continue                  # "diabetes" when "type 2 diabetes" is also documented
        if condition not in DEFAULT_CODES:
            return None
        codes.append(DEFAULT_CODES[condition])
    return apply_combinations(list(dict.fromkeys(codes)))


# --- 2. Plant one error -----------------------------------------------------------------
CODE_TO_CONDITION = {}
for condition, code in DEFAULT_CODES.items():
    CODE_TO_CONDITION.setdefault(code, condition)     # E11.9 -> "Type 2 diabetes" (the first one listed)


def plant_missed(codes, rng):
    """Remove one secondary code: the coder forgot a documented diagnosis."""
    options = [c for c in codes[1:] if c in CODE_TO_CONDITION]
    rng.shuffle(options)
    for code in options:
        claim = [c for c in codes if c != code]
        if not is_on_claim(CODE_TO_CONDITION[code], claim):     # no other code still covers it
            return claim, code
    return None


def plant_invalid(codes, rng):
    """Cut a code back to its 3-character category (J18.9 -> J18): a header, not billable."""
    options = [c for c in codes if len(c) > 3 and c[:3] not in TITLES]
    if not options:
        return None
    code = rng.choice(options)
    return [code[:3] if c == code else c for c in codes], code[:3]


def plant_principal(codes, rng):
    """Put a 'long-term drug therapy' code first: it can only ever be a secondary code."""
    return ["Z79.899"] + codes, "Z79.899"


def plant_excludes1(codes, rng):
    """Add a code that the Tabular List says can never be coded together with one on the claim.
    (No newborn 'P' or pregnancy 'O' codes: those would also break the age / sex edits.)"""
    for code in rng.sample(codes, len(codes)):
        rules = EXCLUDES1[EXCLUDES1["code"].apply(lambda rule_code: code.startswith(rule_code))]
        for excluded in rules["excluded_code"]:
            options = sorted(c for c in TITLES if c.startswith(excluded) and c not in codes
                             and not c.startswith(("P", "O")))
            if options:
                return codes + [options[0]], options[0]
    return None


def plant_sex_mismatch(codes, rng, sex):
    """Add a pregnancy code for a man, or a prostate code for a woman."""
    wrong = "O26.90" if sex == "M" else "N40.0"
    return codes + [wrong], wrong


def plant_error(error_type, codes, rng, sex):
    """The claim with the error planted, and the code that carries the error (None if not possible)."""
    if error_type == "Missed diagnosis":
        return plant_missed(codes, rng)
    if error_type == "Invalid code":
        return plant_invalid(codes, rng)
    if error_type == "Not allowed as principal":
        return plant_principal(codes, rng)
    if error_type == "Excludes1":
        return plant_excludes1(codes, rng)
    if error_type == "Sex mismatch":
        return plant_sex_mismatch(codes, rng, sex)
    return codes, ""


# --- 3. The test set ------------------------------------------------------------------------
def make_test_claims(n=NUMBER_OF_CLAIMS, seed=42):
    rng = random.Random(seed)              # same seed -> the same test set every time
    notes = load_notes().drop_duplicates(subset="transcription")    # some notes appear twice
    rows = []
    for index in notes.sample(frac=1, random_state=seed).index:
        note = notes.loc[index, "transcription"]
        codes = correct_claim(note)
        if codes is None or len(codes) < 2:
            continue                       # we want claims with at least 2 diagnoses

        age, sex = find_age_sex(note)
        age = age if age and age >= 18 else rng.randint(40, 90)     # adult patients only
        sex = sex or rng.choice("MF")
        if any(e["level"] != "INFO" for e in run_coding_edits(codes, age, sex)):
            continue                       # the "correct" claim must pass every coding edit

        error_type = ERROR_TYPES[len(rows) % len(ERROR_TYPES)]     # take turns: equal numbers of each
        planted = plant_error(error_type, codes, rng, sex)
        if planted is None:
            continue                       # this note's claim cannot get this kind of error
        claim, error_code = planted
        rows.append({"claim_id": f"TC{len(rows) + 1:03d}", "note_index": index,
                     "specialty": notes.loc[index, "medical_specialty"], "age": age, "sex": sex,
                     "correct_codes": "|".join(codes), "claim_codes": "|".join(claim),
                     "error_type": error_type, "error_code": error_code,
                     "error_condition": CODE_TO_CONDITION.get(error_code, "") if error_type == "Missed diagnosis" else ""})
        if len(rows) == n:
            break
    return pd.DataFrame(rows)


if __name__ == "__main__":
    claims = make_test_claims()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    claims.to_csv(OUTPUT, index=False)

    print(f"Test claims: {len(claims)}   saved to {OUTPUT}\n")
    print("Planted errors:")
    print(claims["error_type"].value_counts().to_string())
    print(f"\nDiagnosis codes per claim: {claims['correct_codes'].str.split('|').str.len().mean():.1f} on average")
    print(f"Specialties: {claims['specialty'].nunique()}")
    print("\nOne example of each:")
    for _, row in claims.groupby("error_type", sort=False).head(1).iterrows():
        print(f"  {row['claim_id']}  {row['error_type']:25} planted: {row['error_code'] or '-':8}")
        print(f"         correct claim: {row['correct_codes'].replace('|', ', ')}")
        print(f"         test claim:    {row['claim_codes'].replace('|', ', ')}")