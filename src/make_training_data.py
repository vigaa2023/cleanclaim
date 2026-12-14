# make_training_data.py
# Builds training examples for the model from the ICD-10-CM code list.
# Each example: documentation text + a code + is the code supported? (yes/no)

import re
import pandas as pd

from load_icd10 import load_icd10_codes

OUTPUT_FILE = "data/processed/training_pairs.csv"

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

            # Type A: the note says exactly what the code says -> yes
            text = code_row["description"]
            add_row(rows, text, code_row, "yes")
            for _, wrong_row in wrong.iterrows():
                add_row(rows, text, wrong_row, "no")

            # Type B: "Allergic rhinitis, unspecified" -> note just says "Allergic rhinitis"
            if UNSPECIFIED.search(text):
                short_text = UNSPECIFIED.sub("", text)
                add_row(rows, short_text, code_row, "yes")
                for _, wrong_row in wrong.iterrows():
                    add_row(rows, short_text, wrong_row, "no")

    pairs = pd.DataFrame(rows)
    pairs.to_csv(OUTPUT_FILE, index=False)

    print("Training pairs:", len(pairs))
    print(pairs["supported"].value_counts())
    print()
    print(pairs.sample(8, random_state=1).to_string(index=False))