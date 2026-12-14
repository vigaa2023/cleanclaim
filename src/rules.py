# rules.py
# Checks the codes on a claim against official ICD-10-CM coding rules.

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


if __name__ == "__main__":
    rules = load_excludes1()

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