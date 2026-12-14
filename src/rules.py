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


if __name__ == "__main__":
    rules = load_excludes1()

    test_claims = {
        "Acute cholecystitis + gallstones": ["K81.0", "K80.00"],
        "Dehydration + newborn dehydration": ["E86.0", "P74.1"],
        "Hyperlipidemia + hypertension": ["E78.5", "I10"],
    }

    for name, claim_codes in test_claims.items():
        print(name, claim_codes)
        problems = check_excludes1(claim_codes, rules)
        if not problems:
            print("   OK - no Excludes1 conflicts")
        for problem in problems:
            print("   CONFLICT:", problem["code"], "+", problem["conflicts_with"], "->", problem["rule"])
        print()