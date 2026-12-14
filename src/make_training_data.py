# make_training_data.py
# Builds training examples for the model from the ICD-10-CM code list and Index.
# Each example: documentation text + a code + is the code supported? (yes/no)

import re
import pandas as pd

from load_icd10 import load_icd10_codes
from load_index import load_index_terms

OUTPUT_FILE = "data/processed/training_pairs.csv"
TEST_FILE = "data/test_set/labels.csv"

# Matches ", unspecified" at the very END of a description
UNSPECIFIED = re.compile(r",\s*unspecified$", re.IGNORECASE)


def add_row(rows, documentation, code_row, supported):
    """Add one training example to the list."""
    rows.append({
        "documentation": documentation,
        "code": code_row["code_dotted"],
        "code_description": code_row["description"],
        "supported": supported,
    })


def add_examples(rows, text, code_row, wrong):
    """Add one 'yes' example and a 'no' example for each wrong code."""
    add_row(rows, text, code_row, "yes")
    for _, wrong_row in wrong.iterrows():
        add_row(rows, text, wrong_row, "no")


if __name__ == "__main__":
    codes = load_icd10_codes()

    # Skip injury and external-cause codes (S, T, V, W, X, Y)
    codes = codes[~codes["code"].str[0].isin(["S", "T", "V", "W", "X", "Y"])].copy()

    # The category is the first 3 characters, e.g. "J30" for J30.9
    codes["category"] = codes["code"].str[:3]

    rows = []
    for category, group in codes.groupby("category"):
        if len(group) < 2:
            continue  # no similar codes to compare with

        for _, code_row in group.iterrows():
            # Other codes in the same category: similar, but wrong
            siblings = group[group["code"] != code_row["code"]]
            wrong = siblings.sample(min(2, len(siblings)), random_state=42)

            # Type A: the note says exactly what the code says
            text = code_row["description"]
            add_examples(rows, text, code_row, wrong)

            # Type B: "Allergic rhinitis, unspecified" -> note just says "Allergic rhinitis"
            if UNSPECIFIED.search(text):
                add_examples(rows, UNSPECIFIED.sub("", text), code_row, wrong)

    # Type C: words coders look up in the ICD-10-CM Index, e.g. "Syncope" -> R55
    code_lookup = {row["code_dotted"]: row for _, row in codes.iterrows()}
    groups = {category: group for category, group in codes.groupby("category")}

    for _, term in load_index_terms().iterrows():
        if term["code"] not in code_lookup:
            continue  # skip codes we don't use (e.g. injury codes)

        code_row = code_lookup[term["code"]]
        group = groups[code_row["category"]]
        siblings = group[group["code"] != code_row["code"]]
        wrong = siblings.sample(min(2, len(siblings)), random_state=42)
        add_examples(rows, term["term"], code_row, wrong)

    # Type D: hard negatives - other codes that CONTAIN the term but add extra detail
    # e.g. "Pharyngitis" vs "Gonococcal pharyngitis" -> no
    lower_descriptions = codes["description"].str.lower()
    short_terms = load_index_terms()
    short_terms = short_terms[~short_terms["term"].str.contains(" ")]

    for _, term in short_terms.iterrows():
        if term["code"] not in code_lookup:
            continue

        contains_term = lower_descriptions.str.contains(term["term"].lower(), regex=False)
        hard = codes[contains_term & (codes["code_dotted"] != term["code"])].head(5)
        for _, wrong_row in hard.iterrows():
            add_row(rows, term["term"], wrong_row, "no")

    pairs = pd.DataFrame(rows).drop_duplicates()

    # Avoid data leakage: remove any example that uses a test-set diagnosis
    test_terms = pd.read_csv(TEST_FILE)["diagnosis_item"].str.lower()
    in_test = pairs["documentation"].str.lower().isin(test_terms)
    print("Removed (overlap with test set):", in_test.sum())
    pairs = pairs[~in_test]
    pairs.to_csv(OUTPUT_FILE, index=False)

    print("Training pairs:", len(pairs))
    print(pairs["supported"].value_counts())
    print()
    print(pairs[pairs["documentation"].isin(["Laryngitis", "Gastritis"])].to_string(index=False))