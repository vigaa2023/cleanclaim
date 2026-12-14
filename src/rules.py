# rules.py
# Checks the codes on a claim against official ICD-10-CM coding rules.

from load_icd10 import load_icd10_codes
from load_tabular import load_excludes1


def check_excludes1(claim_codes, rules):
    """Find pairs of codes on the same claim that break an Excludes1 rule."""
    problems = []

    for code in claim_codes:
        for other in claim_codes:
            if code == other:
                continue

            # A rule applies if it belongs to this code (or its parent category, e.g. K81 for K81.0)
            # and it excludes the other code (or the other code's category)
            applies = rules["code"].apply(lambda rule_code: code.startswith(rule_code))
            excludes = rules["excluded_code"].apply(lambda excluded: other.startswith(excluded))

            for _, rule in rules[applies & excludes].iterrows():
                problems.append({
                    "code": code,
                    "conflicts_with": other,
                    "rule": rule["code"] + " Excludes1: " + rule["note"],
                })

    return problems


def check_patient_fit(claim_codes, age, sex):
    """Flag codes that do not fit the patient's age or sex (simplified rules)."""
    problems = []

    for code in claim_codes:
        letter = code[0]
        category = code[:3]

        if letter == "P" and age > 0:
            problems.append({"code": code, "level": "WARNING",
                             "problem": f"Newborn (perinatal) code, but the patient is {age} years old"})

        if letter == "O" and sex != "F":
            problems.append({"code": code, "level": "ERROR",
                             "problem": "Pregnancy code, but the patient is not female"})

        if "N40" <= category <= "N53" and sex != "M":
            problems.append({"code": code, "level": "ERROR",
                             "problem": "Male genital organ code, but the patient is not male"})

        if "N70" <= category <= "N98" and sex != "F":
            problems.append({"code": code, "level": "ERROR",
                             "problem": "Female genital organ code, but the patient is not female"})

    return problems


def check_specificity(claim_codes, codes):
    """Flag "unspecified" codes: redundant ones, and ones where a more specific code exists."""
    problems = []
    descriptions = dict(zip(codes["code_dotted"], codes["description"]))

    for code in claim_codes:
        description = descriptions.get(code, "")
        if ", unspecified" not in description.lower():
            continue  # only check "unspecified" codes

        category = code[:3]
        base_text = description.lower().split(", unspecified")[0]  # e.g. "hyperlipidemia"

        # 1. Redundant: a more specific code from the same category is already on the claim
        same_category = [other for other in claim_codes if other != code and other[:3] == category]
        if same_category:
            problems.append({"code": code, "level": "ERROR",
                             "problem": "Unspecified code coded together with a more specific code: "
                                        + ", ".join(same_category)})
            continue

        # 2. Opportunity: more specific codes exist for the same condition
        in_category = codes["code_dotted"].str[:3] == category
        mentions_condition = codes["description"].str.lower().str.contains(base_text, regex=False)
        options = codes[in_category & mentions_condition & (codes["code_dotted"] != code)]

        if len(options) > 0:
            problems.append({"code": code, "level": "INFO",
                             "problem": f"'{description}' - {len(options)} more specific codes exist. "
                                        "Could the documentation be more specific?",
                             "options": options["code_dotted"].tolist()})

    return problems


if __name__ == "__main__":
    rules = load_excludes1()
    codes = load_icd10_codes()

    print("=== Excludes1 checks ===")
    test_claims = {
        "Acute cholecystitis + gallstones": ["K81.0", "K80.00"],
        "Dehydration + newborn dehydration": ["E86.0", "P74.1"],
        "Hyperlipidemia + hypertension": ["E78.5", "I10"],
        "Strep pharyngitis + unspecified pharyngitis": ["J02.0", "J02.9"],
    }

    for name, claim_codes in test_claims.items():
        print(name, claim_codes)
        problems = check_excludes1(claim_codes, rules)
        if not problems:
            print("   OK - no Excludes1 conflicts")
        for problem in problems:
            print("   CONFLICT:", problem["code"], "+", problem["conflicts_with"], "->", problem["rule"])
        print()

    print("=== Patient-fit checks ===")
    test_patients = [
        ("82-year-old man", ["P74.1"], 82, "M"),
        ("30-year-old man", ["O80"], 30, "M"),
        ("65-year-old woman", ["N40.0"], 65, "F"),
        ("45-year-old woman", ["N30.00"], 45, "F"),
    ]

    for name, claim_codes, age, sex in test_patients:
        print(name, claim_codes)
        problems = check_patient_fit(claim_codes, age, sex)
        if not problems:
            print("   OK - codes fit the patient")
        for problem in problems:
            print("  ", problem["level"] + ":", problem["code"], "->", problem["problem"])
        print()

    print("=== Specificity checks ===")
    specificity_claims = {
        "Strep pharyngitis + unspecified pharyngitis": ["J02.0", "J02.9"],
        "Hyperlipidemia, unspecified": ["E78.5"],
        "Allergic rhinitis, unspecified": ["J30.9"],
        "Essential hypertension": ["I10"],
    }

    for name, claim_codes in specificity_claims.items():
        print(name, claim_codes)
        problems = check_specificity(claim_codes, codes)
        if not problems:
            print("   OK - no specificity issues")
        for problem in problems:
            print("  ", problem["level"] + ":", problem["code"], "->", problem["problem"])
            if "options" in problem:
                print("      Options:", ", ".join(problem["options"]))
        print()