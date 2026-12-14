# check_claim.py
# Runs every CleanClaim rule check on one claim and returns one combined list of issues.

from load_icd10 import load_icd10_codes
from load_tabular import load_excludes1
from rules import check_excludes1, check_patient_fit, check_specificity


def check_claim(claim_codes, age, sex, rules, codes):
    """Run all rule checks on a claim and return a list of issues."""
    issues = []

    for problem in check_excludes1(claim_codes, rules):
        issues.append({"level": "ERROR", "code": problem["code"],
                       "message": f"Conflicts with {problem['conflicts_with']}: {problem['rule']}"})

    for problem in check_patient_fit(claim_codes, age, sex):
        issues.append({"level": problem["level"], "code": problem["code"],
                       "message": problem["problem"]})

    for problem in check_specificity(claim_codes, codes):
        issues.append({"level": problem["level"], "code": problem["code"],
                       "message": problem["problem"]})

    return issues


if __name__ == "__main__":
    rules = load_excludes1()
    codes = load_icd10_codes()

    claim = ["K81.0", "K80.00", "E78.5", "P74.1"]
    issues = check_claim(claim, age=82, sex="M", rules=rules, codes=codes)

    print("Claim:", claim, "| Patient: 82-year-old man")
    print()
    for issue in issues:
        print(f"{issue['level']:8} {issue['code']:8} {issue['message']}")