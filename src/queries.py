# queries.py
# Turns specificity issues into non-leading questions (queries) for the doctor.

from load_icd10 import load_icd10_codes
from rules import check_specificity

# Words and phrases that make a query "leading" or improper
LEADING_PHRASES = [
    "please confirm",
    "please document",
    "should be",
    "consistent with",
    "reimbursement",
    "payment",
    "drg",
    "revenue",
]


def make_query(problem, descriptions, evidence=""):
    """Write a non-leading, multiple-choice question for the doctor."""
    code = problem["code"]
    condition = descriptions[code].split(", unspecified")[0]  # e.g. "Hyperlipidemia"

    lines = [
        "Dear Doctor,",
        "",
        f'The record documents "{condition}".',
    ]
    if evidence:
        lines.append(f"Clinical information in the record: {evidence}")

    lines += [
        "",
        f"Based on your clinical judgement, can the {condition.lower()} be further specified?",
        "Please select the option that best reflects the patient's condition:",
        "",
    ]
    for option in problem["options"]:
        lines.append(f"[ ] {descriptions[option]}")

    lines += [
        f"[ ] {condition}, no further detail known",
        "[ ] Other (please specify): ____________",
        "[ ] Clinically unable to determine",
        "",
        "Thank you.",
    ]
    return "\n".join(lines)


def find_leading_phrases(query_text):
    """Return any leading or improper phrases found in a query."""
    text = query_text.lower()
    return [phrase for phrase in LEADING_PHRASES if phrase in text]


if __name__ == "__main__":
    codes = load_icd10_codes()
    descriptions = dict(zip(codes["code_dotted"], codes["description"]))

    problems = check_specificity(["E78.5"], codes)
    query = make_query(problems[0], descriptions, evidence="LDL 144 mg/dL, triglycerides 140 mg/dL")
    print(query)
    print()
    print("Leading phrases found:", find_leading_phrases(query))
    print()

    bad_query = "Please confirm the patient has mixed hyperlipidemia, as this improves reimbursement."
    print("Bad query:", bad_query)
    print("Leading phrases found:", find_leading_phrases(bad_query))